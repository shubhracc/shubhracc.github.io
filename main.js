/* Home page and project pages. Words come from content.js, projects from
   projects.js, colours from colors.js. Links: #/<project-id> opens a project,
   #/about, #/projects and #/contact scroll the home page. */
{
const T = window.SITE_TEXT || {};
const P = window.PROJECTS || [];
const $ = (s) => document.querySelector(s);
const esc = (s = "") => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// keep "co-op" on one line
const nw = (html) => html.replace(/\b(co-op|\d+[–-]\d+%?)/gi, '<span class="nw">$1</span>');
// only web, email and phone addresses (or files on this site) may become links
const safeUrl = (u) => { try { return /^(https?|mailto|tel):$/.test(new URL(u, location.href).protocol) ? u : "#"; } catch (e) { return "#"; } };
const paras = (v) => (Array.isArray(v) ? v : [v || ""]).filter((x) => String(x).trim()).map((x) => `<p>${nw(esc(x))}</p>`).join("");

// Each project's section is tinted with its "tint" colour from projects.js (the
// light-mode colour). The dark-mode and muted text colours are worked out from it.
const FALLBACK = ["#cfe0d8", "#efdcb0", "#d6e4f0", "#f0d6e2"];
function hexToHsl(hex) {
  const n = parseInt(String(hex).replace("#", ""), 16);
  const r = ((n >> 16) & 255) / 255, g = ((n >> 8) & 255) / 255, b = (n & 255) / 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  const s = d ? d / (1 - Math.abs(2 * l - 1)) : 0;
  const h = !d ? 0 : mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [(h * 60 + 360) % 360, s * 100, l * 100];
}
const hsl = (h, s, l) => `hsl(${h.toFixed(0)} ${s.toFixed(0)}% ${l.toFixed(0)}%)`;
const roomStyle = (p, i) => {
  const t = /^#[0-9a-f]{6}$/i.test(p.tint || "") ? p.tint : FALLBACK[i % FALLBACK.length];
  const [h, sat] = hexToHsl(t);
  const dark = hsl(h, sat * .62, 17);
  return `--room: light-dark(${t}, ${dark}); --room-muted: light-dark(${hsl(h, sat * .4, 35)}, ${hsl(h, sat * .55, 73)}); --room-deep: ${dark};`;
};
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const pic = (p) => p.cover;
const link = (id) => "#/" + encodeURIComponent(id);
// 3D viewer lighting, matched to the ray-traced pictures
const VIEWER = `environment-image="neutral" tone-mapping="neutral" exposure="1.05" shadow-intensity="1" shadow-softness="0.8"`;

function contents(p) {
  const c = [], models = (p.media || []).filter((m) => m.type === "model").length;
  const NUM = ["", "a", "two", "three", "four", "five"];
  for (const m of p.media || []) {
    if (m.type === "model") c.push(models > 1 ? `${NUM[models] || models} 3D models you can turn` : "a 3D model you can turn");
    if (m.type === "drawing") c.push(`${(m.pages || []).length} drawing sheets`);
    if (m.type === "image") c.push("pictures");
    if (m.type === "code") c.push("the code");
  }
  const u = [...new Set(c)];
  return u.length ? "Inside: " + (u.length > 1 ? u.slice(0, -1).join(", ") + " and " + u.at(-1) : u[0]) + "." : "";
}

/* ---------- site text ---------- */
document.querySelectorAll("[data-t]").forEach((el) => { if (T[el.dataset.t]) el.textContent = T[el.dataset.t]; });
document.querySelectorAll("[data-p]").forEach((el) => { el.innerHTML = paras(T[el.dataset.p]); });
const hrefs = { email: T.email && "mailto:" + T.email, linkedin: T.linkedin, resume: T.resume };
document.querySelectorAll("[data-link]").forEach((el) => {
  if (hrefs[el.dataset.link]) el.href = safeUrl(hrefs[el.dataset.link]);
  if (el.dataset.show === "email" && T.email) el.textContent = T.email;
});
// tools read best one group per line
$("#tools").innerHTML = (Array.isArray(T.tools) ? T.tools : [T.tools || ""]).join(" ").split(/(?<=\.)\s+/)
  .map((x) => x.trim().replace(/\.$/, "")).filter(Boolean).map((x) => `<li>${esc(x)}</li>`).join("");
$("#lede").innerHTML = nw(esc((T.intro || [])[0] || ""));
$("#year").textContent = new Date().getFullYear();
if (T.heroCaption) $("#pictured").textContent = T.heroCaption;
if (T.contactLine) $("#contact-line").textContent = T.contactLine;

/* ---------- work timeline: each role as a bar across the years ---------- */
const MONTHS = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };
const now = new Date(), nowY = now.getFullYear() + now.getMonth() / 12;
function span(when) {
  const [a, b] = String(when).split(/[–-]/).map((s) => s.trim());
  const yr = (s, fallback) => (s.match(/\d{4}/) || [fallback])[0];
  const mo = (s, dflt) => { const m = s.toLowerCase().match(/[a-z]{3}/); return m && m[0] in MONTHS ? MONTHS[m[0]] : dflt; };
  const endY = b ? +yr(b) : null, startY = +yr(a, endY);
  const start = startY + mo(a, 0) / 12;
  const end = b ? endY + (mo(b, 11) + 1) / 12 : nowY;
  return { start, end, ongoing: !b };
}
const work = (T.work || []).map((w) => ({ ...w, ...span(w.when) })).filter((w) => !isNaN(w.start));
if (work.length) {
  const y0 = Math.floor(Math.min(...work.map((w) => w.start))), y1 = Math.ceil(Math.max(nowY, ...work.map((w) => w.end)));
  const n = y1 - y0, pct = (y) => ((y - y0) / n) * 100;
  $("#years").style.gridTemplateColumns = `repeat(${n}, 1fr)`;
  $("#years").innerHTML = Array.from({ length: n }, (_, i) => `<span>${y0 + i}</span>`).join("");
  work.sort((a, b) => b.start - a.start);
  $("#rows").innerHTML = work.map((w) => `<li>
      <div class="role"><b>${esc(w.title.replace(/\.$/, ""))}</b><span>${esc(w.when)}</span></div>
      <p class="did">${w.text ? nw(esc(w.text)) : ""}</p>
      <div class="track"><i class="bar${w.ongoing ? " now" : ""}" style="left:${pct(w.start).toFixed(2)}%;width:${(pct(w.end) - pct(w.start)).toFixed(2)}%"></i></div>
    </li>`).join("");
}

