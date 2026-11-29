/* Full-text search over every sermon, using the Pagefind index in ../pagefind/. */
(function () {
  "use strict";
  var ROOT = document.documentElement.getAttribute("data-root") || "";
  var $ = function (s) { return document.querySelector(s); };
  var input = $("#q"), list = $("#results"), status = $("#status"), more = $("#more");
  var selects = { Series: $("#f-series"), Volume: $("#f-volume"), Year: $("#f-year"), Book: $("#f-book"), Occasion: $("#f-occasion") };
  var sortSel = $("#f-sort");
  var pagefind = null, current = null, shown = 0, token = 0;
  var PAGE = 12;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  function fillFilters(filters) {
    Object.keys(selects).forEach(function (key) {
      var sel = selects[key];
      if (!sel || !filters[key]) return;
      var keep = sel.value;
      var vals = Object.keys(filters[key]);
      vals.sort(function (a, b) {
        var na = parseInt(a.replace(/^\D+/, ""), 10), nb = parseInt(b.replace(/^\D+/, ""), 10);
        if (key === "Book") return (window.BOOK_ORDER[a] || 0) - (window.BOOK_ORDER[b] || 0);
        if (!isNaN(na) && !isNaN(nb) && na !== nb) return na - nb;
        return a < b ? -1 : 1;
      });
      sel.innerHTML = '<option value="">' + sel.getAttribute("data-all") + "</option>" + vals.map(function (v) {
        return '<option value="' + esc(v) + '">' + esc(v) + " (" + filters[key][v].toLocaleString() + ")</option>";
      }).join("");
      sel.value = keep;
    });
  }

  function currentFilters() {
    var f = {};
    Object.keys(selects).forEach(function (k) { if (selects[k] && selects[k].value) f[k] = selects[k].value; });
    return f;
  }

  function syncUrl() {
    var p = new URLSearchParams();
    if (input.value.trim()) p.set("q", input.value.trim());
    Object.keys(selects).forEach(function (k) { if (selects[k] && selects[k].value) p.set(k.toLowerCase(), selects[k].value); });
    if (sortSel.value) p.set("sort", sortSel.value);
    history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p : ""));
  }

  function run() {
    var q = input.value.trim();
    syncUrl();
    var my = ++token;
    if (!q && !Object.keys(currentFilters()).length) {
      list.innerHTML = ""; more.hidden = true;
      status.innerHTML = 'Type a word or phrase. Put a phrase in quotes to find those exact words, for example <a href="?q=%22all+of+grace%22">"all of grace"</a>.';
      return;
    }
    status.textContent = "Searching…";
    var opts = { filters: currentFilters() };
    if (sortSel.value === "date") opts.sort = { date: "asc" };
    if (sortSel.value === "number") opts.sort = { number: "asc" };
    pagefind.search(q || null, opts).then(function (res) {
      if (my !== token) return;
      current = res; shown = 0; list.innerHTML = "";
      var n = res.results.length;
      status.textContent = n ? n.toLocaleString() + (n === 1 ? " sermon" : " sermons") + (q ? " match" + (n === 1 ? "es" : "") : "") : "No sermons match. Try fewer or different words.";
      if (res.filters) fillFilters(res.totalFilters || res.filters);
      showMore();
    });
  }

  function showMore() {
    var res = current, my = token;
    var batch = res.results.slice(shown, shown + PAGE);
    shown += batch.length;
    more.hidden = shown >= res.results.length;
    Promise.all(batch.map(function (r) { return r.data(); })).then(function (items) {
      if (my !== token) return;
      var q = input.value.trim();
      list.insertAdjacentHTML("beforeend", items.map(function (d) {
        var url = d.url + (q ? "?highlight=" + encodeURIComponent(q.replace(/"/g, "")) : "");
        var m = d.meta || {};
        var subs = (d.sub_results || []).filter(function (s) { return s.url !== d.url && /#p\d+$/.test(s.url); }).slice(0, 3);
        return "<li><a class=\"t\" href=\"" + esc(url) + "\">" + esc(m.title) + "</a>" +
          '<div class="m">' + [m.label, m.ref, m.when].filter(Boolean).map(esc).join(" · ") + "</div>" +
          (q ? '<p class="ex">' + d.excerpt + "</p>" : "") +
          (subs.length ? '<ul class="subs">' + subs.map(function (s) {
            return '<li><a href="' + esc(s.url.replace("#", (q ? "?highlight=" + encodeURIComponent(q.replace(/"/g, "")) : "") + "#")) + '">' + esc(s.title) + "</a>: " + s.excerpt + "</li>";
          }).join("") + "</ul>" : "") + "</li>";
      }).join(""));
    });
  }

  import(ROOT + "pagefind/pagefind.js").then(function (pf) {
    pagefind = pf;
    return pagefind.options({ excerptLength: 34 });
  }).then(function () {
    var p = new URLSearchParams(location.search);
    input.value = p.get("q") || "";
    sortSel.value = p.get("sort") || "";
    return pagefind.filters().then(function (filters) {
      fillFilters(filters);
      Object.keys(selects).forEach(function (k) { var v = p.get(k.toLowerCase()); if (v && selects[k]) selects[k].value = v; });
      run();
    });
  }).catch(function (e) {
    status.textContent = "The search index could not be loaded (" + e.message + ").";
  });

  var t = null;
  input.addEventListener("input", function () { clearTimeout(t); t = setTimeout(run, 250); });
  $("#search-form").addEventListener("submit", function (e) { e.preventDefault(); clearTimeout(t); run(); });
  Object.keys(selects).forEach(function (k) { if (selects[k]) selects[k].addEventListener("change", run); });
  sortSel.addEventListener("change", run);
  more.addEventListener("click", showMore);
})();
