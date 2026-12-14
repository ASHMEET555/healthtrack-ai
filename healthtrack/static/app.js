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
      title: "Symptom Profiles — Knowledge Base",
      badge: "Offline Stage 1",
      desc: "Defines 6 fictional conditions, 19 canonical symptoms, and common everyday aliases (such as 'stuffy nose' for congestion) as the single source of truth."
    },
    generate: {
      title: "Synthetic Dataset Generator",
      badge: "720 Cases · 0 Leakage",
      desc: "Creates 720 deterministic fictional cases and splits them into train (432), validation (144), and test (144) groups so no symptom pattern leaks across splits."
    },
    train: {
      title: "Multiclass Classifier Training",
      badge: "Logistic Regression",
      desc: "Fits a regularized multiclass model on training cases only, evaluates Top-1, Top-3, Macro F1, and calibration (ECE), and benchmarks against the analytical Bayes ceiling."
    },
    artifact: {
      title: "Validated Model Artifact",
      badge: "Zero Pickle · 0.00 Drift",
      desc: "Exports transparent numeric weights to a safe JSON format verified to match the trained model to 0.00 difference, with strict schema and dimension checks at startup."
    },
    input: {
      title: "Symptom Input & Bounds Validator",
      badge: "Step 1 · Live Request",
      desc: "Enforces strict size limits (8 KiB, 500 characters, 32 items), normalizes text and aliases, and rejects empty submissions with clear recovery guidance."
    },
    safety: {
      title: "Emergency Safety Gate",
      badge: "Step 2 · Pre-Scoring",
      desc: "Inspects normalized whole tokens for urgent phrases before any model scoring occurs. Safe inputs continue to the scoring engine; urgent phrases branch immediately."
    },
    urgent: {
      title: "Urgent Help Notice",
      badge: "Emergency Override",
      desc: "Triggered by phrases like 'chest pain' or 'difficulty breathing'. Immediately disables condition ranking and directs the user to call local emergency services."
    },
    model: {
      title: "Probability Scoring & Top-3 Ranker",
      badge: "Step 3 · Inference",
      desc: "Converts recognized symptoms into a binary vector, computes stable softmax probabilities across all 6 conditions, and returns the top 3 in deterministic order."
    },
    report: {
      title: "Results Display & Stateless Local Save",
      badge: "Step 4 · Zero Storage",
      desc: "Renders the three ranked conditions alongside plain-language score explanations and lets the user download a local JSON report without storing anything on the server."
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
        var sequence = ["profiles", "generate", "train", "artifact", "input", "safety", "model", "report"];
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
