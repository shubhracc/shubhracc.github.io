// Renders the pages from projects.js and handles the #/ links.

/* How the 3D models are lit and shown. */
const VIEWER = `environment-image="assets/studio.hdr" tone-mapping="neutral" exposure="1.2"
  shadow-intensity="1" shadow-softness="0.5"`;
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const $ = (sel) => document.querySelector(sel);
const esc = (s = "") => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const metaLine = (p) => [p.where, p.when].filter(Boolean).map(esc).join(" · ");

$("#year").textContent = new Date().getFullYear();

/* Projects: the hand-written ones in projects.js plus any added from the
   admin page (projects-added.js, written automatically). */
const PROJECTS_ALL = (() => {
  const list = window.PROJECTS.map((p) => ({ ...p, media: [...(p.media || [])] }));
  for (const a of window.ADDED_PROJECTS || []) {
    const target = a.addTo && list.find((p) => p.id === a.addTo);
    if (target) target.media.push(...(a.media || []));
    else if (!a.addTo) list.unshift(a);
  }
  return list;
})();

/* ---------- site text from content.js ---------- */
function renderText() {
  const T = window.SITE_TEXT || {};
  const paras = (v) => (Array.isArray(v) ? v : String(v || "").split(/\n\s*\n/)).filter((x) => x.trim()).map((x) => `<p>${esc(x)}</p>`).join("");
  document.querySelectorAll("[data-t]").forEach((el) => { if (T[el.dataset.t] != null) el.textContent = T[el.dataset.t]; });
  document.querySelectorAll("[data-p]").forEach((el) => { el.innerHTML = paras(T[el.dataset.p]); });
  const hrefs = { email: T.email && "mailto:" + T.email, linkedin: T.linkedin, resume: T.resume };
  document.querySelectorAll("[data-link]").forEach((el) => {
    const h = hrefs[el.dataset.link];
    if (h) el.href = h; else if (el.dataset.link === "resume") el.hidden = true;
    if (el.dataset.show === "email" && T.email) el.textContent = T.email;
  });
  const band = document.querySelector(".band"); if (band) band.hidden = !T.band;
  $("#cv").innerHTML = (T.work || []).map((w) => `<dt>${esc(w.when || "")}</dt>
    <dd><strong>${esc(w.title || "")}</strong> ${esc(w.text || "")}</dd>`).join("");
}

/* ---------- home page ---------- */
function renderHome() {
  const withCover = PROJECTS_ALL.filter((p) => p.cover);
  const rest = PROJECTS_ALL.filter((p) => !p.cover);

  $("#project-grid").innerHTML = withCover.map((p) => `
    <a class="card" href="#/${p.id}">
      <div class="cover">${p.coverModel
        ? `<model-viewer src="${p.coverModel}" poster="${p.cover}" alt="${esc(p.title)}" loading="lazy"
             camera-orbit="${esc(p.coverOrbit || "35deg 70deg auto")}" auto-rotate auto-rotate-delay="0"
             rotation-per-second="14deg" interaction-prompt="none" disable-zoom disable-pan
             ${VIEWER} ${p.recolor === false ? 'data-keep-colours' : ""}></model-viewer>`
        : `<img src="${p.cover}" alt="${esc(p.title)}" loading="lazy" />`}</div>
      <h3>${esc(p.title)}</h3>
      <p class="meta">${metaLine(p)}</p>
      <p>${esc(p.summary)}</p>
    </a>`).join("");

  $("#project-list").innerHTML = rest.map((p) => `
    <li>
      <div><strong>${esc(p.title)}</strong><p class="meta">${metaLine(p)}</p></div>
      <p>${esc(p.summary)}</p>
    </li>`).join("");
}

