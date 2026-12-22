// Admin page: upload CAD and change colours. Everything goes through the GitHub
// API with your own key, so only the repo owner can change anything.
{
// Never run inside another site's frame.
if (window.top !== window.self) { document.documentElement.textContent = ""; throw new Error("admin page can't be framed"); }
const OWNER = "shubhracc";
const REPO = "shubhracc.github.io";
const BRANCH = "main";
const API = `https://api.github.com/repos/${OWNER}/${REPO}`;

const $ = (s) => document.querySelector(s);
const esc = (s = "") => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let token = "";
// The key lives in this tab only (sessionStorage), so other pages and tabs on the site can't read it.
try { localStorage.removeItem("gh_admin_token"); token = sessionStorage.getItem("gh_admin_token") || ""; } catch (e) {}

async function gh(path, opts = {}) {
  const res = await fetch(path.startsWith("http") ? path : API + path, {
    ...opts,
    headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "Content-Type": "application/json", ...(opts.headers || {}) },
  });
  if (!res.ok) throw new Error(`${res.status} ${(await res.json().catch(() => ({}))).message || res.statusText}`);
  return res.status === 204 ? null : res.json();
}
const b64utf8 = (s) => btoa(unescape(encodeURIComponent(s)));
const fileB64 = (file) => new Promise((ok, bad) => {
  const r = new FileReader();
  r.onload = () => ok(String(r.result).split(",")[1]);
  r.onerror = bad;
  r.readAsDataURL(file);
});

/* ---------- theme button (same as the site) ---------- */
function syncThemeButton() { $("#theme-btn").textContent = document.documentElement.dataset.theme === "dark" ? "Light mode" : "Dark mode"; }
$("#theme-btn").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applySiteTheme(next); try { localStorage.setItem("theme", next); } catch (e) {}
  syncThemeButton();
});
syncThemeButton();

/* ---------- unlock ---------- */
async function unlock() {
  $("#unlock-msg").textContent = "Checking…";
  try {
    const me = await gh("https://api.github.com/user");
    if (me.login.toLowerCase() !== OWNER.toLowerCase()) throw new Error(`this key belongs to ${me.login}, not ${OWNER}`);
    const repo = await gh("");
    if (!repo.permissions || !repo.permissions.push) throw new Error("this key can't write to the repo");
    try { sessionStorage.setItem("gh_admin_token", token); localStorage.setItem("skipgc", "t"); } catch (e) {}
    $("#locked").hidden = true; $("#unlocked").hidden = false; $("#lock-btn").hidden = false;
    loadColours();
    document.dispatchEvent(new CustomEvent("admin-unlocked"));
  } catch (e) {
    $("#unlock-msg").textContent = "Couldn't unlock: " + e.message;
    token = ""; try { sessionStorage.removeItem("gh_admin_token"); } catch (e2) {}
  }
}
$("#unlock-form").addEventListener("submit", (e) => { e.preventDefault(); token = $("#token").value.trim(); unlock(); });
$("#lock-btn").addEventListener("click", () => { try { sessionStorage.removeItem("gh_admin_token"); localStorage.removeItem("gc_api_key"); } catch (e) {} location.reload(); });
if (token) unlock();

/* ---------- tabs ---------- */
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  document.querySelectorAll("[id^=tab-]").forEach((p) => { p.hidden = p.id !== "tab-" + t.dataset.tab; });
  document.dispatchEvent(new CustomEvent("admin-tab", { detail: t.dataset.tab }));
}));

/* ---------- progress of the GitHub Action ---------- */
async function watchRun(sha, box, doneText) {
  const steps = (state) => `<ol>
    <li class="done">Sent to GitHub</li>
    <li class="${state >= 1 ? "done" : ""}">Converting and ray-tracing${state === 1 ? "…" : ""}</li>
    <li class="${state >= 2 ? "done" : ""}">Publishing the site${state === 2 ? "…" : ""}</li></ol>`;
  box.hidden = false; box.innerHTML = "Waiting for GitHub to start…" + steps(0);
  for (let i = 0; i < 240; i++) {
    await new Promise((r) => setTimeout(r, 5000));
    let runs;
    try { runs = (await gh(`/actions/runs?head_sha=${sha}&per_page=10`)).workflow_runs; } catch (e) { continue; }
    const run = runs.find((r) => r.name === "CAD pipeline");
    if (!run) continue;
    const link = `<a href="${esc(run.html_url)}" target="_blank" rel="noopener">details</a>`;
    if (run.status !== "completed") { box.innerHTML = `Working (usually 3–6 minutes) · ${link}` + steps(1); continue; }
    if (run.conclusion !== "success") { box.innerHTML = `Something went wrong (${esc(run.conclusion)}). Open the ${link} to see why.`; return; }
    box.innerHTML = `${doneText} The site updates about a minute after this. · ${link}` + steps(2);
    return;
  }
  box.innerHTML += "<p>Still running. Check the Actions tab on GitHub.</p>";
}

