# Writes a simple studio HDRI (equirectangular, Radiance .hdr): soft grey room,
# a big key softbox, a fill and a rim light. Also a PNG copy.
import numpy as np, sys
from PIL import Image
W, H = 512, 256
u = (np.arange(W) + .5) / W; v = (np.arange(H) + .5) / H
lon = (u - .5) * 2 * np.pi; lat = (.5 - v) * np.pi
LON, LAT = np.meshgrid(lon, lat)
d = np.stack([np.cos(LAT) * np.sin(LON), np.sin(LAT), np.cos(LAT) * np.cos(LON)], -1)
img = np.zeros((H, W, 3))
# room: brighter above, darker floor
base = 0.18 + 0.22 * np.clip(d[..., 1], 0, 1) - 0.08 * np.clip(-d[..., 1], 0, 1)
img += base[..., None] * np.array([1.0, 0.98, 0.96])
def softbox(dirv, size, power, tint=(1, 1, 1)):
    dirv = np.array(dirv, float); dirv /= np.linalg.norm(dirv)
    c = d @ dirv
    ang = np.arccos(np.clip(c, -1, 1))
    m = np.clip((size - ang) / (size * 0.25), 0, 1)   # soft edge
    return m[..., None] * power * np.array(tint)
img += softbox([-0.6, 0.7, 0.8], 0.42, 9.0)                # key: top front left
img += softbox([0.9, 0.25, 0.5], 0.35, 3.0, (1, .97, .95)) # fill: right
img += softbox([0.2, 0.5, -1.0], 0.30, 6.0)                # rim: behind
img += softbox([0, 1, 0], 0.5, 2.5)                        # overhead
def write_hdr(path, rgb):
    m = rgb.max(-1); e = np.zeros_like(m, dtype=np.int32); mant = np.zeros_like(m)
    nz = m > 1e-32
    mant[nz], e[nz] = np.frexp(m[nz])
    scale = np.where(nz, mant * 256.0 / np.where(nz, m, 1), 0)
    rgbe = np.zeros(rgb.shape[:2] + (4,), np.uint8)
    rgbe[..., :3] = np.clip(rgb * scale[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = np.where(nz, e + 128, 0).astype(np.uint8)
    with open(path, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n" % rgb.shape[:2])
        f.write(rgbe.tobytes())
write_hdr(sys.argv[1], img.astype(np.float32))
Image.fromarray((np.clip(img / (1 + img), 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).save(sys.argv[2])
