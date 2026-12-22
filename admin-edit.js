// Edit tab (all site text, project text, captions, order) plus the shared
// "commit these files to GitHub" helper the New project tab also uses.
{
const $ = (s, el = document) => el.querySelector(s);
const esc = (s = "") => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const BRANCH = "main";
const gh = (...a) => window.adminGH(...a);
const fromB64 = (b) => decodeURIComponent(escape(atob(b.replace(/\n/g, ""))));
const paras = (t) => String(t || "").split(/\n\s*\n/).map((x) => x.trim()).filter(Boolean);
const joinParas = (a) => (Array.isArray(a) ? a : [a || ""]).join("\n\n");

/* ---------- read and write the data files ---------- */
function splitJs(text, name) {
  // the assignment at the start of a line, not the same words inside your text
  const at = [...text.matchAll(new RegExp(`^window\\.${name} =`, "gm"))].pop();
  if (!at) throw new Error(`window.${name} is missing`);
  const i = at.index;
  const body = text.slice(i + `window.${name} =`.length).trim().replace(/;\s*$/, "");
  return { head: text.slice(0, i), data: JSON.parse(body) };
}
const joinJs = (head, name, data) => `${head}window.${name} = ${JSON.stringify(data, null, 2)};\n`;

const repo = {
  async load() {
    const [p, c] = await Promise.all([gh(`/contents/projects.js?ref=${BRANCH}`), gh(`/contents/content.js?ref=${BRANCH}`)]);
    const P = splitJs(fromB64(p.content), "PROJECTS");
    const C = splitJs(fromB64(c.content), "SITE_TEXT");
    Object.assign(repo, { projects: P.data, projectsHead: P.head, projectsSha: p.sha, text: C.data, textHead: C.head, textSha: c.sha });
    document.dispatchEvent(new CustomEvent("repo-loaded"));
    return repo;
  },
  projectsFile() { return joinJs(repo.projectsHead, "PROJECTS", repo.projects); },
  textFile() { return joinJs(repo.textHead, "SITE_TEXT", repo.text); },
  /* One commit with several files. files: [{ path, text } | { path, file }]. Also bumps
     the ?v= on index.html/admin.html so browsers fetch the new versions. */
  async commit(files, message, { checkProjects = true } = {}) {
    if (checkProjects) {
      const now = await gh(`/contents/projects.js?ref=${BRANCH}`);
      if (now.sha !== repo.projectsSha) throw new Error("the projects changed on GitHub since this page loaded (an upload probably just finished). Reload the page and make your edit again");
    }
    const ref = await gh(`/git/ref/heads/${BRANCH}`);
    const head = await gh(`/git/commits/${ref.object.sha}`);
    const v = new Date().toISOString().replace(/\D/g, "").slice(0, 12);
    const bump = [];
    for (const path of ["index.html", "admin.html"]) {
      const f = await gh(`/contents/${path}?ref=${BRANCH}`);
      bump.push({ path, text: fromB64(f.content).replace(/\?v=\d+"/g, `?v=${v}"`) });
    }
    const tree = [];
    for (const f of [...files, ...bump]) {
      const blob = f.file
        ? await gh("/git/blobs", { method: "POST", body: JSON.stringify({ content: await window.adminFileB64(f.file), encoding: "base64" }) })
        : await gh("/git/blobs", { method: "POST", body: JSON.stringify({ content: f.text, encoding: "utf-8" }) });
      tree.push({ path: f.path, mode: "100644", type: "blob", sha: blob.sha });
    }
    const t = await gh("/git/trees", { method: "POST", body: JSON.stringify({ base_tree: head.tree.sha, tree }) });
    const c = await gh("/git/commits", { method: "POST", body: JSON.stringify({ message, tree: t.sha, parents: [ref.object.sha] }) });
    await gh(`/git/refs/heads/${BRANCH}`, { method: "PATCH", body: JSON.stringify({ sha: c.sha }) });
    return c.sha;
  },
};
window.adminRepo = repo;

const safeName = (n) => n.normalize("NFKD").replace(/[^\w.\-]+/g, "-").replace(/-+/g, "-").replace(/^-|-$/g, "");
const kindOf = (n) => {
  const e = n.split(".").pop().toLowerCase();
  if (["png", "jpg", "jpeg", "webp", "gif", "avif"].includes(e)) return "image";
  if (e === "pdf") return "pdf";
  if (["mp4", "webm", "mov"].includes(e)) return "video";
  if (["step", "stp"].includes(e)) return "step";
  if (["py", "fs", "js", "c", "cpp", "h", "ino", "m", "txt", "csv"].includes(e)) return "code";
  return "file";
};
// file types a browser runs as a page on this site
const isPage = (n) => /\.(x?html?|xht|shtml|svgz?|xml|xsl|xslt|mht|mhtml)$/i.test(n.trim());
window.adminFiles = { safeName, kindOf, isPage };

/* ---------- Edit tab ---------- */
const root = () => $("#edit-root");
let sel = 0;            // selected project index
let pending = [];       // new files to commit with the next save: { path, file }
let dirty = false;

const field = (label, key, val, { area = false, rows = 4, wide = true, ph = "" } = {}) =>
  `<label class="${wide ? "wide" : ""}">${esc(label)}${area
    ? `<textarea data-k="${key}" rows="${rows}" placeholder="${esc(ph)}">${esc(val)}</textarea>`
    : `<input data-k="${key}" value="${esc(val)}" placeholder="${esc(ph)}" />`}</label>`;

function renderSite() {
  const T = repo.text;
  $("#edit-site").innerHTML = `<div class="grid-form">
    ${field("Intro under your name (only the first paragraph shows)", "intro", joinParas(T.intro), { area: true })}
    ${field("Line under the buttons, about the robot picture", "heroCaption", T.heroCaption, { wide: false })}
    ${field("Projects heading", "projectsHeading", T.projectsHeading, { wide: false })}
    ${field("Heading over the plain list", "otherHeading", T.otherHeading, { wide: false })}
    ${field("About heading", "aboutTitle", T.aboutTitle, { wide: false })}
    ${field("About (blank line between paragraphs)", "about", joinParas(T.about), { area: true, rows: 5 })}
    ${field("Work heading", "workHeading", T.workHeading, { wide: false })}
    ${field("Tools heading", "toolsHeading", T.toolsHeading, { wide: false })}
    <div class="wide"><span class="sub">Work entries</span><div id="work-rows"></div>
      <button class="btn ghost small" type="button" id="work-add">+ Add entry</button></div>
    ${field("Tools (each sentence shows on its own line)", "tools", joinParas(T.tools), { area: true, rows: 3 })}
    ${field("Line above your email at the bottom", "contactLine", T.contactLine, { wide: false })}
    ${field("Email", "email", T.email, { wide: false })}
    ${field("LinkedIn link", "linkedin", T.linkedin, { wide: false })}
    <label>Resume PDF <span class="hint">${esc(T.resume || "none")}</span>
      <input type="file" id="resume-file" accept=".pdf" /></label>
    <p class="wide hint">Replacing the resume: take your phone number and address out of the PDF first, because the file is public.</p>
  </div>`;
  renderWork();
}
function renderWork() {
  $("#work-rows").innerHTML = (repo.text.work || []).map((w, i) => `
    <div class="work-row" data-i="${i}">
      <input data-w="when" value="${esc(w.when)}" placeholder="May – Sep 2026" />
      <input data-w="title" value="${esc(w.title)}" placeholder="Role, company." />
      <textarea data-w="text" rows="2" placeholder="What you did (optional)">${esc(w.text)}</textarea>
      <div class="row-btns"><button type="button" data-wmove="-1" title="Up">↑</button><button type="button" data-wmove="1" title="Down">↓</button><button type="button" data-wdel title="Remove">✕</button></div>
    </div>`).join("");
}

function projectOptions() {
  return repo.projects.map((p, i) => `<option value="${i}" ${i === sel ? "selected" : ""}>${esc(p.title || p.id)}${p.cover ? "" : " (list)"}</option>`).join("");
}
function renderProject() {
  const p = repo.projects[sel];
  if (!p) { $("#edit-project").innerHTML = "<p class='msg'>No projects.</p>"; return; }
  const media = (p.media || []).map((m, i) => {
    const src = m.src || (m.pages || [])[0] || "";
    return `<div class="media-row" data-i="${i}">
      <span class="kind">${esc(m.type)}</span>
      <span class="src" title="${esc(src)}">${esc(src.split("/").pop())}</span>
      <input data-m="caption" value="${esc(m.caption || "")}" placeholder="Caption" />
      ${m.type === "model" ? `<input data-m="orbit" class="orbit-in" value="${esc(m.orbit || "")}" placeholder="35deg 70deg auto" title="Starting view: around, up/down, distance" />` : ""}
      <div class="row-btns"><button type="button" data-mmove="-1" title="Up">↑</button><button type="button" data-mmove="1" title="Down">↓</button><button type="button" data-mdel title="Remove from page">✕</button></div>
    </div>`;
  }).join("") || `<p class="msg">Nothing on this project's page yet.</p>`;
  $("#edit-project").innerHTML = `
    <div class="row">
      <select id="proj-pick" style="max-width:420px;margin:0">${projectOptions()}</select>
      <button class="btn ghost small" type="button" data-pmove="-1">Move up</button>
      <button class="btn ghost small" type="button" data-pmove="1">Move down</button>
      <button class="btn ghost small" type="button" id="proj-del">Delete project</button>
    </div>
    <div class="grid-form" id="proj-fields">
      ${field("Title", "title", p.title, { wide: false })}
      ${field("Link name (#/...)", "id", p.id, { wide: false })}
      ${field("Where", "where", p.where, { wide: false })}
      ${field("When", "when", p.when, { wide: false })}
      <label>Section colour <span class="hint">the light-mode tint; dark mode is worked out from it</span>
        <span class="row" style="margin:6px 0 0"><input type="color" data-k="tint" value="${esc(p.tint || "#d9e2dc")}" style="width:64px;height:40px;padding:2px" />
        ${p.tint ? `<button class="btn ghost small" type="button" id="tint-clear">Use the default</button>` : `<span class="hint">default for now</span>`}</span></label>
      ${field("Tags (comma separated)", "tags", (p.tags || []).join(", "))}
      ${field("One-line summary (for the card)", "summary", p.summary, { area: true, rows: 2 })}
      ${field("Description (blank line between paragraphs)", "body", joinParas(p.body), { area: true, rows: 6 })}
      <label class="wide">Card picture <span class="hint">${esc(p.cover || "none, so it shows in the plain list")}</span>
        <span class="row" style="margin:6px 0 0"><input type="file" id="cover-file" accept="image/*" style="flex:1" />
        ${p.cover ? `<button class="btn ghost small" type="button" id="cover-clear">Remove picture</button>` : ""}</span></label>
    </div>
    <h2 style="margin-top:22px">On the project page</h2>
    <div id="media-rows">${media}</div>
    <p class="hint">To add files or a 3D model to this project, use the New project tab and pick it under "Add to".</p>`;
}

function render() {
  root().innerHTML = `
    <div class="row"><button class="btn" type="button" id="edit-save">Save all changes</button>
      <button class="btn ghost" type="button" id="edit-reload">Discard and reload</button>
      <span id="edit-status" class="msg"></span></div>
    <details open><summary>Home and About text</summary><div id="edit-site"></div></details>
    <details open><summary>Projects</summary><div id="edit-project"></div></details>`;
  renderSite(); renderProject();
}
const status = (t) => { const s = $("#edit-status"); if (s) s.textContent = t; };
const markDirty = () => { dirty = true; status("Unsaved changes"); };

/* ---------- edits ---------- */
document.addEventListener("input", (e) => {
  const el = e.target; if (!root() || !root().contains(el)) return;
  if (el.closest("#edit-site") && el.dataset.k) {
    const k = el.dataset.k;
    repo.text[k] = ["intro", "about", "tools"].includes(k) ? paras(el.value) : el.value;
  } else if (el.dataset.w) {
    repo.text.work[+el.closest(".work-row").dataset.i][el.dataset.w] = el.value;
  } else if (el.closest("#proj-fields") && el.dataset.k) {
    const p = repo.projects[sel], k = el.dataset.k;
    if (k === "tags") p.tags = el.value.split(",").map((t) => t.trim()).filter(Boolean);
    else if (k === "body") p.body = paras(el.value);
    else if (k === "id") p.id = el.value.toLowerCase().replace(/[^a-z0-9-]+/g, "-");
    else p[k] = el.value;
    if (k === "title") $("#proj-pick").options[sel].textContent = el.value;
  } else if (el.dataset.m) {
    const m = repo.projects[sel].media[+el.closest(".media-row").dataset.i];
    if (el.value) m[el.dataset.m] = el.value; else delete m[el.dataset.m];
  } else return;
  markDirty();
});
const move = (arr, i, d) => { const j = i + d; if (j < 0 || j >= arr.length) return false; [arr[i], arr[j]] = [arr[j], arr[i]]; return true; };
document.addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b || !root() || !root().contains(b)) return;
  const P = repo.projects;
  if (b.id === "work-add") { repo.text.work = [...(repo.text.work || []), { when: "", title: "", text: "" }]; renderWork(); }
  else if (b.dataset.wmove) { if (!move(repo.text.work, +b.closest(".work-row").dataset.i, +b.dataset.wmove)) return; renderWork(); }
  else if ("wdel" in b.dataset) { repo.text.work.splice(+b.closest(".work-row").dataset.i, 1); renderWork(); }
  else if (b.dataset.pmove) { if (!move(P, sel, +b.dataset.pmove)) return; sel += +b.dataset.pmove; renderProject(); }
  else if (b.id === "proj-del") {
    if (!confirmInline(b, "Click again to delete")) return;
    P.splice(sel, 1); sel = Math.max(0, sel - 1); renderProject();
  }
  else if (b.dataset.mmove) { if (!move(P[sel].media, +b.closest(".media-row").dataset.i, +b.dataset.mmove)) return; renderProject(); }
  else if ("mdel" in b.dataset) { P[sel].media.splice(+b.closest(".media-row").dataset.i, 1); renderProject(); }
  else if (b.id === "cover-clear") { delete P[sel].cover; delete P[sel].coverModel; renderProject(); }
  else if (b.id === "tint-clear") { delete P[sel].tint; renderProject(); }
  else if (b.id === "edit-reload") { pending = []; dirty = false; start(); return; }
  else if (b.id === "edit-save") { save(b); return; }
  else return;
  markDirty();
});
// once a section colour is picked, show the "Use the default" button
document.addEventListener("change", (e) => { if (e.target.matches && e.target.matches('#proj-fields input[data-k="tint"]')) renderProject(); });
// a second click confirms, so nothing is deleted by one slip
function confirmInline(b, text) {
  if (b.dataset.armed) return true;
  b.dataset.armed = "1"; const old = b.textContent; b.textContent = text;
  setTimeout(() => { delete b.dataset.armed; b.textContent = old; }, 3000);
  return false;
}
document.addEventListener("change", (e) => {
  const el = e.target; if (!root() || !root().contains(el)) return;
  if (el.id === "proj-pick") { sel = +el.value; renderProject(); return; }
  if (el.id === "cover-file" && el.files[0]) {
    const p = repo.projects[sel], f = el.files[0];
    if (isPage(f.name)) { status("Use a PNG, JPG or WebP picture."); el.value = ""; return; }
    const path = `assets/files/${p.id}/cover-${Date.now().toString(36)}-${safeName(f.name)}`;
    pending = pending.filter((x) => x.role !== "cover-" + sel);
    pending.push({ path, file: f, role: "cover-" + sel });
    p.cover = path; delete p.coverModel; markDirty();
  }
  if (el.id === "resume-file" && el.files[0]) {
    if (!/\.pdf$/i.test(el.files[0].name)) { status("The resume has to be a PDF."); el.value = ""; return; }
    const f = el.files[0], path = `assets/docs/${safeName(f.name)}`;
    pending = pending.filter((x) => x.role !== "resume");
    pending.push({ path, file: f, role: "resume" });
    repo.text.resume = path; markDirty();
  }
});

async function save(btn) {
  const ids = repo.projects.map((p) => p.id);
  const dup = ids.find((id, i) => !id || ids.indexOf(id) !== i);
  if (dup !== undefined) { status(dup ? `Two projects have the link name "${dup}". Make them different.` : "Every project needs a link name."); return; }
  btn.disabled = true; status("Saving…");
  try {
    await repo.commit([
      { path: "projects.js", text: repo.projectsFile() },
      { path: "content.js", text: repo.textFile() },
      ...pending,
    ], "Edit site text");
    pending = []; dirty = false;
    await repo.load(); render();
    status("Saved. The site updates in about a minute.");
  } catch (err) { status("Save failed: " + err.message); }
  finally { btn.disabled = false; }
}
addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

async function start() {
  if (!root()) return;
  root().innerHTML = "<p class='msg'>Loading the current text from GitHub…</p>";
  try { await repo.load(); sel = Math.min(sel, repo.projects.length - 1); render(); }
  catch (err) { root().innerHTML = `<p class="msg">Couldn't load: ${esc(err.message)}</p>`; }
}
document.addEventListener("admin-unlocked", start);
}
