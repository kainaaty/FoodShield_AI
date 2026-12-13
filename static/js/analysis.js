/* ==========================================================================
   FoodShield AI — Analysis Result Renderer, Detailed Report & OCR Editor
   ========================================================================== */

const Analysis = (() => {
  let currentScan = null;
  let detailsExpanded = false;

  function _fmtNutrient(val, unit) {
    if (val === null || val === undefined) return "N/A";
    const num = Number(val);
    return `${Number.isInteger(num) ? num : num.toFixed(1)}${unit}`;
  }

  function _statusClass(rating) {
    if (!rating || rating.stars === null) return "status-incomplete";
    if (rating.stars >= 3.5) return "status-good";
    if (rating.stars >= 2.5) return "status-moderate";
    return "status-concern";
  }

  function render(scan, warnings = []) {
    currentScan = scan;
    detailsExpanded = false;
    const container = document.getElementById("analysis-content");
    if (!scan) return;

    const ext = scan.extracted || {};
    const nut = ext.nutrition || {};
    const ana = scan.analysis || {};
    const rat = scan.rating || {};
    const thumb = scan.image_paths && scan.image_paths[0] ? scan.image_paths[0].url : "/static/img/hero_basket.png";

    const starsText = rat.stars !== null && rat.stars !== undefined ? `${Number(rat.stars).toFixed(1)} / 5` : "Incomplete";
    const confPct = scan.overall_confidence ? `${Math.round(scan.overall_confidence * 100)}% OCR conf.` : "Manual / OCR";
    const basis = nut.basis || "per 100g";

    const warnHtml = (warnings || [])
      .map(
        (w) => `
      <div class="alert-banner-box sev-warning">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        <div>
          <strong>Action Recommended</strong>
          <span>${App.escapeHtml(w.message)}</span>
          ${w.type === "needs_back_label" ? `<div style="margin-top:6px;"><button type="button" class="btn-green-sm" onclick="Scanner.appendBackLabelToScan(${scan.id})">+ Upload Back Label Now</button></div>` : ""}
        </div>
      </div>
    `
      )
      .join("");

    const primaryAlert = ana.primary_alert || { severity: "info", title: "Summary", message: ana.summary || "" };

    container.innerHTML = `
      ${warnHtml}

      <!-- Product Summary Card -->
      <div class="analysis-hero-card">
        <img src="${App.escapeHtml(thumb)}" alt="${App.escapeHtml(scan.product_name)}" class="analysis-thumb" />
        <div class="analysis-title-block">
          <h2>${App.escapeHtml(scan.product_name || "Unidentified Product")}</h2>
          <div class="analysis-brand">
            ${App.escapeHtml(scan.brand || ana.product_category || "Packaged Food")}
            ${scan.label_verified ? ' • <strong style="color:#169b47;">User Verified</strong>' : ""}
          </div>
          <div class="star-rating-row">
            <span class="star-gold">★</span>
            <span class="rating-num">${starsText}</span>
            <span class="rating-meta">(${confPct})</span>
          </div>
        </div>
      </div>

      <!-- Overall Rating Status Pill -->
      <div class="status-pill-wide ${_statusClass(rat)}">
        <span>✓</span>
        <span>${App.escapeHtml(rat.label || "Analysis Ready")}</span>
      </div>

      <!-- Nutrition Facts (4 Pastel Cards matching Reference) -->
      <div class="section-header" style="margin-bottom:8px;">
        <h2>Nutrition Facts <span style="font-size:12px;font-weight:500;color:#617168;">(${App.escapeHtml(basis)})</span></h2>
      </div>
      <div class="nutrition-cards-4">
        <div class="nut-card pastel-coral">
          <svg viewBox="0 0 24 24" fill="none" stroke="#d14c3b" stroke-width="2"><path d="M12 2c1 4-2 6-2 10a4 4 0 0 0 8 0c0-3-2-5-2-8 2 2 4 5 4 8a8 8 0 1 1-16 0c0-4 3-7 8-10z"/></svg>
          <span class="nut-val">${_fmtNutrient(nut.calories, "")}</span>
          <span class="nut-lbl">Calories</span>
        </div>
        <div class="nut-card pastel-yellow">
          <svg viewBox="0 0 24 24" fill="none" stroke="#c8860b" stroke-width="2"><path d="M12 3l7 4v10l-7 4-7-4V7l7-4z"/></svg>
          <span class="nut-val">${_fmtNutrient(nut.total_sugar_g, "g")}</span>
          <span class="nut-lbl">Sugar</span>
        </div>
        <div class="nut-card pastel-blue">
          <svg viewBox="0 0 24 24" fill="none" stroke="#2c7bd9" stroke-width="2"><path d="M9 3h6l1 4H8l1-4z"/><rect x="7" y="7" width="10" height="14" rx="3"/></svg>
          <span class="nut-val">${_fmtNutrient(nut.sodium_mg, "mg")}</span>
          <span class="nut-lbl">Sodium</span>
        </div>
        <div class="nut-card pastel-ice">
          <svg viewBox="0 0 24 24" fill="none" stroke="#1e88b8" stroke-width="2"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>
          <span class="nut-val">${_fmtNutrient(nut.total_fat_g, "g")}</span>
          <span class="nut-lbl">Fat</span>
        </div>
      </div>

      <!-- Ingredients & Allergens -->
      <div class="info-block">
        <h3>Ingredients</h3>
        <p>${ext.ingredients ? App.escapeHtml(ext.ingredients) : '<span style="color:#78887f;">Not visible in uploaded image(s)</span>'}</p>
      </div>

      <div class="info-block">
        <h3>Allergens</h3>
        <p>${ext.allergens && ext.allergens.length ? App.escapeHtml(ext.allergens.join(", ")) : ext.ingredients ? "None matched in readable ingredients (check physical pack)" : '<span style="color:#78887f;">Not visible</span>'}</p>
      </div>

      <!-- Highlighted Alert Box -->
      <div class="alert-banner-box sev-${App.escapeHtml(primaryAlert.severity || "info")}">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
        <div>
          <strong>${App.escapeHtml(primaryAlert.title)}</strong>
          <span>${App.escapeHtml(primaryAlert.message)}</span>
        </div>
      </div>

      <!-- Primary CTA Button -->
      <button type="button" class="btn-primary-pill full-w" onclick="Analysis.toggleDetailedReport()">
        View Detailed Report
      </button>

      <div style="display:flex;gap:8px;margin-top:10px;">
        <button type="button" class="btn-outline-sm" style="flex:1;" onclick="Insights.openIngredients(${scan.id})">Ingredient Insights</button>
        <button type="button" class="btn-outline-sm" style="flex:1;" onclick="Insights.openHealthRisks(${scan.id})">Health Issues &amp; Risks</button>
      </div>
      <div style="display:flex;gap:8px;margin-top:8px;">
        <button type="button" class="btn-outline-sm" style="flex:1;" onclick="Compare.addScanDirect(${scan.id})">Compare Product</button>
      </div>

      <!-- Expandable Comprehensive Report & OCR Correction Editor -->
      <div id="detailed-report-drawer" class="detailed-report-drawer hidden">
        ${_renderDetailedDrawerHtml(scan)}
      </div>
    `;
  }

  function _renderDetailedDrawerHtml(scan) {
    const ext = scan.extracted || {};
    const nut = ext.nutrition || {};
    const ana = scan.analysis || {};
    const rat = scan.rating || {};
    const rawOcr = scan.raw_ocr || {};

    const posList = (ana.positive_observations || []).map((x) => `<li>${App.escapeHtml(x)}</li>`).join("") || "<li>None highlighted from available data.</li>";
    const conList = (ana.nutritional_concerns || []).map((x) => `<li>${App.escapeHtml(x)}</li>`).join("") || "<li>No major concerns flagged from available values.</li>";
    const recList = (ana.recommendations || []).map((x) => `<li>${App.escapeHtml(x)}</li>`).join("");
    const ingExp = (ana.ingredient_explanations || [])
      .map((i) => `<li><strong>${App.escapeHtml(i.ingredient)}:</strong> ${App.escapeHtml(i.explanation)}</li>`)
      .join("") || "<li>Upload a clear ingredients list to see plain-language explanations.</li>";

    const criteriaHtml = (rat.criteria_breakdown || [])
      .map((c) => `<li><strong>${App.escapeHtml(c.criterion)}:</strong> ${App.escapeHtml(c.value)} (${c.impact >= 0 ? "+" : ""}${c.impact} pts — ${App.escapeHtml(c.note)})</li>`)
      .join("") || "<li>Insufficient label data to score individual criteria.</li>";

    const missingTags = (ext.missing_fields || [])
      .map((m) => `<span class="tag-pill warn">${App.escapeHtml(m)}</span>`)
      .join("") || '<span class="tag-pill">All key fields captured</span>';

    const additivesTags = (ext.additives || [])
      .map((a) => `<span class="tag-pill danger">${App.escapeHtml(a)}</span>`)
      .join("") || '<span class="tag-pill">None detected</span>';

    return `
      <div class="card-panel">
        <div class="panel-title-sm">Full Extracted Nutrition &amp; Label Metadata</div>
        <div class="tag-row" style="margin-bottom:8px;">
          <span class="tag-pill">Sat. Fat: ${_fmtNutrient(nut.saturated_fat_g, "g")}</span>
          <span class="tag-pill">Trans Fat: ${_fmtNutrient(nut.trans_fat_g, "g")}</span>
          <span class="tag-pill">Carbs: ${_fmtNutrient(nut.carbohydrates_g, "g")}</span>
          <span class="tag-pill">Added Sugar: ${_fmtNutrient(nut.added_sugar_g, "g")}</span>
          <span class="tag-pill">Protein: ${_fmtNutrient(nut.protein_g, "g")}</span>
          <span class="tag-pill">Fibre: ${_fmtNutrient(nut.dietary_fibre_g, "g")}</span>
        </div>
        <ul class="bullet-list">
          <li><strong>Additives &amp; Preservatives:</strong> <div class="tag-row" style="margin-top:4px;">${additivesTags}</div></li>
          <li><strong>Dietary Symbol:</strong> ${App.escapeHtml(ext.diet_symbol || "Not visible")}</li>
          <li><strong>Mfg Date:</strong> ${App.escapeHtml(ext.manufacturing_date || "Not visible")} | <strong>Expiry / Best Before:</strong> ${App.escapeHtml(ext.expiry_date || "Not visible")}</li>
          <li><strong>Batch No.:</strong> ${App.escapeHtml(ext.batch_number || "Not visible")} | <strong>FSSAI Lic.:</strong> ${App.escapeHtml(ext.fssai_license || "Not visible")}</li>
          <li><strong>Manufacturer:</strong> ${App.escapeHtml(ext.manufacturer || "Not visible")}</li>
        </ul>
      </div>

      <div class="card-panel">
        <div class="panel-title-sm">AI Consumer Breakdown</div>
        <p style="font-size:12.5px;margin-bottom:8px;"><strong>Positive Observations:</strong></p>
        <ul class="bullet-list" style="margin-bottom:10px;">${posList}</ul>
        <p style="font-size:12.5px;margin-bottom:8px;"><strong>Nutritional &amp; Label Concerns:</strong></p>
        <ul class="bullet-list" style="margin-bottom:10px;">${conList}</ul>
        <p style="font-size:12.5px;margin-bottom:8px;"><strong>Ingredient Explanations:</strong></p>
        <ul class="bullet-list" style="margin-bottom:10px;">${ingExp}</ul>
        <p style="font-size:12.5px;margin-bottom:8px;"><strong>Practical Recommendations:</strong></p>
        <ul class="bullet-list">${recList}</ul>
      </div>

      <div class="card-panel">
        <div class="panel-title-sm">FoodShield Rating Transparency</div>
        <p style="font-size:12.5px;margin-bottom:8px;">${App.escapeHtml(rat.explanation || "")}</p>
        <ul class="bullet-list" style="margin-bottom:8px;">${criteriaHtml}</ul>
        <p style="font-size:11px;color:#617168;"><em>${App.escapeHtml(rat.disclaimer || "")}</em></p>
      </div>

      <div class="card-panel">
        <div class="panel-title-sm">Missing or Unreadable Fields</div>
        <div class="tag-row">${missingTags}</div>
      </div>

      <div class="card-panel">
        <div class="panel-title-sm">Verify or Correct OCR Values</div>
        <form onsubmit="Analysis.saveCorrections(event)">
          <div class="ocr-edit-grid">
            <div><label>Product Name</label><input type="text" id="edit-product-name" value="${App.escapeHtml(ext.product_name || "")}" /></div>
            <div><label>Brand</label><input type="text" id="edit-brand" value="${App.escapeHtml(ext.brand || "")}" /></div>
            <div><label>Calories (kcal)</label><input type="number" step="0.1" id="edit-calories" value="${nut.calories ?? ""}" /></div>
            <div><label>Total Sugar (g)</label><input type="number" step="0.1" id="edit-sugar" value="${nut.total_sugar_g ?? ""}" /></div>
            <div><label>Sodium (mg)</label><input type="number" step="0.1" id="edit-sodium" value="${nut.sodium_mg ?? ""}" /></div>
            <div><label>Total Fat (g)</label><input type="number" step="0.1" id="edit-fat" value="${nut.total_fat_g ?? ""}" /></div>
            <div><label>Saturated Fat (g)</label><input type="number" step="0.1" id="edit-sat-fat" value="${nut.saturated_fat_g ?? ""}" /></div>
            <div><label>Protein (g)</label><input type="number" step="0.1" id="edit-protein" value="${nut.protein_g ?? ""}" /></div>
            <div><label>Dietary Fibre (g)</label><input type="number" step="0.1" id="edit-fibre" value="${nut.dietary_fibre_g ?? ""}" /></div>
            <div><label>Expiry Date</label><input type="text" id="edit-expiry" value="${App.escapeHtml(ext.expiry_date || "")}" /></div>
            <div><label>Batch Number</label><input type="text" id="edit-batch" value="${App.escapeHtml(ext.batch_number || "")}" /></div>
            <div><label>FSSAI Licence</label><input type="text" id="edit-fssai" value="${App.escapeHtml(ext.fssai_license || "")}" /></div>
            <div class="full-span"><label>Ingredients</label><textarea id="edit-ingredients" rows="2">${App.escapeHtml(ext.ingredients || "")}</textarea></div>
          </div>
          <div style="display:flex;gap:8px;margin-top:10px;">
            <button type="submit" class="btn-green-sm" style="flex:1;">Save Corrections &amp; Re-analyse</button>
            <button type="button" class="btn-outline-sm" onclick="Scanner.appendBackLabelToScan(${scan.id})">+ Add Image</button>
          </div>
        </form>
      </div>

      <div class="card-panel">
        <div class="panel-title-sm">OCR Engine Output (${App.escapeHtml(scan.ocr_engine || "OCR")})</div>
        <pre style="white-space:pre-wrap;word-break:break-word;font-size:11px;color:#4a5d51;background:#f6fbf8;padding:8px;border-radius:8px;">${App.escapeHtml(rawOcr.combined_text || "No raw text captured.")}</pre>
      </div>
    `;
  }

  function toggleDetailedReport() {
    const drawer = document.getElementById("detailed-report-drawer");
    if (!drawer) return;
    detailsExpanded = !detailsExpanded;
    drawer.classList.toggle("hidden", !detailsExpanded);
    if (detailsExpanded) {
      drawer.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  async function saveCorrections(event) {
    event.preventDefault();
    if (!currentScan) return;
    const numVal = (id) => {
      const v = document.getElementById(id).value;
      return v === "" ? null : Number(v);
    };
    const payload = {
      product_name: document.getElementById("edit-product-name").value.trim(),
      brand: document.getElementById("edit-brand").value.trim(),
      ingredients: document.getElementById("edit-ingredients").value.trim(),
      expiry_date: document.getElementById("edit-expiry").value.trim(),
      batch_number: document.getElementById("edit-batch").value.trim(),
      fssai_license: document.getElementById("edit-fssai").value.trim(),
      nutrition: {
        calories: numVal("edit-calories"),
        total_sugar_g: numVal("edit-sugar"),
        sodium_mg: numVal("edit-sodium"),
        total_fat_g: numVal("edit-fat"),
        saturated_fat_g: numVal("edit-sat-fat"),
        protein_g: numVal("edit-protein"),
        dietary_fibre_g: numVal("edit-fibre"),
      },
    };
    try {
      App.showLoading("Updating label data & recalculating FoodShield rating...");
      const data = await App.apiFetch(`/api/scan/${currentScan.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      App.state.latestScan = data.scan;
      render(data.scan);
      App.toast("Label corrections saved and re-analysed.");
      if (typeof FoodShieldStore !== "undefined") FoodShieldStore.notifyMutation();
    } catch (err) {
      App.toast(err.message, true);
    } finally {
      App.hideLoading();
    }
  }

  function shareResult() {
    if (!currentScan) return;
    const rat = currentScan.rating || {};
    const txt = `FoodShield AI Summary — ${currentScan.product_name}: ${rat.stars ?? "N/A"}/5 (${rat.label || ""}). ${(currentScan.analysis || {}).summary || ""}`;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(() => App.toast("Analysis summary copied to clipboard."));
    } else {
      App.toast("Summary ready.");
    }
  }

  return {
    render,
    toggleDetailedReport,
    saveCorrections,
    shareResult,
  };
})();