/* ---------- one project ---------- */
function mediaBlock(m) {
  const cap = m.caption ? `<figcaption>${esc(m.caption)}</figcaption>` : "";
  if (m.type === "model") {
    return `<figure>
      <model-viewer src="${m.src}" alt="${esc(m.caption || "3D model")}" camera-controls
        camera-orbit="${esc(m.orbit || "35deg 70deg auto")}"
        auto-rotate rotation-per-second="12deg" ${VIEWER} interaction-prompt="none" ${m.recolor === false ? "data-keep-colours" : ""}></model-viewer>
      <figcaption>${esc(m.caption || "")} · drag to rotate, scroll to zoom</figcaption>
    </figure>`;
  }
  if (m.type === "image") {
    return `<figure><img class="photo" src="${m.src}" alt="${esc(m.caption || "")}" />${cap}</figure>`;
  }
  if (m.type === "drawing") {
    const pdf = m.pdf ? ` · <a href="${m.pdf}" target="_blank" rel="noopener">PDF</a>` : "";
    return `<figure><div class="sheets">${m.pages
      .map((src, i) => `<img src="${src}" alt="Sheet ${i + 1}" loading="lazy" />`).join("")}</div>
      <figcaption>${esc(m.caption || "Drawing")}${pdf}</figcaption></figure>`;
  }
  if (m.type === "pdf") {
    return `<figure><object class="pdf" data="${m.src}#view=FitH" type="application/pdf">
        <a href="${m.src}" target="_blank" rel="noopener">Open the PDF</a></object>
      <figcaption>${esc(m.caption || "PDF")} · <a href="${m.src}" target="_blank" rel="noopener">Open full size</a></figcaption></figure>`;
  }
  if (m.type === "video") {
    return `<figure><video class="photo" src="${m.src}" controls playsinline preload="metadata"></video>${cap}</figure>`;
  }
  if (m.type === "code") {
    const name = m.src.split("/").pop();
    return `<details class="code" data-src="${m.src}"><summary>${esc(m.caption || name)} <span class="meta">${esc(name)}</span></summary>
      <pre><code>Loading…</code></pre><p class="file-link"><a href="${m.src}" download>↓ Download ${esc(name)}</a></p></details>`;
  }
  if (m.type === "file") {
    const name = m.src.split("/").pop();
    return `<p class="file-link"><a href="${m.src}" download>↓ ${esc(m.caption || name)}</a> <span class="meta">${esc(name.split(".").pop().toUpperCase())}</span></p>`;
  }
  return "";
}

function renderProject(p) {
  const body = (p.body || [p.summary]).map((t) => `<p>${esc(t)}</p>`).join("");
  const media = (p.media || []).map(mediaBlock).join("");
  $("#project").innerHTML = `
    <a class="back" href="#/">← All projects</a>
    <div class="project-head">
      <h1>${esc(p.title)}</h1>
      <p class="meta">${metaLine(p)}</p>
      ${body}
      <p class="tags">${(p.tags || []).map(esc).join(" / ")}</p>
    </div>
    ${media}`;
}

/* ---------- routing: #/  #/about  #/<project-id> ---------- */
function route() {
  const id = location.hash.replace(/^#\/?/, "");
  document.querySelectorAll(".view").forEach((v) => (v.hidden = true));
  const p = PROJECTS_ALL.find((x) => x.id === id);
  if (id === "about") {
    $("#about").hidden = false;
    document.title = "About · Shubhra Chowdhury";
  } else if (p) {
    renderProject(p);
    $("#project").hidden = false;
    document.title = `${p.title} · Shubhra Chowdhury`;
  } else {
    $("#home").hidden = false;
    document.title = "Shubhra Chowdhury";
  }
  window.scrollTo(0, 0);
}
addEventListener("hashchange", route);

/* ---------- code files load when opened ---------- */
document.addEventListener("toggle", async (e) => {
  const d = e.target;
  if (!d.matches || !d.matches("details.code") || !d.open || d.dataset.loaded) return;
  d.dataset.loaded = "1";
  try { d.querySelector("code").textContent = await (await fetch(d.dataset.src)).text(); }
  catch (err) { d.querySelector("code").textContent = "Couldn't load the file. Use the download link."; }
}, true);

/* ---------- click a drawing sheet to see it full size ---------- */
document.addEventListener("click", (e) => {
  const box = $("#lightbox");
  if (e.target.matches(".sheets img")) {
    box.querySelector("img").src = e.target.src;
    box.hidden = false;
  } else if (!box.hidden && box.contains(e.target)) {
    box.hidden = true;
  }
});
addEventListener("keydown", (e) => e.key === "Escape" && ($("#lightbox").hidden = true));

/* ---------- light / dark switch ---------- */
function syncThemeButton() {
  $("#theme-btn").textContent = document.documentElement.dataset.theme === "dark" ? "Light mode" : "Dark mode";
}
$("#theme-btn").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applySiteTheme(next);
  try { localStorage.setItem("theme", next); } catch (e) {}
  syncThemeButton();
});
syncThemeButton();

