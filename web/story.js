/* His Story: slideshow navigation, counters, snow. */
(function () {
  "use strict";
  var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
  if (!slides.length) return;
  var dots = Array.prototype.slice.call(document.querySelectorAll("#dots button"));
  var counter = document.getElementById("counter"), chapter = document.getElementById("chapter"), progress = document.getElementById("progress");
  var playBtn = document.getElementById("play"), fullBtn = document.getElementById("full");
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var cur = -1, timer = null, DWELL = 9000;

  function fmt(v, dec) { return Number(v).toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec }); }

  function runCounters(slide) {
    Array.prototype.forEach.call(slide.querySelectorAll(".countup"), function (el) {
      var to = parseFloat(el.getAttribute("data-to")), dec = parseInt(el.getAttribute("data-dec") || "0", 10);
      if (reduce) { el.textContent = fmt(to, dec); return; }
      var start = null, dur = 1700, delay = 450;
      el.textContent = fmt(0, dec);
      function step(ts) {
        if (start === null) start = ts + delay;
        var t = Math.max(0, Math.min(1, (ts - start) / dur));
        var e = 1 - Math.pow(1 - t, 3);
        el.textContent = fmt(dec ? (to * e).toFixed(dec) : Math.round(to * e), dec);
        if (t < 1 && slide.classList.contains("active")) requestAnimationFrame(step);
        else if (t >= 1) el.textContent = fmt(to, dec);
      }
      requestAnimationFrame(step);
    });
  }

  function snow(slide) {
    var box = slide.querySelector(".snow");
    if (!box || reduce || box.childElementCount) return;
    var html = [];
    for (var i = 0; i < 90; i++) {
      var size = (Math.random() * 3 + 1.5).toFixed(1);
      html.push('<span style="left:' + (Math.random() * 100).toFixed(2) + "%;width:" + size + "px;height:" + size + "px;opacity:" +
        (Math.random() * 0.5 + 0.25).toFixed(2) + ";animation-duration:" + (Math.random() * 9 + 8).toFixed(1) + "s;animation-delay:-" +
        (Math.random() * 15).toFixed(1) + "s;--x:" + (Math.random() * 80 - 40).toFixed(0) + 'px"></span>');
    }
    box.innerHTML = html.join("");
  }

  function go(i, fromUser) {
    i = Math.max(0, Math.min(slides.length - 1, i));
    if (i === cur) return;
    var back = i < cur;
    slides.forEach(function (s, k) {
      var on = k === i;
      s.classList.toggle("active", on);
      s.classList.toggle("back", !on && (back ? k > i : k < i));
      if (on) { s.removeAttribute("inert"); s.removeAttribute("aria-hidden"); } else { s.setAttribute("inert", ""); s.setAttribute("aria-hidden", "true"); }
    });
    cur = i;
    var s = slides[i];
    s.scrollTop = 0;
    counter.textContent = (i + 1) + " / " + slides.length;
    chapter.textContent = s.getAttribute("data-chapter") || "";
    progress.style.width = ((i + 1) / slides.length * 100) + "%";
    dots.forEach(function (d, k) { d.classList.toggle("on", k === i); d.setAttribute("aria-current", k === i ? "true" : "false"); });
    history.replaceState(null, "", "#" + (i + 1));
    runCounters(s);
    snow(s);
    if (fromUser) stop();
  }

  function next(fromUser) { if (cur < slides.length - 1) go(cur + 1, fromUser); else stop(); }
  function prev() { go(cur - 1, true); }

  function play() {
    if (timer) return;
    playBtn.textContent = "❚❚"; playBtn.setAttribute("aria-label", "Pause slideshow");
    if (cur === slides.length - 1) go(0);
    timer = setInterval(function () { next(false); }, DWELL);
  }
  function stop() {
    if (!timer) return;
    clearInterval(timer); timer = null;
    playBtn.textContent = "▶"; playBtn.setAttribute("aria-label", "Play slideshow");
  }

  document.getElementById("next").addEventListener("click", function () { next(true); });
  document.getElementById("prev").addEventListener("click", prev);
  dots.forEach(function (d) { d.addEventListener("click", function () { go(parseInt(d.getAttribute("data-go"), 10) - 1, true); }); });
  Array.prototype.forEach.call(document.querySelectorAll("[data-next]"), function (b) { b.addEventListener("click", function () { next(true); }); });
  playBtn.addEventListener("click", function () { if (timer) stop(); else play(); });
  fullBtn.addEventListener("click", function () {
    if (document.fullscreenElement) document.exitFullscreen();
    else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(function () {});
  });

  document.addEventListener("keydown", function (e) {
    var tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || e.altKey || e.ctrlKey || e.metaKey) return;
    var k = e.key;
    if (k === "ArrowRight" || k === "PageDown" || (k === " " && !e.shiftKey)) { e.preventDefault(); next(true); }
    else if (k === "ArrowLeft" || k === "PageUp" || (k === " " && e.shiftKey)) { e.preventDefault(); prev(); }
    else if (k === "Home") { e.preventDefault(); go(0, true); }
    else if (k === "End") { e.preventDefault(); go(slides.length - 1, true); }
    else if (k === "p" || k === "P") { if (timer) stop(); else play(); }
    else if (k === "f" || k === "F") fullBtn.click();
  });

  // swipe
  var sx = null, sy = null;
  document.addEventListener("touchstart", function (e) { if (e.touches.length === 1) { sx = e.touches[0].clientX; sy = e.touches[0].clientY; } }, { passive: true });
  document.addEventListener("touchend", function (e) {
    if (sx === null) return;
    var dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
    if (Math.abs(dx) > 55 && Math.abs(dx) > Math.abs(dy) * 1.4) { if (dx < 0) next(true); else prev(); }
    sx = sy = null;
  }, { passive: true });

  window.addEventListener("hashchange", function () {
    var n = parseInt(location.hash.slice(1), 10);
    if (n) go(n - 1, true);
  });

  var start = parseInt(location.hash.replace(/^#s?/, ""), 10);
  go(start ? start - 1 : 0);
})();
