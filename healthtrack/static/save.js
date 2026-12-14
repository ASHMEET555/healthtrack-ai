(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var btn = document.getElementById("save-results-btn");
    var dataEl = document.getElementById("report-data");
    var statusEl = document.getElementById("save-status");
    if (!btn || !dataEl) {
      return;
    }

    btn.addEventListener("click", function () {
      var rawJson = dataEl.textContent || "{}";
      var blob = new Blob([rawJson], { type: "application/json;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var link = document.createElement("a");
      link.href = url;
      link.download = "healthtrack-results.json";
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      if (statusEl) {
        statusEl.textContent = "Saved healthtrack-results.json";
      }
      setTimeout(function () {
        URL.revokeObjectURL(url);
      }, 100);
    });
  });
})();