/* ---------- two meshing spur gears, drawn like a pencil sketch ---------- */
(function gears() {
  const c = $("#gears");
  const ctx = c.getContext("2d");
  const S = 360, dpr = devicePixelRatio || 1;
  c.width = S * dpr; c.height = S * dpr; ctx.scale(dpr, dpr);

  const mod = 7;
  const big = { z: 24, x: 150, y: 205 }, small = { z: 12 };
  big.r = (mod * big.z) / 2; small.r = (mod * small.z) / 2;
  const ang = -Math.PI / 4;
  small.x = big.x + (big.r + small.r) * Math.cos(ang);
  small.y = big.y + (big.r + small.r) * Math.sin(ang);

  function outline(z, r) {
    const ro = r + mod, rr = r - mod * 1.25, step = (Math.PI * 2) / z, p = new Path2D();
    for (let i = 0; i < z; i++) {
      const a = i * step;
      [[rr, -.5], [rr, -.27], [ro, -.12], [ro, .12], [rr, .27], [rr, .5]].forEach(([rad, f], k) => {
        const t = a + f * step, x = rad * Math.cos(t), y = rad * Math.sin(t);
        i === 0 && k === 0 ? p.moveTo(x, y) : p.lineTo(x, y);
      });
    }
    p.closePath();
    return p;
  }
  big.path = outline(big.z, big.r);
  small.path = outline(small.z, small.r);

  function draw(g, rot, colour) {
    ctx.save(); ctx.translate(g.x, g.y); ctx.rotate(rot);
    ctx.strokeStyle = colour; ctx.lineWidth = 1.4; ctx.stroke(g.path);
    ctx.beginPath(); ctx.arc(0, 0, g.r * 0.14, 0, 7); ctx.stroke();
    ctx.strokeRect(-2, -g.r * 0.14 - 3, 4, 4); // keyway
    ctx.restore();
    ctx.save(); ctx.setLineDash([9, 3, 2, 3]); ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--muted").trim(); ctx.globalAlpha = 0.5; ctx.lineWidth = 0.8;
    ctx.beginPath(); ctx.arc(g.x, g.y, g.r, 0, 7); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(g.x - g.r - 14, g.y); ctx.lineTo(g.x + g.r + 14, g.y);
    ctx.moveTo(g.x, g.y - g.r - 14); ctx.lineTo(g.x, g.y + g.r + 14); ctx.stroke();
    ctx.restore();
  }

  const phase = Math.PI + ang + Math.PI / small.z + ang * (big.z / small.z);
  let th = 0;
  (function frame() {
    th += 0.003;
    ctx.clearRect(0, 0, S, S);
    const css = getComputedStyle(document.documentElement);
    draw(big, th, css.getPropertyValue("--gear-big").trim());
    draw(small, -th * 2 + phase, css.getPropertyValue("--gear-small").trim());
    if (!reduceMotion) requestAnimationFrame(frame);
  })();
})();

renderText();
renderHome();
route();
