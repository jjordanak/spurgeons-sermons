/* Quotes page: topic filter, search, shuffle, quotation of the day, copy. */
(function () {
  "use strict";
  var grid = document.getElementById("qgrid");
  if (!grid) return;
  var cards = Array.prototype.slice.call(grid.querySelectorAll(".qcard"));
  var chips = Array.prototype.slice.call(document.querySelectorAll(".qchip"));
  var search = document.getElementById("qsearch"), count = document.getElementById("qcount");
  var topic = "";
  function norm(s) { return s.toLowerCase().replace(/[’‘]/g, "'").replace(/[“”]/g, '"'); }
  cards.forEach(function (c) { c._h = norm(c.textContent); });

  function apply() {
    var words = norm(search.value).split(/\s+/).filter(Boolean), n = 0;
    cards.forEach(function (c) {
      var ok = !topic || (topic === "__known" ? c.hasAttribute("data-known") : c.getAttribute("data-topic") === topic);
      for (var i = 0; ok && i < words.length; i++) if (c._h.indexOf(words[i]) < 0) ok = false;
      c.hidden = !ok;
      if (ok) n++;
    });
    count.textContent = n + (n === 1 ? " quotation" : " quotations");
  }
  chips.forEach(function (b) {
    b.addEventListener("click", function () {
      topic = b.getAttribute("data-t");
      chips.forEach(function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", String(x === b)); });
      apply();
    });
  });
  var t = null;
  search.addEventListener("input", function () { clearTimeout(t); t = setTimeout(apply, 120); });
  document.getElementById("qshuffle").addEventListener("click", function () {
    for (var i = cards.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var tmp = cards[i]; cards[i] = cards[j]; cards[j] = tmp; }
    cards.forEach(function (c) { grid.appendChild(c); });
  });

  // copy a quotation with its source
  grid.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest(".qcopy");
    if (!b) return;
    var card = b.closest(".qcard"), a = card.querySelector("figcaption a");
    var text = card.querySelector("blockquote").textContent + "\n— C. H. Spurgeon, " + a.textContent + " (" +
      card.querySelector("figcaption > span").textContent + ")\n" + new URL(a.getAttribute("href"), location.href).href;
    var done = function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1500); };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () {});
    else { var ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); done(); }
  });

  // quotation of the day (same for everyone on a given date)
  var day = document.getElementById("qday");
  if (day && cards.length) {
    var now = new Date(), d = Math.floor(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / 864e5);
    var c = cards[(d * 2654435761 % 4294967296) % cards.length];
    var a = c.querySelector("figcaption a");
    day.innerHTML = '<p class="kicker">Quotation of the day</p><blockquote>' + c.querySelector("blockquote").innerHTML + "</blockquote>" +
      '<p class="qsrc"><a href="' + a.getAttribute("href") + '">' + a.innerHTML + " →</a></p>";
  }
  // a link to one quotation flashes it
  if (/^#q\d+$/.test(location.hash)) {
    var el = document.getElementById(location.hash.slice(1));
    if (el) { el.classList.add("flash"); el.scrollIntoView({ block: "center" }); }
  }
})();
