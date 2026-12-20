"""photo2cad - turn a phone photo of flat parts into to-scale CAD outlines.

Lay flat parts (carbon plates, laser-cut sheet, gaskets...) on plain white
paper next to a printed checkerboard, shoot from roughly overhead, and this
script:

  1. finds the checkerboard's X-corners (including faint ones seen through
     the white sheet) and fits a plane homography,
  2. un-warps the photo into a top-down image at a fixed px/mm,
  3. segments every dark part on the white sheet,
  4. corrects the "thickness parallax" (the top face of a 5 mm plate sits
     closer to the camera than the paper, so it looks bigger),
  5. traces each part: outer outline, cut-outs, and circle-fitted holes,
  6. writes one DXF per part (mm, circles as true CIRCLE entities), an STL
     extrusion per part, a parts.json summary and debug images of each step.

Usage
-----
    python photo2cad.py photo.jpg --square 30 --out out/ \
        [--thickness thick.json] [--focal-px 2000] [--ppm 10]

thick.json maps part numbers (shown in out/05_parts.jpg) to thickness in mm,
e.g. {"default": 2.5, "4": 5, "5": 5}. Run once without it to get numbers.

Needs: numpy, opencv-python, ezdxf, trimesh (STL only), shapely (STL only).
"""
from __future__ import annotations

import argparse
import json
import math
import os
from dataclasses import dataclass, field

import cv2
import numpy as np

ANG = np.linspace(0, 2 * np.pi, 64, endpoint=False)


# ----------------------------------------------------------------- corners
def x_score(img: np.ndarray, x: float, y: float, rings=(7, 12, 17), min_val=None) -> float:
    """Contrast of an X-junction at (x, y), or 0 if it isn't one.

    Samples circles around the point: a checkerboard corner gives exactly
    four light/dark transitions, with opposite sectors matching.
    """
    h, w = img.shape
    contrasts = []
    for r in rings:
        xs = np.round(x + r * np.cos(ANG)).astype(int)
        ys = np.round(y + r * np.sin(ANG)).astype(int)
        if xs.min() < 0 or ys.min() < 0 or xs.max() >= w or ys.max() >= h:
            return 0.0
        v = cv2.blur(img[ys, xs].astype(np.float32).reshape(1, -1), (5, 1)).ravel()
        if min_val is not None and v.min() < min_val:
            return 0.0  # ring touches a dark part: not a usable corner
        b = v > (v.max() + v.min()) / 2
        flips = np.flatnonzero(b != np.roll(b, 1))
        if len(flips) != 4 or np.mean(b == np.roll(b, 32)) < 0.8:
            return 0.0
        if np.diff(flips).min() < 9:
            return 0.0
        contrasts.append(v.max() - v.min())
    return float(min(contrasts))


def strong_corners(gray: np.ndarray, min_contrast=60) -> np.ndarray:
    g = cv2.GaussianBlur(gray, (0, 0), 2)
    pts = cv2.goodFeaturesToTrack(g, 800, 0.02, 15, blockSize=9, useHarrisDetector=True, k=0.04)
    if pts is None:
        return np.zeros((0, 2))
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.01)
    pts = cv2.cornerSubPix(g, pts.astype(np.float32), (7, 7), (-1, -1), crit).reshape(-1, 2)
    keep = [p for p in pts if x_score(g, *p, rings=(8, 14)) >= min_contrast]
    return np.array(keep)


def label_grid(pts: np.ndarray) -> dict:
    """Give each detected corner integer board coordinates (i, j)."""
    d = np.linalg.norm(pts[:, None] - pts[None], axis=2)
    np.fill_diagonal(d, np.inf)
    seed = int(np.argmin(np.sort(d, axis=1)[:, :4].sum(1)))  # most-connected corner
    nn = np.argsort(d[seed])[:4]
    u = pts[nn[0]] - pts[seed]
    # second basis vector: nearest neighbour that is roughly perpendicular to u
    v = None
    for k in nn[1:]:
        w = pts[k] - pts[seed]
        if abs(np.dot(u, w)) / (np.linalg.norm(u) * np.linalg.norm(w)) < 0.4:
            v = w
            break
    if v is None:
        raise RuntimeError("could not find two grid directions")
    if abs(u[1]) > abs(u[0]):  # keep i along image x, j along image y in every patch
        u, v = v, u
    if u[0] < 0:
        u = -u
    if v[1] < 0:
        v = -v
    A = np.linalg.inv(np.column_stack([u, v]))
    known = {(0, 0): pts[seed]}
    step = min(np.linalg.norm(u), np.linalg.norm(v))
    # grow outward: predict each neighbour from a local affine fit, snap to a corner
    for _ in range(50):
        added = 0
        for p in pts:
            if any(np.allclose(p, q) for q in known.values()):
                continue
            ij = A @ (p - pts[seed])
            key = (int(round(ij[0])), int(round(ij[1])))
            if key in known:
                continue
            near = [k for k in known if abs(k[0] - key[0]) <= 1 and abs(k[1] - key[1]) <= 1]
            if not near:
                continue
            k0 = near[0]
            pred = known[k0] + (key[0] - k0[0]) * u + (key[1] - k0[1]) * v
            if np.linalg.norm(pred - p) < 0.3 * step:
                known[key] = p
                added += 1
        if not added:
            break
    return known