/* ---------- project rooms and the plain list ---------- */
const featured = P.filter((p) => p.cover), rest = P.filter((p) => !p.cover);
$("#rooms").innerHTML = featured.map((p, i) => `
  <section class="room" style="${roomStyle(p, i)}">
    <div class="room-in">
      <a class="room-pic" href="${link(p.id)}" tabindex="-1" aria-hidden="true"><img src="${esc(pic(p))}" alt="" loading="lazy" /></a>
      <div>
        <h3><a href="${link(p.id)}">${esc(p.title)}</a></h3>
        <p class="facts">${p.where ? `<span>${esc(p.where)}</span>` : ""}${p.when ? `<span>${esc(p.when)}</span>` : ""}</p>
        <p class="sum">${esc(p.summary)}</p>
        <p class="has">${esc(contents(p))}</p>
        <a class="btn" href="${link(p.id)}">Open the project</a>
      </div>
    </div>
  </section>`).join("");
$("#others").innerHTML = rest.map((p) => `
  <article class="other">
    <h3>${esc(p.title)}</h3>
    <p class="facts">${[p.where, p.when].filter(Boolean).map(esc).join(", ")}</p>
    <p>${esc(p.summary)}</p>
  </article>`).join("");

/* ---------- one project ---------- */
function mediaBlock(m) {
  const cap = m.caption ? `<figcaption>${esc(m.caption)}</figcaption>` : "";
  if (m.type === "model") return `<figure><model-viewer src="${esc(m.src)}" alt="${esc(m.caption || "3D model")}" camera-controls
      camera-orbit="${esc(m.orbit || "35deg 70deg auto")}" auto-rotate rotation-per-second="10deg" interaction-prompt="none"
      ${VIEWER} ${m.recolor === false ? "data-keep-colours" : ""}></model-viewer>
      <figcaption>${esc(m.caption || "3D model")}. Drag to turn it, scroll or pinch to zoom.</figcaption></figure>`;
  if (m.type === "image") return `<figure><img class="photo" src="${esc(m.src)}" alt="${esc(m.caption || "")}" loading="lazy" data-zoom="${esc(m.src)}" />${cap}</figure>`;
  if (m.type === "drawing") return `<figure><div class="sheets">${(m.pages || []).map((s, i) =>
      `<button type="button" data-zoom="${esc(s)}" aria-label="Sheet ${i + 1}, open full size"><img src="${esc(s)}" alt="Sheet ${i + 1}" loading="lazy" /></button>`).join("")}</div>
      <figcaption>${esc(m.caption || "Drawing")}. Click a sheet to see it full size.${m.pdf ? ` <a href="${esc(safeUrl(m.pdf))}" target="_blank" rel="noopener">Open the PDF</a>` : ""}</figcaption></figure>`;
  if (m.type === "code") {
    const name = m.src.split("/").pop();
    const lang = LANG[langOf(m.src)];
    return `<details class="code" data-src="${esc(m.src)}"><summary><span class="what">${esc(m.caption || name)}<span class="meta">${esc(name)}${lang ? ", " + lang.name : ""}</span></span><span class="toggle"></span></summary><pre><code>Loading…</code></pre></details>`;
  }
  if (m.type === "pdf") return `<figure><object class="pdf" data="${esc(safeUrl(m.src))}#view=FitH" type="application/pdf"><a href="${esc(safeUrl(m.src))}" target="_blank" rel="noopener">Open the PDF</a></object>
      <figcaption>${esc(m.caption || "PDF")}. <a href="${esc(safeUrl(m.src))}" target="_blank" rel="noopener">Open it in a new tab</a></figcaption></figure>`;
  if (m.type === "file") return `<p class="file"><a href="${esc(safeUrl(m.src))}" target="_blank" rel="noopener">${esc(m.caption || m.src.split("/").pop())}</a></p>`;
  if (m.type === "video") return m.loop
    ? `<figure><video class="photo" src="${esc(m.src)}" autoplay loop muted playsinline preload="auto"></video>${cap}</figure>`
    : `<figure><video class="photo" src="${esc(m.src)}" controls playsinline preload="metadata"></video>${cap}</figure>`;
  return "";
}
// photos that follow each other sit side by side
function mediaRuns(list) {
  const out = []; let run = [];
  const flush = () => { if (run.length) out.push(run.length > 1 ? `<div class="photos${run.length === 3 ? " trio" : ""}">${run.map(mediaBlock).join("")}</div>` : mediaBlock(run[0])); run = []; };
  // "wide": true keeps a photo on its own row, full width, uncropped
  for (const m of list) { if (m.type === "image" && !m.wide) run.push(m); else { flush(); out.push(mediaBlock(m)); } }
  flush();
  return out.join("");
}
function renderProject(p) {
  const i = featured.indexOf(p), next = featured[(i + 1) % featured.length];
  const facts = [["For", p.where], ["When", p.when], ["Tools", (p.tags || []).join(", ")], ["What's here", cap(contents(p).replace(/^Inside: /, "").replace(/\.$/, ""))]]
    .filter(([, v]) => v).map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("");
  $("#project").innerHTML = `
    <header class="p-head" style="${roomStyle(p, Math.max(i, 0))}">
      <nav class="nav" aria-label="Main"><a class="home" href="#/">Shubhra Chowdhury</a>
        <div class="links"><a href="#/projects">Projects</a><a href="#/about">About</a><a href="${esc(safeUrl(T.resume || ""))}" target="_blank" rel="noopener">Resume</a><a href="#/contact">Contact</a><button class="mode" type="button" aria-label="Switch light or dark">Dark</button></div></nav>
      <div class="p-top">
        <div><a class="back" href="#/projects">All projects</a><h1>${esc(p.title)}</h1><dl class="p-facts">${facts}</dl></div>
        ${p.cover ? `<div class="p-pic"><img src="${esc(pic(p))}" alt="" /></div>` : ""}
      </div>
    </header>
    <div class="p-body" style="${roomStyle(p, Math.max(i, 0))}">
      <div class="prose">${paras(p.body && p.body.length ? p.body : p.summary)}</div>
      <div class="media">${mediaRuns(p.media || [])}</div>
    </div>
    ${next && next !== p ? `<a class="next" href="${link(next.id)}" style="${roomStyle(next, featured.indexOf(next))}"><div class="next-in">
      <div><span>Next project</span><b>${esc(next.title)}</b></div><img src="${esc(pic(next))}" alt="" loading="lazy" /></div></a>` : ""}`;
  // looping videos: start them explicitly, since autoplay can be skipped on inserted HTML
  document.querySelectorAll("#project video[loop]").forEach((v) => { v.muted = true; v.play().catch(() => {}); });
}

