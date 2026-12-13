/* ==========================================================================
   FoodShield AI — Ingredient Insights & Health Issues / Risks Pages
   ========================================================================== */

const Insights = (() => {
  function _getActiveScan() {
    if (App.state.latestScan) return App.state.latestScan;
    if (App.state.scansCache && App.state.scansCache.length) return App.state.scansCache[0];
    return null;
  }

  function _ingredientIconSvg(kind) {
    const icons = {
      droplet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>',
      sparkles: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l1.9 4.6L18.5 9.5l-4.6 1.9L12 16l-1.9-4.6L5.5 9.5l4.6-1.9L12 3z"/><path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z"/></svg>',
      cube: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>',
      shield: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
      palette: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="13.5" cy="6.5" r=".5"/><circle cx="17.5" cy="10.5" r=".5"/><circle cx="8.5" cy="7.5" r=".5"/><circle cx="6.5" cy="12.5" r=".5"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/></svg>',
      grain: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v20"/><path d="M7 6c2 2 5 2 5 2s3 0 5-2"/><path d="M7 12c2 2 5 2 5 2s3 0 5-2"/><path d="M7 18c2 2 5 2 5 2s3 0 5-2"/></svg>',
      leaf: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/></svg>',
    };
    return icons[kind] || icons.leaf;
  }

  function _riskIconSvg(kind) {
    const icons = {
      heart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/></svg>',
      scale: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v18"/><path d="M5 7h14"/><path d="M3 14l2-7 2 7a2 2 0 0 1-4 0z"/><path d="M17 14l2-7 2 7a2 2 0 0 1-4 0z"/></svg>',
      stomach: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>',
      alert: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
      flask: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 3h6"/><path d="M10 3v6l-5 8a2 2 0 0 0 1.7 3h10.6a2 2 0 0 0 1.7-3l-5-8V3"/></svg>',
    };
    return icons[kind] || icons.alert;
  }

  function _tagToneClass(tagType) {
    if (tagType === "positive") return "pastel-green";
    if (tagType === "sugar" || tagType === "fat") return "pastel-yellow";
    if (tagType === "preservative" || tagType === "colour" || tagType === "allergen") return "pastel-coral";
    if (tagType === "additive" || tagType === "flavour") return "pastel-blue";
    return "pastel-mint";
  }

  function _riskBadgeClass(level) {
    const l = (level || "").toLowerCase();
    if (l.includes("high")) return "risk-high";
    if (l.includes("moderate")) return "risk-moderate";
    return "risk-low";
  }

  async function _ensureScan(scanId) {
    if (scanId) {
      if (App.state.latestScan && App.state.latestScan.id === scanId) {
        return App.state.latestScan;
      }
      const data = await App.apiFetch(`/api/scan/${scanId}`);
      App.state.latestScan = data.scan;
      return data.scan;
    }
    let scan = _getActiveScan();
    if (scan && (!scan.analysis || !scan.analysis.ingredient_insights || !scan.analysis.health_risks)) {
      const data = await App.apiFetch(`/api/scan/${scan.id}`);
      scan = data.scan;
      App.state.latestScan = scan;
    }
    return scan;
  }

  async function openIngredients(scanId = null) {
    try {
      const scan = await _ensureScan(scanId);
      renderIngredients(scan);
      App.navigate("ingredients");
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function openHealthRisks(scanId = null) {
    try {
      const scan = await _ensureScan(scanId);
      renderHealthRisks(scan);
      App.navigate("health-risks");
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  function renderIngredients(scan = null) {
    const container = document.getElementById("ingredients-content");
    if (!container) return;
    const active = scan || _getActiveScan();

    if (!active) {
      container.innerHTML = `
        <div class="empty-state-card">
          <h3>No Scanned Product Selected</h3>
          <p>Scan or upload a food packet first to inspect detected ingredients, INS additive codes, purposes, and simple consumer explanations.</p>
          <button type="button" class="btn-primary-pill" onclick="App.navigate('scan')">Scan a Food Product</button>
        </div>
      `;
      return;
    }

    const ana = active.analysis || {};
    const info = ana.ingredient_insights || {};
    const thumb = active.image_paths && active.image_paths[0] ? active.image_paths[0].url : "/static/img/hero_basket.png";
    const items = info.items || [];

    const cardsHtml = items.length
      ? items
          .map(
            (item) => `
          <div class="card-panel insight-card">
            <div class="insight-card-head">
              <div class="insight-icon-circle ${_tagToneClass(item.tag_type)}">
                ${_ingredientIconSvg(item.icon)}
              </div>
              <div class="insight-head-text">
                <h3>${App.escapeHtml(item.name)}</h3>
                <div class="insight-badges-row">
                  <span class="ins-pill">${App.escapeHtml(item.ins_code || "No INS code")}</span>
                  <span class="purpose-pill">${App.escapeHtml(item.purpose)}</span>
                </div>
              </div>
            </div>
            <div class="insight-detail-block">
              <div class="insight-row"><strong>Simple Explanation:</strong> ${App.escapeHtml(item.simple_summary)}</div>
              <div class="insight-row"><strong>Why Used in Food:</strong> ${App.escapeHtml(item.why_used)}</div>
              <div class="insight-row concern-line"><strong>Possible Concerns:</strong> ${App.escapeHtml(item.concerns)}</div>
            </div>
          </div>
        `
          )
          .join("")
      : `
        <div class="card-panel">
          <div class="panel-title-sm">Ingredients Not Readable</div>
          <p style="font-size:13px;color:#4a5d51;margin-bottom:10px;">${App.escapeHtml(info.note || "Upload a clear back-label image containing the ingredients list.")}</p>
          <button type="button" class="btn-green-sm" onclick="Scanner.appendBackLabelToScan(${active.id})">+ Upload Back Label</button>
        </div>
      `;

    container.innerHTML = `
      <div class="insight-product-banner">
        <img src="${App.escapeHtml(thumb)}" alt="" class="scan-mini-thumb" />
        <div style="flex:1;min-width:0;">
          <h2>${App.escapeHtml(active.product_name || "Unidentified Product")}</h2>
          <p>${App.escapeHtml(info.note || `${items.length} ingredient insight(s) detected`)}</p>
        </div>
        <span class="area-badge">${items.length} items</span>
      </div>

      ${
        info.raw_ingredients
          ? `<div class="card-panel" style="margin-bottom:12px;">
               <div class="panel-title-sm">Extracted Label Ingredients</div>
               <p style="font-size:12.5px;color:#36473d;line-height:1.45;">${App.escapeHtml(info.raw_ingredients)}</p>
             </div>`
          : ""
      }

      <div class="insights-cards-list">${cardsHtml}</div>

      <div style="display:flex;gap:8px;margin-top:12px;">
        <button type="button" class="btn-outline-sm" style="flex:1;" onclick="App.openScanById(${active.id})">Back to Analysis</button>
        <button type="button" class="btn-primary-pill" style="flex:1;padding:9px 14px;" onclick="Insights.openHealthRisks(${active.id})">Health Issues &amp; Risks</button>
      </div>
    `;
  }

  function renderHealthRisks(scan = null) {
    const container = document.getElementById("health-risks-content");
    if (!container) return;
    const active = scan || _getActiveScan();

    if (!active) {
      container.innerHTML = `
        <div class="empty-state-card">
          <h3>No Scanned Product Selected</h3>
          <p>Scan or upload a food packet first to review potential health considerations supported by its nutrition and ingredient label.</p>
          <button type="button" class="btn-primary-pill" onclick="App.navigate('scan')">Scan a Food Product</button>
        </div>
      `;
      return;
    }

    const ana = active.analysis || {};
    const hr = ana.health_risks || {};
    const thumb = active.image_paths && active.image_paths[0] ? active.image_paths[0].url : "/static/img/hero_basket.png";
    const risks = hr.risks || [];

    let bodyHtml = "";
    if (!hr.available) {
      bodyHtml = `
        <div class="card-panel">
          <div class="panel-title-sm">Back Label Needed for Risk Check</div>
          <p style="font-size:13px;color:#4a5d51;margin-bottom:10px;">${App.escapeHtml(hr.summary || "Upload the back nutrition & ingredients label.")}</p>
          <button type="button" class="btn-green-sm" onclick="Scanner.appendBackLabelToScan(${active.id})">+ Upload Back Label</button>
        </div>
      `;
    } else if (!risks.length) {
      bodyHtml = `
        <div class="alert-banner-box sev-good">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
          <div>
            <strong>Low Label Risk Profile</strong>
            <span>${App.escapeHtml(hr.summary)}</span>
          </div>
        </div>
      `;
    } else {
      bodyHtml = risks
        .map(
          (r) => `
        <div class="card-panel risk-card">
          <div class="risk-card-head">
            <div class="risk-icon-circle ${_riskBadgeClass(r.risk_level)}">
              ${_riskIconSvg(r.icon)}
            </div>
            <div style="flex:1;min-width:0;">
              <h3>${App.escapeHtml(r.title)}</h3>
              <div class="insight-badges-row">
                <span class="risk-level-pill ${_riskBadgeClass(r.risk_level)}">${App.escapeHtml(r.risk_level)} Risk</span>
                <span class="evidence-pill">${App.escapeHtml(r.evidence)}</span>
              </div>
            </div>
          </div>
          <p class="risk-explanation">${App.escapeHtml(r.explanation)}</p>
        </div>
      `
        )
        .join("");
    }

    container.innerHTML = `
      <div class="insight-product-banner">
        <img src="${App.escapeHtml(thumb)}" alt="" class="scan-mini-thumb" />
        <div style="flex:1;min-width:0;">
          <h2>${App.escapeHtml(active.product_name || "Unidentified Product")}</h2>
          <p>${App.escapeHtml(hr.summary || "")}</p>
        </div>
        <span class="area-badge">${risks.length} check(s)</span>
      </div>

      <div class="insights-cards-list">${bodyHtml}</div>

      <div class="alert-banner-box sev-info" style="margin-top:12px;">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
        <div>
          <strong>Consumer Guidance Note</strong>
          <span>${App.escapeHtml(hr.disclaimer || "Potential risks are informational label-based insights and not confirmed medical diagnoses.")}</span>
        </div>
      </div>

      <div style="display:flex;gap:8px;margin-top:10px;">
        <button type="button" class="btn-outline-sm" style="flex:1;" onclick="App.openScanById(${active.id})">Back to Analysis</button>
        <button type="button" class="btn-primary-pill" style="flex:1;padding:9px 14px;" onclick="Insights.openIngredients(${active.id})">Ingredient Insights</button>
      </div>
    `;
  }

  return {
    openIngredients,
    openHealthRisks,
    renderIngredients,
    renderHealthRisks,
  };
})();