def label_clusters(pts: np.ndarray, square: float, search=12, verbose=True) -> dict:
    """Label corners that form separate patches of one board.

    A strip of white paper laid across the board splits the visible corners
    into patches (e.g. above and below the strip). Each patch is labelled on
    its own, then slid against the biggest one by whole squares; the shift
    whose combined homography fits best is the true one.
    """
    rest = pts.copy()
    patches = []
    while len(rest) >= 4:
        try:
            lab = label_grid(rest)
        except RuntimeError:
            break
        if len(lab) < 3:
            break
        patches.append(lab)
        used = np.array(list(lab.values()))
        keep = [p for p in rest if np.min(np.linalg.norm(used - p, axis=1)) > 1e-6]
        rest = np.array(keep) if keep else np.zeros((0, 2))
    patches.sort(key=len, reverse=True)
    if not patches:
        # only single columns of squares visible (e.g. two strips either side
        # of a long part): label each column as a line instead
        return label_lines(pts, square, verbose=verbose)
    known = dict(patches[0])
    for patch in patches[1:]:
        scores = []
        for di in range(-search, search + 1):
            for dj in range(-search, search + 1):
                trial = dict(known)
                clash = False
                for (i, j), p in patch.items():
                    if (i + di, j + dj) in trial:
                        clash = True
                        break
                    trial[(i + di, j + dj)] = p
                if clash:
                    continue
                _, res = fit_h(trial, square)
                scores.append((float(np.sqrt((res ** 2).mean())), di, dj))
        scores.sort()
        rms, di, dj = scores[0]
        if verbose:
            print(f"patch of {len(patch)} corners placed at offset ({di},{dj}), fit {rms:.2f} px "
                  f"(next best {scores[1][0]:.2f} px)")
        if len(scores) > 1 and scores[1][0] < 2 * rms + 0.5:
            if verbose:
                print("  ambiguous placement, patch skipped")
            continue
        for (i, j), p in patch.items():
            known[(i + di, j + dj)] = p
    return known


def label_lines(pts: np.ndarray, square: float, verbose=True) -> dict:
    """Label corners that lie on a few separate straight columns or rows.

    Corners closer than 1.4 spacings are chained into lines. Each line is
    numbered along itself; lines are placed across by their distance in
    squares, and slid along by the offset whose homography fits best.
    """
    d = np.linalg.norm(pts[:, None] - pts[None], axis=2)
    np.fill_diagonal(d, np.inf)
    sp = float(np.median(d.min(1)))
    n = len(pts)
    comp = -np.ones(n, int)
    c = 0
    for s0 in range(n):
        if comp[s0] >= 0:
            continue
        stack, comp[s0] = [s0], c
        while stack:
            k = stack.pop()
            for m in np.where(d[k] < 1.4 * sp)[0]:
                if comp[m] < 0:
                    comp[m] = c
                    stack.append(m)
        c += 1
    lines = [pts[comp == k] for k in range(c) if (comp == k).sum() >= 3]
    if len(lines) < 2:
        raise RuntimeError("need at least two columns of board corners")
    lines.sort(key=len, reverse=True)
    ref = lines[0]
    mu = ref.mean(0)
    _, _, vt = np.linalg.svd(ref - mu)
    t = vt[0] if abs(vt[0][1]) >= abs(vt[0][0]) else vt[0]
    vertical = abs(t[1]) >= abs(t[0])
    if (vertical and t[1] < 0) or (not vertical and t[0] < 0):
        t = -t
    nrm = np.array([t[1], -t[0]]) if vertical else np.array([-t[1], t[0]])
    if (vertical and nrm[0] < 0) or (not vertical and nrm[1] < 0):
        nrm = -nrm

    def lab(line, base, off):
        proj = (line - base) @ t
        out = {}
        for p, q in zip(line, proj):
            a, b = off, int(round(q / sp))
            out[(a, b) if vertical else (b, a)] = p
        return out

    known = lab(ref, ref[np.argmin((ref - mu) @ t)], 0)
    for line in lines[1:]:
        across = int(round(float((line.mean(0) - mu) @ nrm) / sp))
        # a homography through two lines can absorb any shear, so the fit
        # cannot pick the shift along the line; pick the shift that makes
        # rows run square across (closest to the line's normal) instead
        proj0 = ref[np.argmin((ref - mu) @ t)]
        base = lab(line, proj0, across)
        best = None
        for dj in range(-6, 7):
            add = {((k[0], k[1] + dj) if vertical else (k[0] + dj, k[1])): v for k, v in base.items()}
            if any(k in known for k in add):
                continue
            angs = []
            for k, v in add.items():
                kr = (0, k[1]) if vertical else (k[0], 0)
                if kr in known:
                    vec = v - known[kr]
                    angs.append(abs(math.degrees(math.atan2(vec @ t, vec @ nrm))))
            if not angs:
                continue
            trial = dict(known)
            trial.update(add)
            _, res = fit_h(trial, square)
            r = float(np.sqrt((res ** 2).mean()))
            score = float(np.mean(angs))
            if best is None or score < best[0]:
                best = (score, dj, add, r)
        if best is None:
            raise RuntimeError("columns of corners share no rows")
        known.update(best[2])
        if verbose:
            print(f"column of {len(line)} corners placed {across} squares across, shift {best[1]}, rows off square by {best[0]:.1f} deg, fit {best[3]:.2f} px")
    return known


