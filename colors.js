/*
  COLOURS
  =======
  Every colour on the site lives in this file. Change a value here and it
  changes everywhere. Colours are normal hex codes, like "#b22824".
*/

/* ---------- Website colours ---------- */
const SITE_COLORS = {
  light: {   // drafting vellum: cool grey with safety orange
    background: "#e6e9ec",
    text:       "#15191d",
    muted:      "#5d656e",
    tile1:      "#b8c0c8",
    tile2:      "#d6dbe0",
    tile3:      "#e5531a",
    tile3Hover: "#bf4310",
    onTile3:    "#ffffff",
    gridLines:  "#d0d5db",
    rule:       "#d3d8dd",
    gearBig:    "#15191d",
    gearSmall:  "#e5531a",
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
