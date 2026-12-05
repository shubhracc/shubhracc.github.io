// Visitors tab: reads your GoatCounter stats straight from its API with a
// read-only key kept in this browser. Tracked links are also kept here.
{
const GC = "https://" + (typeof GOATCOUNTER_CODE !== "undefined" ? GOATCOUNTER_CODE : "shubhracc") + ".goatcounter.com/api/v0";
const SITE = "https://shubhracc.github.io/";
const $ = (s) => document.querySelector(s);
const esc = (s = "") => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = {
  get: (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
};
let key = store.get("gc_api_key", "");
let loadedOnce = false;

async function gc(path, params = {}) {
  const url = new URL(GC + path);
  for (const [k, v] of Object.entries(params)) url.searchParams.set(k, v);
  let res;
  try {
    res = await fetch(url, { headers: { Authorization: "Bearer " + key, "Content-Type": "application/json" } });
  } catch (e) {
    throw new Error("the browser couldn't reach goatcounter.com. An ad blocker or tracking protection (uBlock, Brave shields, Edge 'Strict', Firefox) is probably blocking it. Allow goatcounter.com on this page and try again");
  }
  if (res.status === 401) throw new Error("GoatCounter didn't accept that key");
  if (res.status === 403) throw new Error("that key needs the \"Read statistics\" permission");
  if (!res.ok) throw new Error("GoatCounter answered " + res.status);
  return res.json();
}
const pause = (ms) => new Promise((r) => setTimeout(r, ms));   // API allows 4 requests a second

/* ---------- connect ---------- */
function showDash(on) { $("#gc-setup").hidden = on; $("#gc-dash").hidden = !on; }
$("#gc-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  key = $("#gc-key").value.trim();
  $("#gc-msg").textContent = "Checking…";
  try {
    await gc("/stats/total");
    store.set("gc_api_key", key);
    $("#gc-msg").textContent = "";
    showDash(true); load();
  } catch (err) { $("#gc-msg").textContent = "Couldn't connect: " + err.message; key = ""; }
});
$("#gc-forget").addEventListener("click", () => { key = ""; try { localStorage.removeItem("gc_api_key"); } catch (e) {} showDash(false); });
$("#gc-refresh").addEventListener("click", () => load());
$("#gc-range").addEventListener("change", () => load());
document.addEventListener("admin-tab", (e) => {
  if (e.detail !== "stats") return;
  showDash(!!key);
  if (key && !loadedOnce) load();
});

/* ---------- tracked links ---------- */
const slugify = (s) => s.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40);
let links = store.get("gc_links", []);
let refCounts = {};
function drawLinks() {
  const body = $("#tl-table tbody");
  if (!links.length) { body.innerHTML = `<tr><td colspan="4" class="empty">No tracked links yet.</td></tr>`; return; }
  body.innerHTML = links.map((l, i) => {
    const url = SITE + "?ref=" + l.slug;
    const n = refCounts[l.slug] || 0;
    return `<tr><td>${esc(l.name)}</td><td><code>${esc(url)}</code></td><td class="n">${n}</td>
      <td class="n"><button data-copy="${esc(url)}">Copy</button> <button data-del="${i}" title="Remove from this list">✕</button></td></tr>`;
  }).join("");
}
$("#tl-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const name = $("#tl-name").value.trim(); const slug = slugify(name);
  if (!slug) return;
  if (!links.some((l) => l.slug === slug)) links.unshift({ name, slug, made: new Date().toISOString().slice(0, 10) });
  store.set("gc_links", links); $("#tl-name").value = ""; drawLinks();
});
$("#tl-table").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.copy) { navigator.clipboard.writeText(b.dataset.copy); b.textContent = "Copied"; setTimeout(() => (b.textContent = "Copy"), 1200); }
  if (b.dataset.del) { links.splice(+b.dataset.del, 1); store.set("gc_links", links); drawLinks(); }
});
drawLinks();