def fit_h(known: dict, square: float):
    obj = np.array([[i * square, j * square] for (i, j) in known], float)
    img = np.array(list(known.values()), float)
    H, _ = cv2.findHomography(obj, img, 0)
    res = np.linalg.norm(cv2.perspectiveTransform(obj[None], H)[0] - img, axis=1)
    return H, res


def grow_faint(gray: np.ndarray, known: dict, square: float, span=12, search=24):
    """Look for faint corners (e.g. board showing through the white sheet)."""
    g = cv2.GaussianBlur(gray, (0, 0), 1.5)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, 0.01)
    H, _ = fit_h(known, square)
    ii = [k[0] for k in known]
    jj = [k[1] for k in known]
    found = {}
    for i in range(min(ii) - span, max(ii) + span + 1):
        for j in range(min(jj) - span, max(jj) + span + 1):
            if (i, j) in known:
                continue
            pr = cv2.perspectiveTransform(np.array([[[i * square, j * square]]], float), H)[0, 0]
            if not (40 < pr[0] < gray.shape[1] - 40 and 40 < pr[1] < gray.shape[0] - 40):
                continue
            best = (0.0, None)
            for dx in range(-search, search + 1, 6):
                for dy in range(-search, search + 1, 6):
                    q = cv2.cornerSubPix(g, np.array([[[pr[0] + dx, pr[1] + dy]]], np.float32),
                                         (9, 9), (-1, -1), crit).reshape(2)
                    if np.linalg.norm(q - pr) > search + 6:
                        continue
                    sc = x_score(g, *q, min_val=120)
                    if sc > best[0]:
                        best = (sc, q)
            if best[0] > 8:
                found[(i, j)] = best[1]
    return found


# ----------------------------------------------------------------- camera
def camera_from_h(H: np.ndarray, f: float, cx: float, cy: float):
    """Camera centre (board mm, z = height above paper) from the homography."""
    K = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]])
    M = np.linalg.inv(K) @ H
    lam = 1 / np.linalg.norm(M[:, 0])
    r1, r2, t = M[:, 0] * lam, M[:, 1] * lam, M[:, 2] * lam
    if t[2] < 0:
        r1, r2, t = -r1, -r2, -t
    R = np.column_stack([r1, r2, np.cross(r1, r2)])
    U, _, Vt = np.linalg.svd(R)
    R = U @ Vt
    C = -R.T @ t
    return C[:2], abs(C[2]), math.degrees(math.acos(abs(R[2, 2])))


def focal_from_h(H, cx, cy):
    """Single-view focal estimate (square pixels, centred principal point)."""
    Hc = np.array([[1, 0, -cx], [0, 1, -cy], [0, 0, 1]]) @ H
    h1, h2 = Hc[:, 0], Hc[:, 1]
    val = -(h1[0] * h2[0] + h1[1] * h2[1]) / (h1[2] * h2[2])
    return math.sqrt(val) if val > 0 else None


# ----------------------------------------------------------------- parts
@dataclass
class Part:
    id: int
    mask: np.ndarray            # full rectified-size mask (uint8)
    thickness: float = 2.5
    outline: np.ndarray = None  # (N,2) mm, local coords
    cutouts: list = field(default_factory=list)
    holes: list = field(default_factory=list)   # (x, y, d) mm, local coords
    angle: float = 0.0
    origin: tuple = (0, 0)


