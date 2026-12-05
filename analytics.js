/*
  VISITOR COUNTS (GoatCounter)
  ============================
  Free, cookie-free page counts. Stats are at https://<code>.goatcounter.com
  Change GOATCOUNTER_CODE to the code you signed up with. Set it to "" to
  turn counting off.

  Your own visits aren't counted: any browser where you've unlocked
  admin.html (or that has GoatCounter's own "skipgc" flag) is skipped.
*/
const GOATCOUNTER_CODE = "shubhracc";

(function () {
  if (!GOATCOUNTER_CODE) return;
  try {
    if (localStorage.getItem("gh_admin_token") || localStorage.getItem("skipgc") === "t") return;
  } catch (e) {}
  // Pages here are hash routes (#/about, #/hf-printhead), so count those
  // ourselves instead of letting the script count only "/".
  window.goatcounter = { no_onload: true };
  function count() {
    if (window.goatcounter && window.goatcounter.count) {
      // ?ref=... stays out of the page name; GoatCounter reads it as the source.
      window.goatcounter.count({ path: location.pathname + location.hash });
    }
  }
  const s = document.createElement("script");
  s.async = true;
  s.src = "https://gc.zgo.at/count.js";
  s.dataset.goatcounter = "https://" + GOATCOUNTER_CODE + ".goatcounter.com/count";
  s.onload = count;
  document.head.appendChild(s);
  window.addEventListener("hashchange", count);
  // resume downloads show up in GoatCounter as the event "resume-download"
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest('a[href$=".pdf"]');
    if (a && window.goatcounter && window.goatcounter.count) {
      window.goatcounter.count({ path: /resume/i.test(a.getAttribute("href")) ? "resume-download" : "pdf: " + a.getAttribute("href"), event: true });
    }
  });
})();