/* ---------- routing ----------
   #/<project-id> opens a project; #/about, #/projects, #/contact (or a plain
   #about) scroll the home page; anything else is the top of the home page. */
const SECTIONS = { "": "top", top: "top", projects: "projects", about: "about", contact: "contact" };
function route() {
  let id = location.hash.replace(/^#\/?/, "");
  try { id = decodeURIComponent(id); } catch (e) { id = ""; }  // a mangled link opens the home page
  const p = P.find((x) => x.id === id);
  $("#top").hidden = !!p; $("#home").hidden = !!p; $("#project").hidden = !p;
  if (p) { renderProject(p); sync(); document.title = `${p.title}, Shubhra Chowdhury`; window.scrollTo(0, 0); return; }
  document.title = "Shubhra Chowdhury";
  const el = document.getElementById(SECTIONS[id] || id);
  if (el && el.id !== "top") requestAnimationFrame(() => el.scrollIntoView());
  else window.scrollTo(0, 0);
}
// clicking a link to the section you're already on still scrolls there
document.addEventListener("click", (e) => {
  const a = e.target.closest('a[href^="#"]');
  if (a && a.getAttribute("href") === location.hash) { e.preventDefault(); route(); }
});
addEventListener("hashchange", route);

/* ---------- code viewer: light syntax colouring, line numbers, colour swatches ---------- */
const LANG = {
  fs: { name: "FeatureScript", line: "//", kw: "FeatureScript import export const function returns return is var for in if else while continue break annotation precondition defineFeature true false undefined", types: "string number map boolean array Query Context Id" },
  py: { name: "Python", line: "#", kw: "def return if elif else for in import from as with while not and or None True False class try except finally lambda yield pass raise is global break continue", types: "int float str list dict tuple bool set self" },
  js: { name: "JavaScript", line: "//", kw: "const let var function return if else for of in while new class import export from true false null undefined async await", types: "" },
  c: { name: "C++", line: "//", kw: "include define ifdef ifndef endif pragma if else for while do return switch case default break continue const static void true false struct class new delete sizeof unsigned signed HIGH LOW INPUT OUTPUT INPUT_PULLUP", types: "int long short float double char bool byte size_t uint8_t uint16_t uint32_t int8_t int16_t int32_t String" },
};
LANG.ino = { ...LANG.c, name: "Arduino" };
const langOf = (src) => ({ fs: "fs", py: "py", js: "js", c: "c", cpp: "c", h: "c", ino: "ino" }[src.split(".").pop().toLowerCase()]);
function highlight(text, lang) {
  const L = LANG[lang];
  if (!L) return text.split("\n").map(esc);
  const kw = new Set(L.kw.split(" ")), types = new Set(L.types.split(" ").filter(Boolean));
  const line = L.line === "#" ? "#[^\\n]*" : "\\/\\/[^\\n]*|\\/\\*[\\s\\S]*?\\*\\/";
  const re = new RegExp(`(${line})|("""[\\s\\S]*?"""|'\'\'[\\s\\S]*?'\'\')|("(?:\\\\.|[^"\\\\\\n])*"|'(?:\\\\.|[^'\\\\\\n])*')|(\\b\\d+(?:\\.\\d+)?\\b)|([A-Za-z_]\\w*)(?=\\s*\\()|([A-Za-z_]\\w*)`, "g");
  const toks = []; let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) toks.push(["", text.slice(last, m.index)]);
    const cls = m[1] ? "c" : m[2] ? "d" : m[3] ? "s" : m[4] ? "n" : m[5] ? (kw.has(m[5]) ? "k" : "f") : kw.has(m[6]) ? "k" : types.has(m[6]) ? "t" : "";
    toks.push([cls, m[0]]); last = re.lastIndex;
  }
  toks.push(["", text.slice(last)]);
  const lines = [""];
  for (const [cls, t] of toks) t.split("\n").forEach((part, i) => {
    if (i) lines.push("");
    if (part) lines[lines.length - 1] += cls ? `<span class="${cls}">${esc(part)}</span>` : esc(part);
  });
  // rows like ["name", r, g, b] get a swatch of that colour
  const raw = text.split("\n");
  return lines.map((h, i) => {
    const c = (raw[i] || "").match(/^\s*\[\s*"[^"]*"\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\]/);
    return c ? h + `<i class="sw" style="background:rgb(${c[1]},${c[2]},${c[3]})" title="rgb(${c[1]}, ${c[2]}, ${c[3]})"></i>` : h;
  });
}
document.addEventListener("toggle", async (e) => {
  const d = e.target;
  if (!d.matches || !d.matches("details.code") || !d.open || d.dataset.loaded) return;
  d.dataset.loaded = "1";
  const box = d.querySelector("code");
  try {
    const text = (await (await fetch(d.dataset.src)).text()).replace(/\s+$/, "");
    const lines = highlight(text, langOf(d.dataset.src));
    box.innerHTML = lines.map((h) => `<span class="ln">${h || " "}</span>`).join("");
    box.style.setProperty("--gw", String(lines.length).length + 1 + "ch");
    const meta = d.querySelector(".meta"); if (meta) meta.textContent += `, ${lines.length} lines`;
  } catch (err) { box.textContent = "The file didn't load. Try reloading the page."; }
}, true);
const box = $("#lightbox");
document.addEventListener("click", (e) => {
  const z = e.target.closest("[data-zoom]");
  if (z) { box.querySelector("img").src = z.dataset.zoom; box.hidden = false; box.querySelector(".close").focus(); }
  else if (!box.hidden && box.contains(e.target)) box.hidden = true;
});
addEventListener("keydown", (e) => { if (e.key === "Escape") box.hidden = true; });

/* ---------- light / dark ---------- */
const sync = () => document.querySelectorAll(".mode").forEach((b) => { b.textContent = document.documentElement.dataset.theme === "dark" ? "Light" : "Dark"; });
document.addEventListener("click", (e) => {
  if (!e.target.closest(".mode")) return;
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applySiteTheme(next); try { localStorage.setItem("theme", next); } catch (err) {}
  sync();
});
sync();
route();
// play the opening once; coming back from a project shouldn't replay it
setTimeout(() => $("#top").classList.add("settled"), 2600);
}
