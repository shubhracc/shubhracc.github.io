/*
  COLOURS
  =======
  Every colour on the site lives in this file. Change a value here and it
  changes everywhere. Colours are normal hex codes, like "#b22824".
*/

/* ---------- Website colours ---------- */
const SITE_COLORS = {
  light: {
    background: "#ffffff",
    text:       "#111111",
    muted:      "#5c5c5c",   // dates, captions, small labels
    tile1:      "#c9aaa4",   // mauve blocks
    tile2:      "#f6e3e1",   // blush blocks (intro, project headers)
    tile3:      "#9fbea0",   // sage blocks (buttons, top band)
    tile3Hover: "#6f9572",
    onTile3:    "#ffffff",   // text on the sage buttons
    gridLines:  "#d6cecc",   // graph-paper lines
    rule:       "#e4dcda",   // thin dividing lines
    gearBig:    "#111111",
    gearSmall:  "#9c7a73",
  },
  dark: {
    background: "#151414",
    text:       "#f1ecea",
    muted:      "#a39b98",
    tile1:      "#5b4844",
    tile2:      "#2f2626",
    tile3:      "#47634a",
    tile3Hover: "#5d8160",
    onTile3:    "#f1ecea",
    gridLines:  "#2e2b2a",
    rule:       "#2e2b2a",
    gearBig:    "#f1ecea",
    gearSmall:  "#c9aaa4",
  },
};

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
