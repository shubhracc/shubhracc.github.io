// Shared by the site and the admin page: draws every 3D model in the CAD colours from colors.js.
/* ---------- CAD colours from colors.js ----------
   Each material in a model is sorted into the nearest named colour in
   CAD_COLORS (by hue and lightness) and drawn in that colour. */
const toLin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const toSrgb = (c) => (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);
function hexToLinear(hex) {
  const n = parseInt(hex.replace("#", ""), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => toLin(v / 255));
}
function colourName([r, g, b]) {
  const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2;
  const sat = max === min ? 0 : (max - min) / (1 - Math.abs(2 * l - 1));
  if (sat < 0.18 || max - min < 0.06) {
    return l > 0.88 ? "white" : l > 0.6 ? "lightgray" : l > 0.33 ? "gray" : l > 0.14 ? "darkgray" : "black";
  }
  let h = max === r ? ((g - b) / (max - min)) % 6 : max === g ? (b - r) / (max - min) + 2 : (r - g) / (max - min) + 4;
  h = (h * 60 + 360) % 360;
  if (h < 15 || h >= 330) return l < 0.3 ? "darkred" : "red";
  if (h < 40) return "orange";
  if (h < 70) return "yellow";
  if (h < 170) return "green";
  if (h < 255) return l > 0.6 ? "lightblue" : "blue";
  if (h < 290) return "purple";
  return "pink";
}
async function recolourModel(mv) {
  if (mv.hasAttribute("data-keep-colours") || !mv.model) return;
  for (const mat of mv.model.materials) {
    if (mat.ensureLoaded) await mat.ensureLoaded();
    const pbr = mat.pbrMetallicRoughness;
    if (!mat.userOriginal) mat.userOriginal = pbr.baseColorFactor.slice();
    const [r, g, b, a] = mat.userOriginal;
    const name = colourName([toSrgb(r), toSrgb(g), toSrgb(b)]);
    const target = CAD_COLORS[name];
    if (target) pbr.setBaseColorFactor([...hexToLinear(target), a]);
  }
}
document.addEventListener("load", (e) => {
  if (e.target.tagName === "MODEL-VIEWER") recolourModel(e.target);
}, true);

