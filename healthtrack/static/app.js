/* HealthTrack AI — Interactive SVG Architecture, Hero Presets, & Checker UX */
(function () {
  "use strict";

  var HERO_PRESETS = {
    allergies: {
      chips: ["Congestion", "Itchy eyes", "Sneezing"],
      bars: [
        ["1. Seasonal allergies", 99.4],
        ["2. Common cold", 0.3],
        ["3. Influenza-like illness", 0.1]
      ]
    },
    migraine: {
      chips: ["Headache", "Light sensitivity", "Sound sensitivity"],
      bars: [
        ["1. Migraine", 95.8],
        ["2. Tension-type headache", 3.4],
        ["3. Gastroenteritis", 0.4]
      ]
    },
    flu: {
      chips: ["Fever", "Body aches", "Cough"],
      bars: [
        ["1. Influenza-like illness", 96.2],
        ["2. Common cold", 2.9],
        ["3. Gastroenteritis", 0.5]
      ]
    }
  };

  var ARCH_NODES = {
    profiles: {
      title: "data/profiles.json — Single Source of Truth",
      badge: "Offline Config",
      desc: "Defines 6 fictional conditions, 19 sorted canonical symptom IDs, 5 explicit aliases, seed=42, and noise_prob=0.15."
    },
    generate: {
      title: "scripts/generate.py — Grouped Dataset & Bayes Posterior",
      badge: "720 Cases · 0 Leakage",
      desc: "Generates 720 deterministic cases (426 unique sets) split via 5-fold StratifiedGroupKFold (432 train / 144 val / 144 test) and exposes true_posterior()."
    },
    train: {
      title: "scripts/train.py — Logistic Regression Trainer",
      badge: "alpha=1.0 · lbfgs",
      desc: "Fits LogisticRegression(alpha=1.0, solver='lbfgs', max_iter=1000) on train only, computes Top-1/Top-3/Macro-F1/5-bin ECE, and verifies 0.00e+00 parity."
    },
    artifact: {
      title: "healthtrack/artifact.py — Safe JSON Weights",
      badge: "Zero Pickle",
      desc: "Loads UTF-8 artifacts/model.json at startup; strictly validates schema_version=1, exact feature order, matrix dimensions, and finite float parameters."
    },
    input: {
      title: "healthtrack/input.py + safety.py — Bounded Parser",
      badge: "8 KiB · NFKC · Safety",
      desc: "Checks body/token bounds, normalizes Unicode NFKC + aliases, and runs whole-token emergency phrase detection before any scoring."
    },
    urgent: {
      title: "healthtrack/templates/urgency.html — Emergency Override",
      badge: "HTTP 200 · No Scoring",
      desc: "Triggered by 'chest pain' or 'difficulty breathing'. Immediately suppresses model ranking and displays prominent emergency guidance."
    },
    model: {
      title: "healthtrack/model.py + ranking.py — Softmax & Top-3",
      badge: "predict_top3()",
      desc: "Vectorizes canonical IDs, runs numerically stable softmax, validates distribution sum within 1e-8, and ranks top 3 via deterministic rank_scores()."
    },
    report: {
      title: "healthtrack/report.py + save.js — Results & Local Save",
      badge: "Stateless JSON",
      desc: "Builds one canonical report object rendered in results.html and downloaded client-side as healthtrack-results.json with Cache-Control: no-store."
    }
  };

  document.addEventListener("DOMContentLoaded", function () {
    // 1. Scroll reveal
    var reveals = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window && reveals.length) {
      var obs = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting) {
            e.target.classList.add("is-visible");
            obs.unobserve(e.target);
          }
        });
      }, { threshold: 0.1 });
      reveals.forEach(function (el) { obs.observe(el); });
    } else {
      reveals.forEach(function (el) { el.classList.add("is-visible"); });
    }

    // 2. Interactive Hero Preset Switcher
    var presetBtns = document.querySelectorAll("[data-hero-preset]");
    var chipsEl = document.getElementById("hero-chips");
    var barsEl = document.getElementById("hero-bars");
    if (presetBtns.length && chipsEl && barsEl) {
      presetBtns.forEach(function (btn) {
        btn.addEventListener("click", function () {
          var key = btn.getAttribute("data-hero-preset");
          var data = HERO_PRESETS[key];
          if (!data) return;
          presetBtns.forEach(function (b) { b.classList.toggle("is-active", b === btn); });
          chipsEl.innerHTML = data.chips.map(function (c) {
            return '<span class="chip">' + c + "</span>";
          }).join("");
          barsEl.innerHTML = data.bars.map(function (row) {
            var w = Math.max(row[1], 3);
            return '<div class="preview-bar-row"><div class="preview-bar-label"><span>' +
              row[0] + "</span><span>" + row[1].toFixed(1) + '%</span></div><div class="bar-track"><div class="bar-fill" style="width:' +
              w + '%;"></div></div></div>';
          }).join("");
        });
      });
    }

    // 3. Interactive SVG Architecture Diagram & Flow Simulator
    var archNodes = document.querySelectorAll(".arch-node");
    var inspTitle = document.getElementById("arch-insp-title");
    var inspDesc = document.getElementById("arch-insp-desc");
    var inspBadge = document.getElementById("arch-insp-badge");
    var simBtn = document.getElementById("arch-sim-btn");

    function selectNode(nodeKey) {
      var info = ARCH_NODES[nodeKey];
      if (!info || !inspTitle) return;
      archNodes.forEach(function (n) {
        n.classList.toggle("is-active", n.getAttribute("data-node") === nodeKey);
      });
      inspTitle.textContent = info.title;
      inspDesc.textContent = info.desc;
      if (inspBadge) inspBadge.textContent = info.badge;
    }

    if (archNodes.length) {
      archNodes.forEach(function (node) {
        node.addEventListener("click", function () {
          selectNode(node.getAttribute("data-node"));
        });
        node.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            selectNode(node.getAttribute("data-node"));
          }
        });
      });
    }

    if (simBtn) {
      var simTimer = null;
      simBtn.addEventListener("click", function () {
        if (simTimer) clearInterval(simTimer);
        var sequence = ["profiles", "generate", "train", "artifact", "input", "model", "report"];
        var idx = 0;
        simBtn.textContent = "Simulating...";
        selectNode(sequence[0]);
        simTimer = setInterval(function () {
          idx += 1;
          if (idx >= sequence.length) {
            clearInterval(simTimer);
            simTimer = null;
            simBtn.textContent = "Simulate Flow ▶";
            return;
          }
          selectNode(sequence[idx]);
        }, 950);
      });
    }

    // 4. Symptom Checker Dynamic Counter & Quick Presets
    var form = document.getElementById("symptom-form");
    var countBadge = document.getElementById("selected-count");
    if (form && countBadge) {
      var checkboxes = form.querySelectorAll('input[type="checkbox"][name="symptom"]');
      function updateCount() {
        var n = 0;
        checkboxes.forEach(function (cb) { if (cb.checked) n += 1; });
        countBadge.textContent = n + " selected";
      }
      checkboxes.forEach(function (cb) { cb.addEventListener("change", updateCount); });
      updateCount();

      var quickBtns = document.querySelectorAll("[data-checker-preset]");
      var textEl = document.getElementById("symptoms_text");
      var presets = {
        allergy: ["congestion", "itchy_eyes", "sneezing"],
        flu: ["body_aches", "cough", "fever"],
        migraine: ["headache", "light_sensitivity", "sound_sensitivity"],
        clear: []
      };
      quickBtns.forEach(function (btn) {
        btn.addEventListener("click", function () {
          var list = presets[btn.getAttribute("data-checker-preset")] || [];
          checkboxes.forEach(function (cb) { cb.checked = list.indexOf(cb.value) !== -1; });
          if (textEl && btn.getAttribute("data-checker-preset") === "clear") textEl.value = "";
          updateCount();
        });
      });
    }
  });
})();