def flatten_light(gray: np.ndarray, ppm: float, span_mm=60) -> np.ndarray:
    """Divide out uneven lighting and glare.

    The paper's brightness is estimated with a morphological closing wider
    than any part (dark parts are filled in by the paper around them), and the
    photo is divided by it, so "dark" means "darker than the paper here".
    """
    small = cv2.resize(gray, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    k = int(span_mm * ppm * 0.25) | 1
    bg = cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    bg = cv2.resize(cv2.GaussianBlur(bg, (0, 0), 5), (gray.shape[1], gray.shape[0])).astype(np.float32)
    return np.clip(gray.astype(np.float32) / np.maximum(bg, 1) * 200, 0, 255).astype(np.uint8)


def segment(rect_bgr: np.ndarray, min_area_px=2000, ppm=10.0, glare_lift=0.4):
    g = cv2.GaussianBlur(flatten_light(cv2.cvtColor(rect_bgr, cv2.COLOR_BGR2GRAY), ppm), (0, 0), 1.2)
    thr, _ = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Glare on the carbon weave lands just above Otsu's split, while paper seen
    # through a real hole is as bright as the sheet. Moving the split 40% of the
    # way up to the paper level keeps glare dark and holes bright.
    paper = float(np.median(g[g > thr]))
    thr = thr + glare_lift * (paper - thr)
    bright = (g > thr).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(bright, 8)
    sheet = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    cs, _ = cv2.findContours(sheet, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    filled = np.zeros_like(sheet)
    cv2.drawContours(filled, cs, -1, 1, -1)
    dark = ((filled == 1) & (bright == 0)).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(dark, 8)
    comps = [(k, st[k]) for k in range(1, n) if st[k, cv2.CC_STAT_AREA] >= min_area_px]
    return lab, comps, thr, g


def is_checker_square(mask: np.ndarray) -> bool:
    """A lone checkerboard square: nearly a filled rectangle with no holes."""
    cs, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if len(cs) != 1:
        return False
    rect_area = cv2.minAreaRect(cs[0])[1]
    return cv2.contourArea(cs[0]) > 0.93 * rect_area[0] * rect_area[1]


def parallax_correct(mask: np.ndarray, nadir_px, s: float) -> np.ndarray:
    """Remove thickness parallax.

    The silhouette S of a plate of thickness t is the union of its bottom face
    (true size) and its top face, which projects enlarged by s = h/(h-t) about
    the nadir. S ∩ (S shrunk by 1/s about the nadir) recovers the true shape to
    second order, for outlines and holes alike.
    """
    A = np.array([[1 / s, 0, nadir_px[0] * (1 - 1 / s)], [0, 1 / s, nadir_px[1] * (1 - 1 / s)]])
    shrunk = cv2.warpAffine(mask, A, (mask.shape[1], mask.shape[0]), flags=cv2.INTER_NEAREST)
    return mask & shrunk


def smooth_contour(c: np.ndarray, sigma=1.5) -> np.ndarray:
    c = c.reshape(-1, 2).astype(float)
    if len(c) < 10:
        return c
    k = int(3 * sigma) * 2 + 1
    pad = np.vstack([c[-k:], c, c[:k]])
    out = np.column_stack([cv2.GaussianBlur(pad[:, i].reshape(-1, 1), (1, k), sigma).ravel() for i in (0, 1)])
    return out[k:-k]


def solidity(c) -> float:
    a = cv2.contourArea(c)
    ha = cv2.contourArea(cv2.convexHull(c))
    return a / ha if ha > 0 else 0.0


def trace(part: Part, ppm: float, raw_mask=None, nadir_px=(0, 0), shift_per_px=0.0,
          min_hole_mm2=1.5, small_mm2=40.0):
    """Outline, cut-outs and holes of one part, in local mm coordinates.

    Large openings come from the parallax-corrected mask. Small round holes
    are measured on the raw silhouette instead: through a thick plate the
    camera sees a hole as a lens (bottom circle ∩ top circle shifted outward
    by delta = t*r/(h-t)). Its width across the radial direction is still the
    true diameter, and its centre is offset by delta/2, so both can be undone.
    """
    m = part.mask
    cs, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    hier = hier[0]
    outer_i = max((i for i in range(len(cs)) if hier[i][3] < 0), key=lambda i: cv2.contourArea(cs[i]))
    outer = smooth_contour(cs[outer_i]) / ppm
    mean = outer.mean(0)
    # orient along the minimum-area bounding box's long side (steadier than PCA
    # for symmetric plates)
    (_, _), (bw, bh), bang = cv2.minAreaRect(outer.astype(np.float32))
    ang = math.radians(bang if bw >= bh else bang + 90)
    R = np.array([[math.cos(-ang), -math.sin(-ang)], [math.sin(-ang), math.cos(-ang)]])

    def to_local(p):
        q = (np.atleast_2d(p) - mean) @ R.T
        q[:, 1] *= -1  # image y is down, CAD y is up
        return q

    o = to_local(outer)
    off = (o.min(0) + o.max(0)) / 2
    part.outline = o - off
    part.angle, part.origin = math.degrees(ang), tuple(mean)

    # large cut-outs: corrected mask
    for i, c in enumerate(cs):
        if hier[i][3] != outer_i:
            continue
        area_mm2 = cv2.contourArea(c) / ppm ** 2
        if area_mm2 < small_mm2:
            continue
        if solidity(c) < 0.8:
            continue  # ragged blob = glare patch on the carbon weave, not a cut-out
        part.cutouts.append(to_local(smooth_contour(c) / ppm) - off)

    # small holes: raw silhouette, lens model
    rm = raw_mask if raw_mask is not None else m
    rcs, rh = cv2.findContours(rm, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    rh = rh[0]
    router = max((i for i in range(len(rcs)) if rh[i][3] < 0), key=lambda i: cv2.contourArea(rcs[i]))
    for i, c in enumerate(rcs):
        if rh[i][3] != router:
            continue
        area_mm2 = cv2.contourArea(c) / ppm ** 2
        if area_mm2 < min_hole_mm2 or area_mm2 >= small_mm2:
            continue
        p = c.reshape(-1, 2).astype(float)
        ctr = p.mean(0)
        rvec = ctr - np.asarray(nadir_px, float)
        rn = np.linalg.norm(rvec)
        rhat = rvec / rn if rn > 1e-6 else np.array([1.0, 0.0])
        that = np.array([-rhat[1], rhat[0]])
        delta = shift_per_px * rn                     # px
        width = np.ptp(p @ that)                      # across: true diameter
        length = np.ptp(p @ rhat)                     # along: diameter - delta
        bbox_ctr = np.array([(p @ that).min() + width / 2, (p @ rhat).min() + length / 2])
        ctr = bbox_ctr[0] * that + bbox_ctr[1] * rhat
        expect = max(width - delta, 1)
        per = cv2.arcLength(c, True)
        circ = 4 * math.pi * cv2.contourArea(c) / per ** 2 if per else 0
        d_mm = width / ppm
        if abs(length - expect) < 0.18 * width + 2 and circ > 0.6 and d_mm < 12:
            true_ctr = ctr - rhat * delta / 2
            cl = to_local(true_ctr / ppm)[0] - off
            part.holes.append((float(cl[0]), float(cl[1]), round(float(d_mm), 2)))
        elif circ > 0.85 and d_mm < 12:
            # round but not lens-shaped (e.g. a hole whose wall is hidden by a
            # press insert or screw head): plain centroid + equal-area diameter
            cl = to_local(p.mean(0) / ppm)[0] - off
            part.holes.append((float(cl[0]), float(cl[1]), round(2 * math.sqrt(area_mm2 / math.pi), 2)))
        elif solidity(c) < 0.8 or (circ < 0.7 and area_mm2 < 20 and solidity(c) < 0.9):
            continue  # ragged glare / scuff mark, not a real cut-out
        else:
            cm = smooth_contour(c) / ppm
            part.cutouts.append(to_local(cm) - off)


def write_dxf(part: Part, path: str):
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    msp = doc.modelspace()
    msp.add_lwpolyline(part.outline.tolist(), close=True, dxfattribs={"layer": "OUTLINE"})
    for c in part.cutouts:
        msp.add_lwpolyline(c.tolist(), close=True, dxfattribs={"layer": "CUTOUTS"})
    for x, y, d in part.holes:
        msp.add_circle((x, y), d / 2, dxfattribs={"layer": "HOLES"})
    doc.saveas(path)


def resample_loop(pts, step=0.4, sigma=1.0):
    """Closed loop -> evenly spaced points (about `step` mm apart), lightly
    smoothed so the spline through them has no pixel wobble."""
    pts = np.asarray(pts, float)
    if np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([pts, pts[:1]]), axis=0), axis=1))]
    n = max(int(seg[-1] / step), 24)
    t = np.linspace(0, seg[-1], n, endpoint=False)
    loop = np.vstack([pts, pts[:1]])
    q = np.c_[np.interp(t, seg, loop[:, 0]), np.interp(t, seg, loop[:, 1])]
    if sigma > 0:
        k = np.arange(-3 * int(np.ceil(sigma)), 3 * int(np.ceil(sigma)) + 1)
        w = np.exp(-0.5 * (k / sigma) ** 2)
        w /= w.sum()
        q = np.c_[[np.convolve(np.r_[q[-len(k):, i], q[:, i], q[:len(k), i]], w, "same")[len(k):-len(k)] for i in (0, 1)]].T
    return q


