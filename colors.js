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
  dark: {   // graphite and safety orange
    background: "#161616",
    text:       "#eeeae3",
    muted:      "#9b958c",
    tile1:      "#3a3733",
    tile2:      "#24221f",
    tile3:      "#ff6a2b",
    tile3Hover: "#ff8550",
    onTile3:    "#161616",
    gridLines:  "#2a2825",
    rule:       "#2a2825",
    gearBig:    "#eeeae3",
    gearSmall:  "#ff6a2b",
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
