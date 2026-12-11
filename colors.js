/*
  COLOURS
  =======
  Every colour on the site lives in this file. Change a value here and it
  changes everywhere. Colours are normal hex codes, like "#b22824".
*/

/* ---------- Website colours ---------- */
const SITE_COLORS = {
  light: {
    background: "#f4f3f0",   // page
    text:       "#1a1a1a",
    muted:      "#5f5b56",   // dates, captions
    accent:     "#e8571e",   // the orange opening and contact footer
    onAccent:   "#1a1a1a",   // text on the orange
    band:       "#1d1c1b",   // the dark About band
    onBand:     "#f1eee9",   // text on the About band
    lines:      "#d9d6d0",
    panel:      "#ffffff",   // behind the 3D models and PDFs
  },
  dark: {
    background: "#131313",
    text:       "#eeece8",
    muted:      "#a8a39c",
    accent:     "#e8571e",
    onAccent:   "#1a1a1a",
    band:       "#0b0b0b",
    onBand:     "#f1eee9",
    lines:      "#2c2b29",
    panel:      "#1c1c1c",
  },
};
/* Each project's section colour is its "tint" in projects.js (or the admin
   Edit text tab), not here. */

/* ---------- CAD colours ----------
  Every part of every 3D model is sorted into one of these by its colour in
  Onshape, then drawn in the colour below. Change "red" and every red part on
  every model changes. (Models marked recolor: false in projects.js, like the
  3D scan, keep their own colours.)
*/
const CAD_COLORS = {
  black:     "#1a1a1a",
  darkgray:  "#404040",
  gray:      "#5c5c5c",
  lightgray: "#9a9a9a",
  white:     "#f2f2f2",
  red:       "#b22824",
  darkred:   "#5a1a1e",
  orange:    "#f07a1a",
  yellow:    "#e8d44d",
  green:     "#4f9a5a",
  blue:      "#2f6fe0",
  lightblue: "#4c88bd",
  purple:    "#7b5ac9",
  pink:      "#e07aa8",
};

/* ---------- applies the colours (no need to edit below) ---------- */
function applySiteTheme(mode) {
  const c = SITE_COLORS[mode] || SITE_COLORS.light;
  const root = document.documentElement;
  for (const [k, v] of Object.entries(c)) {
    root.style.setProperty("--" + k.replace(/[A-Z0-9]/g, (m) => "-" + m.toLowerCase()), v);
  }
  root.dataset.theme = mode;
  root.style.colorScheme = mode;
}
function savedTheme() {
  try { const t = localStorage.getItem("theme"); if (t) return t; } catch (e) {}
  return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}
applySiteTheme(savedTheme());