/* ---------- dashboard ---------- */
function pageName(path) {
  const h = (path.split("#")[1] || "/").replace(/^\/?/, "");
  if (!h) return "Home";
  if (h === "about") return "About";
  const all = [...(window.PROJECTS || []), ...(window.ADDED_PROJECTS || [])];
  const p = all.find((x) => x.id === h);
  return p ? p.title : "#/" + h;
}
function table(el, rows, label) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  $(el).innerHTML = `<thead><tr><th>${label}</th><th class="n">Views</th></tr></thead><tbody>` +
    (rows.length ? rows.map((r) => `<tr><td>${esc(r.name)}<div class="bar" style="width:${(100 * r.count / max).toFixed(1)}%"></div></td><td class="n">${r.count}</td></tr>`).join("")
      : `<tr><td colspan="2" class="empty">Nothing yet.</td></tr>`) + "</tbody>";
}
function chart(days) {
  const max = Math.max(1, ...days.map((d) => d.n));
  $("#gc-chart").innerHTML = days.map((d) => `<div style="height:${(100 * d.n / max).toFixed(1)}%" title="${d.day}: ${d.n} views"></div>`).join("");
  const axis = document.getElementById("gc-axis") || Object.assign(document.createElement("div"), { id: "gc-axis", className: "chart-axis" });
  axis.innerHTML = days.length ? `<span>${days[0].day}</span><span>${days[days.length - 1].day}</span>` : "";
  $("#gc-chart").after(axis);
}

async function load() {
  loadedOnce = true;
  const days = +$("#gc-range").value;
  const start = new Date(Date.now() - days * 864e5); start.setMinutes(0, 0, 0);
  const range = { start: start.toISOString().replace(/\.\d+Z$/, "Z") };
  $("#gc-status").textContent = "Loading…";
  try {
    const total = await gc("/stats/total", range); await pause(300);
    const hits = await gc("/stats/hits", { ...range, limit: 100 }); await pause(300);
    const refs = await gc("/stats/toprefs", { ...range, limit: 100 }); await pause(300);
    const loc = await gc("/stats/locations", { ...range, limit: 100 }); await pause(300);
    const sys = await gc("/stats/systems", { ...range, limit: 20 });

    // views per day
    const perDay = (total.stats || []).map((s) => ({ day: String(s.day).slice(0, 10), n: s.daily || 0 }));
    chart(perDay);

    // pages, merged by name (/#/ and / are both Home)
    const pages = {};
    for (const h of hits.hits || []) {
      const n = h.event ? (h.path === "resume-download" ? "Resume downloaded" : null) : pageName(h.path || "");
      if (n) pages[n] = (pages[n] || 0) + (h.count || 0);
    }
    table("#t-pages", Object.entries(pages).map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count), "Page");

    // sources
    const refRows = (refs.stats || []).map((r) => ({ name: r.name || "Direct / unknown", count: r.count || 0 }));
    table("#t-refs", refRows, "Source");
    refCounts = {};
    for (const r of refs.stats || []) refCounts[String(r.name || "").toLowerCase()] = (refCounts[String(r.name || "").toLowerCase()] || 0) + (r.count || 0);
    drawLinks();

    table("#t-loc", (loc.stats || []).map((r) => ({ name: r.name || "Unknown", count: r.count || 0 })), "Country");
    table("#t-sys", (sys.stats || []).map((r) => ({ name: r.name || "Unknown", count: r.count || 0 })), "System");

    $("#k-views").textContent = total.total ?? perDay.reduce((a, d) => a + d.n, 0);
    $("#k-tracked").textContent = links.reduce((a, l) => a + (refCounts[l.slug] || 0), 0);
    $("#k-linkedin").textContent = refRows.filter((r) => /linkedin|lnkd\.in/i.test(r.name)).reduce((a, r) => a + r.count, 0);
    $("#k-countries").textContent = (loc.stats || []).filter((r) => r.name).length;
    $("#gc-status").textContent = "Updated " + new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  } catch (err) {
    $("#gc-status").textContent = "Couldn't load stats: " + err.message;
  }
}
}
