/* HealthTrack AI — Landing page scroll-reveal, metric counters, and pipeline stepper */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    // 1. Scroll-reveal via IntersectionObserver
    var reveals = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window && reveals.length > 0) {
      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12 }
      );
      reveals.forEach(function (el) {
        observer.observe(el);
      });
    } else {
      reveals.forEach(function (el) {
        el.classList.add("is-visible");
      });
    }

    // 2. Animated metric count-up
    var counters = document.querySelectorAll("[data-count-to]");
    if ("IntersectionObserver" in window && counters.length > 0) {
      var countObs = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (!entry.isIntersecting) return;
            var el = entry.target;
            var target = parseFloat(el.getAttribute("data-count-to") || "0");
            var suffix = el.getAttribute("data-suffix") || "";
            var decimals = parseInt(el.getAttribute("data-decimals") || "1", 10);
            var duration = 900;
            var start = performance.now();

            function tick(now) {
              var progress = Math.min((now - start) / duration, 1);
              var eased = 1 - Math.pow(1 - progress, 3);
              var current = target * eased;
              el.textContent = current.toFixed(decimals) + suffix;
              if (progress < 1) {
                requestAnimationFrame(tick);
              } else {
                el.textContent = target.toFixed(decimals) + suffix;
              }
            }
            requestAnimationFrame(tick);
            countObs.unobserve(el);
          });
        },
        { threshold: 0.25 }
      );
      counters.forEach(function (c) {
        countObs.observe(c);
      });
    }

    // 3. Interactive Architecture Pipeline Stepper
    var tabs = document.querySelectorAll(".pipeline-tab");
    var panels = document.querySelectorAll(".pipeline-panel-item");
    if (tabs.length > 0 && panels.length > 0) {
      tabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
          var targetId = tab.getAttribute("data-step");
          tabs.forEach(function (t) {
            var active = t === tab;
            t.classList.toggle("is-active", active);
            t.setAttribute("aria-selected", active ? "true" : "false");
          });
          panels.forEach(function (p) {
            p.hidden = p.id !== targetId;
          });
        });
      });
    }
  });
})();
