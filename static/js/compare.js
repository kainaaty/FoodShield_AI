/* ==========================================================================
   FoodShield AI — Product Comparison & Chart.js Visualisation
   ========================================================================== */

const Compare = (() => {
  let selectedIds = [];
  let availableScans = [];
  let compareChart = null;
  let lastResult = null;

  async function loadAvailableScans(skipAuto = false) {
    try {
      const data = await App.apiFetch("/api/scans");
      availableScans = data.scans || [];
      const select = document.getElementById("compare-scan-select");
      if (!select) return;
      select.innerHTML = '<option value="">Select from scanned products...</option>';
      availableScans.forEach((s) => {
        const stars = s.rating && s.rating.stars !== null ? `${Number(s.rating.stars).toFixed(1)}★` : "N/A";
        const opt = document.createElement("option");
        opt.value = s.id;
        opt.textContent = `${s.product_name} (${stars})`;
        select.appendChild(opt);
      });
      // Auto-populate first 2 scans if none chosen yet and 2+ scans exist
      if (!skipAuto && selectedIds.length === 0 && availableScans.length >= 2) {
        selectedIds = [availableScans[0].id, availableScans[1].id];
        renderSelectedChips();
        runComparison();
      } else {
        renderSelectedChips();
      }
    } catch (_e) {}
  }

  function addSelectedScan() {
    const sel = document.getElementById("compare-scan-select");
    if (!sel || !sel.value) {
      App.toast("Please select a product from the dropdown first.", true);
      return;
    }
    const id = parseInt(sel.value, 10);
    if (!id) return;
    if (selectedIds.includes(id)) {
      App.toast("This product is already in your comparison list.");
      return;
    }
    selectedIds.push(id);
    sel.value = "";
    renderSelectedChips();
    const added = availableScans.find((x) => x.id === id);
    App.toast(`Added ${added ? added.product_name : "product"} to comparison.`);
    if (selectedIds.length >= 2) {
      runComparison();
    }
  }

  function addScanDirect(scanId) {
    if (!selectedIds.includes(scanId)) {
      selectedIds.push(scanId);
    }
    App.navigate("compare");
  }

  async function addByBarcode() {
    const code = document.getElementById("compare-barcode-input").value.trim().replace(/\s+/g, "");
    if (!code) {
      App.toast("Enter a barcode number first.", true);
      return;
    }
    try {
      App.showLoading("Looking up barcode product...");
      const data = await App.apiFetch(`/api/barcode/${encodeURIComponent(code)}`);
      if (!data.found) {
        App.toast(data.message || "Barcode not found. Scan the packet first.", true);
        return;
      }

      let scanObj = data.record && data.record.scan ? data.record.scan : null;
      if (!scanObj) {
        const analyzed = await App.apiFetch("/api/barcode/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ barcode: data.barcode }),
        });
        scanObj = analyzed.scan;
      }

      if (scanObj && scanObj.id) {
        await loadAvailableScans(true);
        if (!selectedIds.includes(scanObj.id)) {
          selectedIds.push(scanObj.id);
          renderSelectedChips();
        }
        App.toast(`Added ${scanObj.product_name} to comparison.`);
        if (selectedIds.length >= 2) {
          await runComparison();
        }
      }
    } catch (err) {
      App.toast(err.message, true);
    } finally {
      App.hideLoading();
    }
  }

  function removeSelected(id) {
    selectedIds = selectedIds.filter((x) => x !== id);
    renderSelectedChips();
  }

  function renderSelectedChips() {
    const box = document.getElementById("compare-selected-chips");
    if (!box) return;
    if (!selectedIds.length) {
      box.innerHTML = '<span class="muted-note">Select 2 or more scanned products above.</span>';
      return;
    }
    box.innerHTML = selectedIds
      .map((id) => {
        const s = availableScans.find((x) => x.id === id);
        const name = s ? s.product_name : `Product #${id}`;
        return `<span class="selected-chip">${App.escapeHtml(name)} <button type="button" onclick="Compare.removeSelected(${id})">&times;</button></span>`;
      })
      .join("");
  }

  async function runComparison() {
    if (selectedIds.length < 2) {
      App.toast("Please select at least 2 products to compare.", true);
      return;
    }
    try {
      App.showLoading("Comparing nutritional profiles...");
      const data = await App.apiFetch("/api/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scan_ids: selectedIds }),
      });
      lastResult = data;
      renderResults(data);
      if (typeof FoodShieldStore !== "undefined") FoodShieldStore.notifyMutation();
    } catch (err) {
      App.toast(err.message, true);
    } finally {
      App.hideLoading();
    }
  }

  function _levelDot(metric, val) {
    if (val === "Not available") return "";
    if (metric === "Sugar") {
      const num = parseFloat(val);
      if (!isNaN(num)) return `<span class="ind-dot ${num <= 5 ? "ind-low" : num <= 15 ? "ind-moderate" : "ind-high"}"></span>`;
    }
    if (metric === "Sodium") {
      const num = parseFloat(val);
      if (!isNaN(num)) return `<span class="ind-dot ${num <= 120 ? "ind-low" : num <= 500 ? "ind-moderate" : "ind-high"}"></span>`;
    }
    if (metric === "Total Fat") {
      const num = parseFloat(val);
      if (!isNaN(num)) return `<span class="ind-dot ${num <= 3 ? "ind-low" : num <= 17.5 ? "ind-moderate" : "ind-high"}"></span>`;
    }
    return "";
  }

  function renderResults(data) {
    const container = document.getElementById("compare-results-container");
    const products = data.products || [];
    const tableRows = data.comparison_table || [];

    const cardsHtml = products
      .map((p) => {
        const thumb = p.image_url || "/static/img/hero_basket.png";
        const stars = p.stars !== null && p.stars !== undefined ? `★ ${Number(p.stars).toFixed(1)}/5` : "Not available";
        return `
        <div class="compare-prod-card">
          <img src="${App.escapeHtml(thumb)}" alt="${App.escapeHtml(p.product_name)}" />
          <h4>${App.escapeHtml(p.product_name)}</h4>
          <div style="font-size:13px;font-weight:800;color:#c27805;">${stars}</div>
          <small style="font-size:10.5px;color:#617168;">${p.label_verified ? "Verified" : "OCR Extracted"}</small>
        </div>
      `;
      })
      .join("");

    const headersHtml = products.map((p) => `<th>${App.escapeHtml(p.product_name.slice(0, 18))}</th>`).join("");
    const rowsHtml = tableRows
      .map(
        (r) => `
      <tr>
        <td>${App.escapeHtml(r.metric)}</td>
        ${r.values.map((v) => `<td>${_levelDot(r.metric, v)}${App.escapeHtml(v)}</td>`).join("")}
      </tr>
    `
      )
      .join("");

    const diffBullets = (data.differences_explanation || [])
      .map((d) => `<li>${App.escapeHtml(d)}</li>`)
      .join("") || "<li>Values are similar or missing across selected fields.</li>";

    const ingDiffs = (data.ingredient_differences && data.ingredient_differences.unique_by_product) || [];
    const ingHtml = ingDiffs
      .map(
        (u) => `<li><strong>Only in ${App.escapeHtml(u.product_name)}:</strong> ${u.unique_ingredients.length ? App.escapeHtml(u.unique_ingredients.join(", ")) : "No unique tokens parsed"}</li>`
      )
      .join("");

    container.innerHTML = `
      <div class="compare-products-grid">${cardsHtml}</div>

      <div class="compare-table-wrap">
        <table class="compare-table">
          <thead>
            <tr><th>Metric</th>${headersHtml}</tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>

      <div class="recommend-banner">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
        <div>${App.escapeHtml(data.recommendation || "")}</div>
      </div>

      <div class="card-panel" style="margin-bottom:12px;">
        <div class="panel-title-sm">Nutritional Comparison Chart</div>
        <canvas id="compare-bar-chart" height="190"></canvas>
      </div>

      <button type="button" class="btn-primary-pill full-w" onclick="document.getElementById('compare-more-details').classList.toggle('hidden')">
        View More Details
      </button>

      <div id="compare-more-details" class="card-panel hidden" style="margin-top:10px;">
        <div class="panel-title-sm">Key Nutritional &amp; Ingredient Differences</div>
        <ul class="bullet-list">${diffBullets}${ingHtml}</ul>
      </div>
    `;

    renderChart(data.chart_data);
  }

  function renderChart(chartData) {
    const canvas = document.getElementById("compare-bar-chart");
    if (!canvas || !window.Chart || !chartData) return;
    if (compareChart) compareChart.destroy();

    const ds = chartData.datasets || {};
    compareChart = new Chart(canvas, {
      type: "bar",
      data: {
        labels: chartData.labels || [],
        datasets: [
          { label: "Sugar (g)", data: (ds.sugar_g || []).map((v) => v ?? 0), backgroundColor: "#f6c142" },
          { label: "Total Fat (g)", data: (ds.total_fat_g || []).map((v) => v ?? 0), backgroundColor: "#3898ec" },
          { label: "Protein (g)", data: (ds.protein_g || []).map((v) => v ?? 0), backgroundColor: "#169b47" },
          { label: "Fibre (g)", data: (ds.fibre_g || []).map((v) => v ?? 0), backgroundColor: "#7e6ae6" },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { position: "bottom", labels: { boxWidth: 11, font: { size: 11 } } } },
        scales: { y: { beginAtZero: true, title: { display: true, text: "Grams (g)" } } },
      },
    });
  }

  return {
    loadAvailableScans,
    addSelectedScan,
    addScanDirect,
    addByBarcode,
    removeSelected,
    runComparison,
  };
})();