/* ---------- new project / add files ---------- */
// The project list comes from GitHub (admin-edit.js loads it), not the cached page.
function fillProjects() {
  const keep = $("#f-addto").value;
  const all = (window.adminRepo && window.adminRepo.projects) || [];
  $("#f-addto").innerHTML = `<option value="">A new project</option>` +
    all.map((p) => `<option value="${esc(p.id)}">Add to: ${esc(p.title)}</option>`).join("");
  $("#f-addto").value = keep;
}
document.addEventListener("repo-loaded", fillProjects);
function syncAddTo() { document.querySelectorAll(".new-only").forEach((el) => (el.hidden = !!$("#f-addto").value)); }
$("#f-addto").addEventListener("change", syncAddTo);
for (const k of ["theta", "phi"]) $(`#f-${k}`).addEventListener("input", (e) => ($(`#o-${k}`).textContent = e.target.value + "°"));
$("#f-file").addEventListener("change", () => { document.querySelector(".step-only").hidden = !$("#f-file").files.length; });

// a caption box for every extra file
$("#f-extra").addEventListener("change", () => {
  const { kindOf } = window.adminFiles;
  $("#f-extra-list").innerHTML = [...$("#f-extra").files].map((f, i) => `
    <div class="extra-row"><span class="kind">${esc(kindOf(f.name))}</span>
      <span class="hint">${esc(f.name)} · ${(f.size / 1048576).toFixed(1)} MB</span>
      <input data-cap="${i}" placeholder="Caption (optional)" value="${esc(f.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " "))}" /></div>`).join("");
});

$("#upload-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const repo = window.adminRepo, { safeName, kindOf } = window.adminFiles;
  const step = $("#f-file").files[0];
  const extras = [...$("#f-extra").files];
  const addTo = $("#f-addto").value;
  const title = $("#f-title").value.trim();
  if (!addTo && !title) { alertBox("Give the new project a title."); return; }
  if (addTo && !step && !extras.length) { alertBox("Pick at least one file to add."); return; }
  const big = [...extras, step].filter(Boolean).find((f) => f.size > 90 * 1048576);
  if (big) { alertBox(`${big.name} is over 90 MB, which GitHub won't take. Make it smaller first.`); return; }
  const page = extras.find((f) => window.adminFiles.isPage(f.name));
  if (page) { alertBox(`${page.name} is a web page type that can run code on your site. Zip it, or save it as a PDF or PNG, and upload that.`); return; }
  const btn = $("#upload-btn"); btn.disabled = true;
  const box = $("#upload-status"); box.hidden = false; box.textContent = "Uploading…";
  const caps = [...document.querySelectorAll("#f-extra-list [data-cap]")].map((i) => i.value.trim());
  const files = extras.map((f, i) => ({ f, name: safeName(f.name) || `file-${i}`, caption: caps[i] || "" }));
  const slug = (title || addTo).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 48) || "project";
  try {
    if (step) {
      // a 3D model goes through the GitHub Action (convert + ray-trace); extra files ride along
      const folder = `uploads/${slug}-${Date.now().toString(36)}`;
      const meta = {
        id: slug, addTo, title, where: $("#f-where").value.trim(), when: $("#f-when").value.trim(),
        tags: $("#f-tags").value, summary: $("#f-summary").value.trim(), body: $("#f-body").value,
        caption: $("#f-caption").value.trim() || title, keepColours: $("#f-keep").checked,
        orbit: `${$("#f-theta").value}deg ${$("#f-phi").value}deg auto`,
        files: files.map(({ name, caption }) => ({ name, caption })),
      };
      box.textContent = "Uploading the files to GitHub…";
      const sha = await repo.commit([
        { path: `${folder}/model.step`, file: step },
        { path: `${folder}/meta.json`, text: JSON.stringify(meta, null, 2) },
        ...files.map(({ f, name }) => ({ path: `${folder}/files/${name}`, file: f })),
      ], `Upload: ${title || addTo}`, { checkProjects: false });
      resetUpload();
      await watchRun(sha, box, addTo ? "Added." : `"${esc(title)}" is ready.`);
    } else {
      // no 3D model: commit the files and the project text straight away
      await repo.load();
      let p = repo.projects.find((x) => x.id === addTo);
      if (!p) {
        let id = slug, n = 2; while (repo.projects.some((x) => x.id === id)) id = `${slug}-${n++}`;
        p = { id, title, when: $("#f-when").value.trim(), where: $("#f-where").value.trim(),
          tags: $("#f-tags").value.split(",").map((t) => t.trim()).filter(Boolean), summary: $("#f-summary").value.trim(),
          body: $("#f-body").value.split(/\n\s*\n/).map((t) => t.trim()).filter(Boolean), media: [] };
        repo.projects.unshift(p);
      }
      p.media = p.media || [];
      const commitFiles = files.map(({ f, name, caption }) => {
        const path = `assets/files/${p.id}/${name}`;
        const type = kindOf(name) === "step" ? "file" : kindOf(name);
        p.media.push({ type, src: path, caption });
        if (!p.cover && type === "image") p.cover = path;
        return { path, file: f };
      });
      box.textContent = "Uploading…";
      await repo.commit([{ path: "projects.js", text: repo.projectsFile() }, ...commitFiles], `Add ${addTo ? "files to" : "project"}: ${p.title}`);
      await repo.load();
      resetUpload();
      box.innerHTML = `Done. ${addTo ? "The files are on" : `"${esc(p.title)}" is on`} the site in about a minute. You can change the text and order in the Edit text tab.`;
    }
  } catch (err) {
    box.textContent = "Upload failed: " + err.message;
  } finally { btn.disabled = false; }
});
function resetUpload() { $("#upload-form").reset(); $("#f-extra-list").innerHTML = ""; document.querySelector(".step-only").hidden = true; syncAddTo(); }
function alertBox(t) { const b = $("#upload-status"); b.hidden = false; b.textContent = t; }

