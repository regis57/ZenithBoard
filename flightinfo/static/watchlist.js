// SPDX-License-Identifier: GPL-3.0-or-later
// The watch list's page (1.5.0, the owner, 29 December 2026: "un bilan des avions privés spéciaux ... que je peux
// ouvrir de la console, pas de diffusion", "reste cohérent dans la page de statistique"). /stats's own look and styles:
// the name in the wall's dots, the four boxes, then one row per listed aircraft heard in the thirty days kept, a dot
// for each day it was heard. Read from /console/api/watchlist, which needs the console's session: nothing here is
// public, nothing is posted. In the visitor's language, from the statistics' catalogue.
window.ZBI18N.start({ part: "stats" }, function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var I = window.ZBI18N, t = I.t, tn = I.tn;
  var GROUPS = ["private", "company", "bizjet", "state", "rescue", "remarkable"];
  var THEME_HEX = { amber: "#ffb000", green: "#39ff6a", red: "#ff3b30", white: "#e8e8e8", turquoise: "#00d6d7" };
  var NS = "http://www.w3.org/2000/svg";
  function el(name, attrs) { var n = document.createElementNS(NS, name); for (var k in attrs) n.setAttribute(k, attrs[k]); return n; }
  function node(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; }
  function dots(mount, text, pitch) {
    var F = window.Font5x7;
    if (!mount || !F) { if (mount) mount.textContent = text; return; }
    var cols = text.length * 6 + 1, rows = 9, r = pitch * 0.38;
    var s = el("svg", { viewBox: "0 0 " + cols * pitch + " " + rows * pitch, "aria-hidden": "true" });
    for (var i = 0; i < text.length; i++) {
      var g = F.GLYPHS[text[i]] || F.GLYPHS[" "] || [];
      for (var y = 0; y < 7; y++) for (var x = 0; x < 5; x++) {
        var lit = g[y] && g[y][x] === "#";
        s.appendChild(el("circle", { "class": lit ? "d-on" : "d-off", cx: (1 + i * 6 + x + 0.5) * pitch, cy: (1 + y + 0.5) * pitch, r: lit ? r : r * 0.7 }));
      }
    }
    mount.textContent = ""; mount.appendChild(s);
  }
  function theme(name) {
    var hex = THEME_HEX[name] || THEME_HEX.amber, n = parseInt(hex.slice(1), 16);
    var hot = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(function (v) { return ("0" + Math.round(v + (255 - v) * 0.4).toString(16)).slice(-2); });
    document.documentElement.style.setProperty("--on", hex);
    document.documentElement.style.setProperty("--on-hot", "#" + hot.join(""));
  }
  function flag(cc) {
    if (!/^[A-Z]{2}$/.test(cc || "")) return node("span", "noflag", "?");
    var img = node("img", "flag"); img.src = "/flags/" + cc + ".png"; img.alt = cc;
    img.onerror = function () { var n = node("span", "noflag", cc); if (img.parentNode) img.parentNode.replaceChild(n, img); };
    return img;
  }
  function day(d, opts) {            // "2026-12-28" -> "Mon 28 Dec" in the page's language
    var m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(d || "");
    if (!m) return d || "";
    try { return new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString(I.locale(), opts || { weekday: "short", day: "numeric", month: "short" }); } catch (e) { return d; }
  }
  function hhmm(v) { return /^\d{4}$/.test(v || "") ? v.slice(0, 2) + ":" + v.slice(2) : ""; }
  // the tip of /stats: above the finger or the pointer, kept inside the screen
  var tip = $("tip"), EDGE = 8;
  function showTip(e, text) {
    tip.textContent = text; tip.hidden = false;
    var vw = document.documentElement.clientWidth || window.innerWidth, vh = document.documentElement.clientHeight || window.innerHeight;
    var x = Math.max(EDGE, Math.min(e.clientX - tip.offsetWidth / 2, vw - tip.offsetWidth - EDGE)), y = e.clientY - tip.offsetHeight - 10;
    if (y < EDGE) y = Math.min(e.clientY + 18, vh - tip.offsetHeight - EDGE);
    tip.style.left = Math.round(x) + "px"; tip.style.top = Math.round(Math.max(EDGE, y)) + "px";
  }
  function hideTip() { tip.hidden = true; }
  window.addEventListener("scroll", hideTip, { passive: true });

  // 1.5.3 (the owner's recording, 29 December 2026): a row is one airframe, named by its registration, and that alone is
  // the link; its callsigns are listed apart, by day. The link is Planespotters' own page of the registration's photos (of
  // the address without one), there at once: 1.5.2 asked its service one aircraft every 2 s, minutes for a long group.
  function title(a) { return a.reg || a.hex.toUpperCase(); }
  function photos(a) {
    return "https://www.planespotters.net/" + (a.reg ? "photos/reg/" + encodeURIComponent(a.reg).replace(/%2B/g, "+") : "hex/" + encodeURIComponent(a.hex.toUpperCase()));
  }
  function label(a) {
    var n = node("a", "who", title(a));
    n.href = photos(a); n.target = "_blank"; n.rel = "noopener noreferrer";
    return n;
  }
  function plain(s) { return String(s || "").replace(/[^A-Z0-9]/gi, "").toUpperCase(); }
  function flights(a) {              // the callsigns: one alone is written out, several fold into a list by day
    var other = a.callsigns.filter(function (c) { return plain(c) !== plain(a.reg); });
    if (!other.length) return null;
    if (other.length === 1) return node("span", "calls", t("Callsign: {list}", { list: other[0] }));
    var d = node("details", "calls"), ul = node("ul");
    d.appendChild(node("summary", null, tn(other.length, "{n} callsign", "{n} callsigns")));
    Object.keys(a.seen).sort().reverse().forEach(function (x) {
      var s = a.seen[x], li = node("li");
      li.appendChild(node("span", null, day(x, { day: "numeric", month: "short" }))); li.appendChild(node("span", null, hhmm(s[0]) || "–")); li.appendChild(node("b", null, s[1] || "–"));
      ul.appendChild(li);
    });
    d.appendChild(ul);
    return d;
  }
  // 1.6.1: the period, in words; 7 and 30 days say how many are on the card
  function period(d) { return d.range === "24h" ? t("the last 24 hours") : tn((d.days || []).length, "the last {n} day", "the last {n} days"); }
  function render(d) {
    // 24 hours: the statistics keep each day's last contact only, so no strip and no days counted: the hour of that
    // contact, the latest first
    var hours = d.range === "24h";
    $("b-passes").hidden = hours; $("b-most").hidden = hours; $("wl-axis").hidden = hours;
    $("wl-title").textContent = hours ? t("Last heard") : t("Day by day");
    var list = $("wl"), axis = $("wl-axis"), days = d.days || [], n = days.length;
    var air = d.aircraft || [], passes = 0, last = null;
    air.forEach(function (a) { var k = Object.keys(a.seen); passes += k.length; k.forEach(function (x) { if (!last || x > last.d || (x === last.d && (a.seen[x][0] || "") > (last.t || ""))) last = { d: x, t: a.seen[x][0], a: a }; }); });
    $("t-aircraft").textContent = String(air.length);
    $("t-aircraft-d").textContent = period(d);
    $("t-passes").textContent = String(passes);
    $("t-passes-d").textContent = tn(n, "in {n} day", "in {n} days");
    $("t-most").textContent = air.length ? title(air[0]) : "–";
    $("t-most-d").textContent = air.length ? tn(Object.keys(air[0].seen).length, "{n} day", "{n} days") + (air[0].type ? " · " + air[0].type : "") : "\u00a0";
    $("t-last").textContent = last ? day(last.d, { day: "numeric", month: "short" }) : "–";
    $("t-last-d").textContent = last ? [hhmm(last.t), title(last.a), plain(last.a.seen[last.d][1]) !== plain(title(last.a)) ? last.a.seen[last.d][1] : ""].filter(Boolean).join(" · ") : "\u00a0";
    document.documentElement.style.setProperty("--wl-days", String(Math.max(1, n)));
    axis.textContent = "";
    if (n) {
      axis.appendChild(node("span", null, day(days[0], { day: "numeric", month: "short" })));
      axis.appendChild(node("span", null, n > 2 ? day(days[Math.floor((n - 1) / 2)], { day: "numeric", month: "short" }) : ""));
      axis.appendChild(node("span", null, day(days[n - 1], { day: "numeric", month: "short" })));
    }
    list.textContent = "";
    $("wl-empty").hidden = air.length > 0;
    // 1.6.0: thirty days of business jets are hundreds of rows: a hundred at a time
    var STEP = 100, shown = 0, btn = $("wl-more");
    function next() {
      air.slice(shown, shown + STEP).forEach(row);
      shown = Math.min(air.length, shown + STEP);
      btn.hidden = shown >= air.length;
      btn.textContent = t("Show more ({n})", { n: air.length - shown });
    }
    btn.onclick = next;
    function row(a) {
      var li = node("li", "wl-row"), k = Object.keys(a.seen).length;
      li.appendChild(node("span", "f")).appendChild(flag(a.cc));
      var who = node("span", "name"); who.appendChild(label(a));
      // 1.5.1: who flies it as the list gives it; for private owners, companies and remarkable aircraft, presumed
      var op = a.operator ? (a.presumed ? t("presumed: {who}", { who: a.operator }) : a.operator) : "";
      var more = [a.type, op, a.leaders ? t("may carry its leaders") : "", a.listed === false && d.group === "state" ? t("military, not on the list") : ""].filter(Boolean).join(" · ");
      if (more) who.appendChild(node("i", null, more));
      var calls = flights(a);
      if (calls) who.appendChild(calls);
      li.appendChild(who);
      if (hours) {
        var at = Object.keys(a.seen).sort().pop();
        li.appendChild(node("span", "n", hhmm(a.seen[at][0]) || "–"));
        list.appendChild(li);
        return;
      }
      li.appendChild(node("span", "n", tn(k, "{n} day", "{n} days")));
      var strip = node("span", "strip");
      strip.setAttribute("role", "img");
      strip.setAttribute("aria-label", t("Heard on {list}", { list: Object.keys(a.seen).sort().map(function (x) { return day(x); }).join(", ") }));
      days.forEach(function (x) {
        var s = a.seen[x], c = node("span", s ? "on" : "");
        if (s) {
          var words = [day(x), hhmm(s[0]), s[1]].filter(Boolean).join(" · ");
          c.addEventListener("pointerenter", function (e) { showTip(e, words); });
          c.addEventListener("pointerdown", function (e) { showTip(e, words); });
          c.addEventListener("pointerleave", hideTip);
        }
        strip.appendChild(c);
      });
      li.appendChild(strip);
      list.appendChild(li);
    }
    next();
  }
  var RANGES = ["24h", "7d", "30d"];
  function chosenRange() {             // #company/7d: the group, then the period
    var r = (location.hash || "").split("/")[1];
    if (RANGES.indexOf(r) >= 0) return r;
    try { r = localStorage.getItem("zb-watchlist-range"); } catch (e) { r = null; }
    return RANGES.indexOf(r) >= 0 ? r : "30d";
  }
  function chosen() {
    var g = (location.hash || "").slice(1).split("/")[0];
    if (GROUPS.indexOf(g) >= 0) return g;
    try { g = localStorage.getItem("zb-watchlist-group"); } catch (e) { g = null; }
    return GROUPS.indexOf(g) >= 0 ? g : "private";
  }
  function show(id) { ["out", "nolist", "nostats", "dash"].forEach(function (x) { $(x).hidden = x !== id; }); }
  var current = "", group = "", range = "";
  function load(g, r) {
    group = g; range = r;
    var asked = current = g + "/" + r;
    Array.prototype.forEach.call(document.querySelectorAll("#toggle button"), function (b) {
      var on = b.getAttribute("data-range") === r;
      b.classList.toggle("on", on); b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    Array.prototype.forEach.call(document.querySelectorAll("#groups button"), function (b) {
      var on = b.getAttribute("data-group") === g;
      b.classList.toggle("on", on); b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    fetch("/console/api/watchlist?group=" + encodeURIComponent(g) + "&range=" + r, { cache: "no-store", credentials: "same-origin" }).then(function (r) {
      if (r.status === 401 || r.status === 404) return { signedOut: true };
      return r.json();
    }).then(function (d) {
      if (current !== asked) return;       // another group or period was chosen meanwhile
      if (d.signedOut) { $("sub").textContent = t("Signed out."); $("groups").hidden = $("toggle").hidden = true; show("out"); return; }
      theme(d.theme);
      if (!d.file) { $("sub").textContent = t("No watch list yet."); show("nolist"); return; }
      if (!d.stats && !d.kept) { $("sub").textContent = t("Statistics are off."); show("nostats"); return; }
      $("groups").hidden = $("toggle").hidden = false;
      var b = document.querySelector('#groups button[data-group="' + d.group + '"]');
      $("sub").textContent = (b ? b.textContent : d.group) + " · " + period(d) +
        (d.on ? "" : " · " + t("the watch list is off for the posts"));
      show("dash"); render(d);
    }).catch(function (e) { $("sub").textContent = t("Could not read the watch list."); if (window.console) console.error(e); });
  }
  function choose(g, r) {
    try { localStorage.setItem("zb-watchlist-group", g); localStorage.setItem("zb-watchlist-range", r); } catch (e) { /* private mode: the address keeps them */ }
    var h = "#" + g + "/" + r;
    if (history.replaceState) history.replaceState(null, "", h); else location.hash = h;
    load(g, r);
  }
  Array.prototype.forEach.call(document.querySelectorAll("#groups button"), function (b) {
    b.addEventListener("click", function () { choose(b.getAttribute("data-group"), range); });
  });
  Array.prototype.forEach.call(document.querySelectorAll("#toggle button"), function (b) {
    b.addEventListener("click", function () { choose(group, b.getAttribute("data-range")); });
  });
  dots($("logo"), "ZENITHBOARD", 10);
  var w = t("WATCH LIST"), wd = w.normalize ? w.normalize("NFD").replace(/[\u0300-\u036f]/g, "") : w;
  wd = /^[A-Z0-9 ]+$/.test(wd) ? wd : "WATCH LIST";
  dots($("logo-sub"), wd, 5);
  // a longer word in the dots ("LISTE DE SURVEILLANCE") is drawn as wide as it needs, not squeezed into the width of
  // /stats's "STATISTICS"; set through the style object, which the page's policy allows
  var sv = $("logo-sub").querySelector("svg");
  if (sv && wd.length > 10) sv.style.width = "min(" + Math.round(17 * wd.length) + "px, 78vw)";
  var lp = $("lang"); if (lp) lp.appendChild(I.picker());
  load(chosen(), chosenRange());
});