def write_step(part: Part, path: str, step=0.4):
    """Solid STEP of the part, for CAD and FE work (see make_solid)."""
    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    from OCP.IFSelect import IFSelect_RetDone
    solid = make_solid(part, step)
    w = STEPControl_Writer()
    w.Transfer(solid, STEPControl_AsIs)
    if w.Write(path) != IFSelect_RetDone:
        raise RuntimeError("STEP write failed")
    return solid


def fit_lines_arcs(pts, tol=0.02, step=0.2):
    """Split a closed traced loop into straight lines and circular arcs that
    stay within `tol` mm of the (resampled, lightly smoothed) trace. Returns
    the closed point array and a list of (i, j, kind, mid_index)."""
    q = resample_loop(np.asarray(pts, float), step)
    n = len(q)
    qq = np.vstack([q, q[:1]])

    def circ3(a, b, c):
        d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
        if abs(d) < 1e-12:
            return None
        s2 = lambda p: p[0] ** 2 + p[1] ** 2
        ux = (s2(a) * (b[1] - c[1]) + s2(b) * (c[1] - a[1]) + s2(c) * (a[1] - b[1])) / d
        uy = (s2(a) * (c[0] - b[0]) + s2(b) * (a[0] - c[0]) + s2(c) * (b[0] - a[0])) / d
        return np.array([ux, uy]), float(np.hypot(a[0] - ux, a[1] - uy))

    def dev(i, j):
        a, b, sub = qq[i], qq[j], qq[i:j + 1]
        v = b - a
        L = np.hypot(*v)
        line = np.max(np.abs(v[0] * (sub[:, 1] - a[1]) - v[1] * (sub[:, 0] - a[0]))) / L if L > 0 else 9.0
        c = circ3(a, qq[(i + j) // 2], b)
        if c is None or c[1] > 2000:
            return line, "line"
        arc = np.max(np.abs(np.hypot(*(sub - c[0]).T) - c[1]))
        return (line, "line") if line <= arc else (arc, "arc")

    segs, i = [], 0
    while i < n:
        if i + 2 > n:                      # one step left: close with a line
            segs.append((i, n, "line", i))
            break
        best, j = i + 2, i + 2
        while j <= n:
            if dev(i, j)[0] > tol:
                break
            best = j
            j += 1 if j - i < 20 else max(1, (j - i) // 10)
        while dev(i, best)[0] > tol and best > i + 2:
            best -= 1
        best = min(best, n)
        segs.append((i, best, dev(i, best)[1], (i + best) // 2))
        i = best
    return qq, segs


def make_solid(part: Part, step=0.4, tol=0.02):
    """OCP solid of a flat part, made of plain CAD geometry so every importer
    (Onshape/Parasolid, SolidWorks, Ansys) reads it: each traced loop becomes
    straight lines and circular arcs within `tol` mm of the trace, holes are
    true circles, all on ONE planar face extruded by the part's thickness.
    Side walls are therefore planes and cylinders only (no B-splines).

    History (2026-12-20): v2.0 used one periodic B-spline per loop + boolean
    cuts; v2.1 split the splines into 8 edges without booleans. Onshape still
    dropped the top/bottom faces of the bottom plate, so v2.2 uses lines/arcs.
    Needs the OCP package (pip install cadquery-ocp)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire, BRepBuilderAPI_MakeFace
    from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.ShapeFix import ShapeFix_Shape
    from OCP.GC import GC_MakeArcOfCircle, GC_MakeSegment
    from OCP.gp import gp_Pnt, gp_Vec, gp_Circ, gp_Ax2, gp_Ax3, gp_Dir, gp_Pln

    def loop_wire(pts, ccw):
        qq, segs = fit_lines_arcs(pts, tol)
        q = qq[:-1]
        area2 = np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
        P3 = lambda k: gp_Pnt(float(qq[k][0]), float(qq[k][1]), 0.0)
        edges = []
        for i, j, kind, m in segs:
            if kind == "arc":
                edges.append(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(P3(i), P3(m), P3(j)).Value()).Edge())
            else:
                edges.append(BRepBuilderAPI_MakeEdge(GC_MakeSegment(P3(i), P3(j)).Value()).Edge())
        mw = BRepBuilderAPI_MakeWire()
        for e in edges:
            mw.Add(e)
        w = mw.Wire()
        if (area2 > 0) != ccw:      # outer loop anticlockwise, openings clockwise
            from OCP.TopoDS import TopoDS
            w = TopoDS.Wire(w.Reversed()) if hasattr(TopoDS, "Wire") else TopoDS.Wire_s(w.Reversed())
        return w

    t = float(part.thickness)
    mf = BRepBuilderAPI_MakeFace(gp_Pln(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))),
                                 loop_wire(part.outline, True))
    for c in part.cutouts:
        mf.Add(loop_wire(c, False))
    for x, y, d in part.holes:
        # axis pointing down = clockwise seen from above, as an opening must be
        circ = gp_Circ(gp_Ax2(gp_Pnt(float(x), float(y), 0), gp_Dir(0, 0, -1)), float(d) / 2)
        mf.Add(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circ).Edge()).Wire())
    face = mf.Face()
    solid = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, t)).Shape()
    fx = ShapeFix_Shape(solid)
    fx.Perform()
    solid = fx.Shape()
    if not BRepCheck_Analyzer(solid).IsValid():
        raise RuntimeError("solid failed the validity check")
    return solid

def write_stl(part: Part, path: str):
    import trimesh
    from shapely.geometry import Point, Polygon
    poly = Polygon(part.outline).buffer(0)
    for c in part.cutouts:
        poly = poly.difference(Polygon(c).buffer(0))
    for x, y, d in part.holes:
        poly = poly.difference(Point(x, y).buffer(d / 2, 48))
    mesh = trimesh.creation.extrude_polygon(poly, part.thickness)
    mesh.export(path)
    return mesh


# ----------------------------------------------------------------- debug art
def save_jpg(path, img, max_side=2200):
    k = max_side / max(img.shape[:2])
    if k < 1:
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    cv2.imwrite(path, img, [cv2.IMWRITE_JPEG_QUALITY, 88])


def draw_part_overlay(rect_bgr, parts, ppm, X0, Y0):
    """Corrected outlines (orange), cut-outs (cyan) and fitted holes (green)."""
    vis = (0.55 * rect_bgr).astype(np.uint8)
    for p in parts:
        cs, hier = cv2.findContours(p.mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        for c, hh in zip(cs, hier[0]):
            cv2.drawContours(vis, [c], -1, (0, 140, 255) if hh[3] < 0 else (255, 220, 0), 3)
    return vis


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo")
    ap.add_argument("--square", type=float, default=30.0, help="checker square size, mm")
    ap.add_argument("--out", default="photo2cad_out")
    ap.add_argument("--ppm", type=float, default=10.0, help="px per mm of the rectified image")
    ap.add_argument("--thickness", help="JSON file: part number -> thickness mm")
    ap.add_argument("--names", help="JSON file: part number -> file name, e.g. {\"1\": \"bottom_plate\"}")
    ap.add_argument("--focal-px", type=float, help="camera focal length in px (else estimated)")
    ap.add_argument("--no-parallax", action="store_true")
    ap.add_argument("--outline-parallax", action="store_true",
                    help="shrink outlines for thickness even when the focal length is only a guess")
    ap.add_argument("--snap-m3", action="store_true",
                    help="report holes measured 2.3-3.8 mm as 3.2 mm M3 clearance holes")
    ap.add_argument("--min-part-mm2", type=float, default=150, help="ignore dark specks smaller than this")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)

    img = cv2.imread(a.photo)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape

    # 1. corners
    pts = strong_corners(gray)
    known = label_clusters(pts, a.square)
    faint = grow_faint(gray, known, a.square)
    vis = img.copy()
    for q in known.values():
        cv2.circle(vis, tuple(int(v) for v in q), 16, (0, 0, 255), 5)
    for q in faint.values():
        cv2.circle(vis, tuple(int(v) for v in q), 16, (0, 200, 0), 5)
    save_jpg(f"{a.out}/01_corners.jpg", vis)
    visible = dict(known)          # corners on the uncovered part of the board
    known.update(faint)
    H, res = fit_h(known, a.square)
    print(f"corners: {len(known)} ({len(faint)} faint), fit rms {np.sqrt((res**2).mean()):.2f} px")

    # 2. rectify the whole photo onto the paper plane
    inv = np.linalg.inv(H)
    corners = cv2.perspectiveTransform(np.array([[[0, 0], [w, 0], [w, h], [0, h]]], float), inv)[0]
    X0, Y0 = corners.min(0)
    X1, Y1 = corners.max(0)
    X0, Y0, X1, Y1 = max(X0, -400), max(Y0, -400), min(X1, 800), min(Y1, 800)
    T = np.array([[1 / a.ppm, 0, X0], [0, 1 / a.ppm, Y0], [0, 0, 1]])
    size = (int((X1 - X0) * a.ppm), int((Y1 - Y0) * a.ppm))
    rect = cv2.warpPerspective(img, H @ T, size, flags=cv2.WARP_INVERSE_MAP | cv2.INTER_CUBIC)
    gvis = rect.copy()
    for k in range(int(X0 // a.square), int(X1 // a.square) + 1):
        x = int((k * a.square - X0) * a.ppm)
        cv2.line(gvis, (x, 0), (x, size[1]), (255, 140, 0), 2)
    for k in range(int(Y0 // a.square), int(Y1 // a.square) + 1):
        y = int((k * a.square - Y0) * a.ppm)
        cv2.line(gvis, (0, y), (size[0], y), (255, 140, 0), 2)
    save_jpg(f"{a.out}/02_rectified.jpg", rect)
    save_jpg(f"{a.out}/03_grid_check.jpg", gvis)

    # 3. camera height for the parallax correction
    f_guess = 0.78 * math.hypot(w, h)          # typical phone main camera
    f_est = focal_from_h(H, w / 2, h / 2)
    f_known = bool(a.focal_px) or bool(f_est and 0.5 * f_guess < f_est < 2.0 * f_guess)
    f = a.focal_px or (f_est if f_known else f_guess)
    if not f_known:
        # Without a trustworthy focal length the camera height is a guess, and
        # shrinking outlines by a guessed amount did worse than leaving them
        # (arm: 130.1 mm raw vs 131 mm caliper; corrected 126.3). Holes still
        # get the small lens-model centre fix.
        print(f"focal not measurable from this board view; guessing {f:.0f}px, outlines left uncorrected")
    nadir_mm, cam_h, tilt = camera_from_h(H, f, w / 2, h / 2)
    nadir_px = ((nadir_mm[0] - X0) * a.ppm, (nadir_mm[1] - Y0) * a.ppm)
    print(f"focal {f:.0f}px, camera {cam_h:.0f} mm above paper, tilt {tilt:.1f} deg")

    # 4. segment parts
    lab, comps, thr, gray_r = segment(rect, ppm=a.ppm)
    thick = {"default": 2.5}
    if a.thickness:
        thick.update(json.load(open(a.thickness)))
    # the checkerboard's own region (one square of margin) is never a part
    # corners of the printed board, in rectified pixels: board squares touch them, parts don't
    board_px = (np.array([[i * a.square, j * a.square] for (i, j) in visible], float) - [X0, Y0]) * a.ppm
    parts = []
    for k, st in comps:
        x, y, ww, hh, area = st
        if area < a.min_part_mm2 * a.ppm ** 2:
            continue
        if x == 0 or y == 0 or x + ww >= size[0] or y + hh >= size[1]:
            continue
        m = (lab == k).astype(np.uint8)
        if is_checker_square(m):
            continue
        near = cv2.dilate(m, np.ones((int(2 * a.ppm) + 1,) * 2, np.uint8))
        bx = np.clip(board_px.round().astype(int), 0, [size[0] - 1, size[1] - 1])
        if near[bx[:, 1], bx[:, 0]].any():
            continue  # this dark region is part of the checkerboard itself
        # a real part sits on white paper: the band just outside it is bright
        ring = cv2.dilate(m, np.ones((15, 15), np.uint8)) & (1 - cv2.dilate(m, np.ones((5, 5), np.uint8)))
        if np.mean(gray_r[ring > 0] > thr) < 0.8:
            continue
        parts.append(Part(id=len(parts) + 1, mask=m))
    pvis = rect.copy()
    for p in parts:
        p.thickness = float(thick.get(str(p.id), thick["default"]))
        pvis[p.mask > 0] = (0.45 * pvis[p.mask > 0] + np.array([0, 0, 140])).astype(np.uint8)
        ys, xs = np.nonzero(p.mask)
        cv2.putText(pvis, str(p.id), (int(xs.mean()) - 25, int(ys.mean()) + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 2.4, (255, 255, 255), 8)
        cv2.putText(pvis, str(p.id), (int(xs.mean()) - 25, int(ys.mean()) + 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 2.4, (20, 20, 20), 3)
    save_jpg(f"{a.out}/04_parts.jpg", pvis)

    # 5. parallax correction + tracing
    names = json.load(open(a.names)) if a.names else {}
    summary = []
    for p in parts:
        stem = f"part_{p.id:02d}" + (f"_{names[str(p.id)]}" if str(p.id) in names else "")
        raw = p.mask.copy()
        shift = 0.0
        if not a.no_parallax and p.thickness > 0:
            shift = p.thickness / (cam_h - p.thickness)
            if f_known or a.outline_parallax:
                s = cam_h / (cam_h - p.thickness)
                p.mask = parallax_correct(p.mask, nadir_px, s)
        trace(p, a.ppm, raw_mask=raw, nadir_px=nadir_px, shift_per_px=shift)
        if a.snap_m3:
            p.holes = [(x, y, 3.2 if 2.3 <= d <= 3.8 else d) for x, y, d in p.holes]
        write_dxf(p, f"{a.out}/{stem}.dxf")
        try:
            write_stl(p, f"{a.out}/{stem}.stl")
        except Exception as e:  # STL is a bonus; DXF is the main output
            print(f"part {p.id}: no STL ({e})")
        ext = p.outline.max(0) - p.outline.min(0)
        summary.append({"id": p.id, "name": names.get(str(p.id), ""), "thickness_mm": p.thickness, "length_mm": round(float(ext[0]), 2),
                        "width_mm": round(float(ext[1]), 2), "holes": [list(h_) for h_ in p.holes],
                        "cutouts": len(p.cutouts)})
    save_jpg(f"{a.out}/05_traced.jpg", draw_part_overlay(rect, parts, a.ppm, X0, Y0))
    json.dump({"corners": len(known), "fit_rms_px": float(np.sqrt((res ** 2).mean())),
               "camera_height_mm": cam_h, "parts": summary}, open(f"{a.out}/parts.json", "w"), indent=1)
    print(f"{len(parts)} parts written to {a.out}/")
    return parts, rect, (X0, Y0), H


if __name__ == "__main__":
    main()