// shared with admin-edit.js
window.adminGH = gh; window.adminFileB64 = fileB64;

/* ---------- colours ---------- */
let coloursText = "", coloursSha = "", work = null, original = null;
const BLOCKS = {
  light: (t) => [t.indexOf("light: {"), t.indexOf("}", t.indexOf("light: {"))],
  dark: (t) => [t.indexOf("dark: {"), t.indexOf("}", t.indexOf("dark: {"))],
  cad: (t) => [t.indexOf("const CAD_COLORS"), t.indexOf("};", t.indexOf("const CAD_COLORS"))],
};
function readBlock(t, name) {
  const [a, b] = BLOCKS[name](t);
  return Object.fromEntries([...t.slice(a, b).matchAll(/(\w+):\s*"(#[0-9a-fA-F]{6})"/g)].map((m) => [m[1], m[2].toLowerCase()]));
}
function writeBlock(t, name, values) {
  const [a, b] = BLOCKS[name](t);
  let part = t.slice(a, b);
  for (const [k, v] of Object.entries(values)) part = part.replace(new RegExp(`(\\b${k}:\\s*")#[0-9a-fA-F]{6}(")`), `$1${v}$2`);
  return t.slice(0, a) + part + t.slice(b);
}
async function loadColours() {
  try {
    const f = await gh(`/contents/colors.js?ref=${BRANCH}`);
    coloursText = decodeURIComponent(escape(atob(f.content.replace(/\n/g, ""))));
    coloursSha = f.sha;
  } catch (e) { $("#colour-status").hidden = false; $("#colour-status").textContent = "Couldn't read colors.js: " + e.message; return; }
  original = { light: readBlock(coloursText, "light"), dark: readBlock(coloursText, "dark"), cad: readBlock(coloursText, "cad") };
  work = JSON.parse(JSON.stringify(original));
  renderSwatches(); applyPreview();
}
const pretty = (k) => k.replace(/([A-Z0-9])/g, " $1").replace(/^./, (c) => c.toUpperCase());
function renderSwatches() {
  for (const name of ["light", "dark", "cad"]) {
    $(`#c-${name}`).innerHTML = Object.entries(work[name]).map(([k, v]) => `
      <label class="swatch"><input type="color" value="${esc(v)}" data-b="${name}" data-k="${esc(k)}" />
        <span>${esc(pretty(k))}</span><input type="text" value="${esc(v)}" data-b="${name}" data-k="${esc(k)}" maxlength="7" /></label>`).join("");
  }
}
document.addEventListener("input", (e) => {
  const el = e.target; if (!el.dataset || !el.dataset.b) return;
  const v = el.value.trim().toLowerCase();
  if (!/^#[0-9a-f]{6}$/.test(v)) return;
  work[el.dataset.b][el.dataset.k] = v;
  el.closest(".swatch").querySelectorAll("input").forEach((i) => { if (i !== el) i.value = v; });
  applyPreview();
});
function applyPreview() {
  if (!work) return;
  Object.assign(SITE_COLORS.light, work.light); Object.assign(SITE_COLORS.dark, work.dark);
  Object.assign(CAD_COLORS, work.cad);
  applySiteTheme(document.documentElement.dataset.theme || "light");
  const mv = $("#cad-preview"); if (mv.model) recolourModel(mv);
}
$("#reset-colours").addEventListener("click", () => { work = JSON.parse(JSON.stringify(original)); renderSwatches(); applyPreview(); });
$("#save-colours").addEventListener("click", async (e) => {
  const btn = e.target; btn.disabled = true;
  const box = $("#colour-status"); box.hidden = false; box.textContent = "Saving…";
  try {
    let t = coloursText;
    for (const name of ["light", "dark", "cad"]) t = writeBlock(t, name, work[name]);
    if (t === coloursText) { box.textContent = "Nothing changed."; return; }
    const cadChanged = JSON.stringify(work.cad) !== JSON.stringify(original.cad);
    const res = await gh("/contents/colors.js", { method: "PUT", body: JSON.stringify({ message: "Change colours", content: b64utf8(t), sha: coloursSha, branch: BRANCH }) });
    coloursText = t; coloursSha = res.content.sha; original = JSON.parse(JSON.stringify(work));
    if (cadChanged) await watchRun(res.commit.sha, box, "Colours saved and card pictures re-rendered.");
    else box.textContent = "Saved. The site updates in about a minute.";
  } catch (err) {
    box.textContent = "Save failed: " + err.message;
  } finally { btn.disabled = false; }
});
}
