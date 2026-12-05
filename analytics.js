/*
  VISITOR COUNTS (GoatCounter)
  ============================
  Free, cookie-free page counts. Stats are at https://<code>.goatcounter.com
  Change GOATCOUNTER_CODE to the code you signed up with. Set it to "" to
  turn counting off. The admin page doesn't load this file, so your own
  admin visits aren't counted.
*/
const GOATCOUNTER_CODE = "shubhracc";

(function () {
  if (!GOATCOUNTER_CODE) return;
  // Pages here are hash routes (#/about, #/hf-printhead), so count those
  // ourselves instead of letting the script count only "/".
  window.goatcounter = { no_onload: true };
  function count() {
    if (window.goatcounter && window.goatcounter.count) {
      window.goatcounter.count({ path: location.pathname + location.search + location.hash });
    }
  }
  const s = document.createElement("script");
  s.async = true;
  s.src = "https://gc.zgo.at/count.js";
  s.dataset.goatcounter = "https://" + GOATCOUNTER_CODE + ".goatcounter.com/count";
  s.onload = count;
  document.head.appendChild(s);
  window.addEventListener("hashchange", count);
})();
