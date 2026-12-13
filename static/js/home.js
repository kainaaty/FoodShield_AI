/* ==========================================================================
   FoodShield AI — Home Page Activity, Food Safety Insights & History Tabs
   ========================================================================== */

const Home = (() => {
  let activeTab = "scans"; // "scans" or "comparisons"
  let weeklyChart = null;

  function switchTab(tab, btn) {
    activeTab = tab;
    document.querySelectorAll("#home-history-tabs .subtab").forEach((el) => {
      el.classList.toggle("active", el === btn);
    });
    renderHistoryTab(FoodShieldStore.getState());
  }

  function _riskBadgeInfo(scan) {
    const rat = scan.rating || {};
    if (rat.stars === null || rat.stars === undefined) {
      return { text: "Incomplete", cls: "risk-badge-neutral" };
    }
    const stars = Number(rat.stars);
    if (stars >= 3.5) return { text: "Safe / Good", cls: "risk-badge-safe" };
    if (stars >= 2.5) return { text: "Moderate", cls: "risk-badge-mod" };
    return { text: "High Risk", cls: "risk-badge-high" };
  }

  function render(storeState) {
    const st = storeState || FoodShieldStore.getState();
    renderActivity(st);
    renderFoodSafetyInsights(st);
    renderHistoryTab(st);
  }

  function renderActivity(st) {
    const scans = st.scans || [];
    const comparisons = st.comparisons || [];

    const totalEl = document.getElementById("home-stat-scans");
    const avgEl = document.getElementById("home-stat-avg");
    const compEl = document.getElementById("home-stat-comparisons");
    if (!totalEl || !avgEl || !compEl) return;

    totalEl.textContent = String(scans.length);
    compEl.textContent = String(comparisons.length);

    const rated = scans
      .map((s) => (s.rating ? s.rating.stars : null))
      .filter((v) => v !== null && v !== undefined && !isNaN(Number(v)))
      .map(Number);

    if (rated.length === 0) {
      avgEl.textContent = "-";
    } else {
      const avg = rated.reduce((a, b) => a + b, 0) / rated.length;
      avgEl.textContent = `${avg.toFixed(1)}★`;
    }
  }

  function renderFoodSafetyInsights(st) {
    const box = document.getElementById("home-insights-container");
    if (!box) return;

    if (st.loading && !st.loadedOnce) {
      box.innerHTML = '<div class="empty-mini-card">Loading food safety insights...</div>';
      return;
    }

    const scans = st.scans || [];
    if (!scans.length) {
      const tipsHtml = FOODSHIELD_CONSTANTS.GENERAL_FOOD_TIPS.map((t) => `<li>${App.escapeHtml(t)}</li>`).join("");
      box.innerHTML = `
        <div class="card-panel home-insights-empty">
          <p class="insights-empty-lead">Scan products to unlock personalised ingredient, allergen, and safety trends.</p>
          <button type="button" class="btn-primary-pill" style="margin:8px 0 12px;" onclick="App.navigate('scan')">
            Scan your first product
          </button>
          <div class="panel-title-sm" style="margin-bottom:6px;">Quick Food Safety Tips</div>
          <ul class="bullet-list">${tipsHtml}</ul>
        </div>
      `;
      return;
    }

    const ratedScans = scans.filter((s) => s.rating && s.rating.stars !== null && s.rating.stars !== undefined);
    const safeCount = ratedScans.filter((s) => Number(s.rating.stars) >= 3.5).length;
    const riskyCount = ratedScans.length - safeCount;
    const safePct = ratedScans.length ? Math.round((safeCount / ratedScans.length) * 100) : 0;
    const riskyPct = ratedScans.length ? 100 - safePct : 0;

    let safest = null;
    let riskiest = null;
    if (ratedScans.length) {
      const sorted = [...ratedScans].sort((a, b) => Number(b.rating.stars) - Number(a.rating.stars));
      safest = sorted[0];
      riskiest = sorted[sorted.length - 1];
    }

    // Count risky ingredients, additives, and allergens across all scans
    const riskyIngMap = {};
    const addAllergenMap = {};
    scans.forEach((s) => {
      const ana = s.analysis || {};
      const ext = s.extracted || {};
      const levels = ana.levels || {};
      if (levels.sugar === "high") riskyIngMap["High Sugar"] = (riskyIngMap["High Sugar"] || 0) + 1;
      if (levels.sodium === "high") riskyIngMap["High Sodium"] = (riskyIngMap["High Sodium"] || 0) + 1;
      if (levels.saturated_fat === "high") riskyIngMap["High Saturated Fat"] = (riskyIngMap["High Saturated Fat"] || 0) + 1;
      const ingText = (ext.ingredients || "").toLowerCase();
      if (/palm\s*oil|palmolein/.test(ingText)) riskyIngMap["Palm Oil"] = (riskyIngMap["Palm Oil"] || 0) + 1;
      if (/maida|refined\s+wheat/.test(ingText)) riskyIngMap["Refined Flour (Maida)"] = (riskyIngMap["Refined Flour (Maida)"] || 0) + 1;

      (ext.additives || []).forEach((a) => {
        const clean = String(a).split(":")[0].trim();
        addAllergenMap[clean] = (addAllergenMap[clean] || 0) + 1;
      });
      (ext.allergens || []).forEach((al) => {
        addAllergenMap[`Allergen: ${al}`] = (addAllergenMap[`Allergen: ${al}`] || 0) + 1;
      });
    });

    const topRisky = Object.entries(riskyIngMap)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 4);
    const topAddAll = Object.entries(addAllergenMap)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 4);

    const riskyHtml = topRisky.length
      ? topRisky.map(([k, v]) => `<span class="tag-pill warn">${App.escapeHtml(k)} (${v})</span>`).join("")
      : '<span class="tag-pill">No high-risk nutrients flagged yet</span>';

    const addAllHtml = topAddAll.length
      ? topAddAll.map(([k, v]) => `<span class="tag-pill danger">${App.escapeHtml(k)} (${v})</span>`).join("")
      : '<span class="tag-pill">None detected across scans</span>';

    box.innerHTML = `
      <div class="card-panel home-insights-card">
        <div class="insights-split-row">
          <div class="insights-split-head">
            <span>Safe Profile: <strong>${safePct}%</strong> (${safeCount})</span>
            <span>Risky / Moderate: <strong>${riskyPct}%</strong> (${riskyCount})</span>
          </div>
          <div class="safe-risky-bar">
            <div class="safe-fill" style="width:${safePct}%"></div>
            <div class="risky-fill" style="width:${riskyPct}%"></div>
          </div>
        </div>

        ${
          safest
            ? `<div class="safest-riskiest-grid">
                 <div class="sr-pill safe" onclick="App.openScanById(${safest.id})">
                   <small>Safest Scanned</small>
                   <strong>${App.escapeHtml(safest.product_name)}</strong>
                   <span>★ ${Number(safest.rating.stars).toFixed(1)}/5</span>
                 </div>
                 <div class="sr-pill risky" onclick="App.openScanById(${riskiest.id})">
                   <small>Riskiest Scanned</small>
                   <strong>${App.escapeHtml(riskiest.product_name)}</strong>
                   <span>★ ${Number(riskiest.rating.stars).toFixed(1)}/5</span>
                 </div>
               </div>`
            : ""
        }

        <div class="insight-sub-group">
          <div class="panel-title-sm" style="margin-bottom:5px;">Most Common Risky Factors</div>
          <div class="tag-row">${riskyHtml}</div>
        </div>

        <div class="insight-sub-group">
          <div class="panel-title-sm" style="margin-bottom:5px;">Top Additives &amp; Allergens</div>
          <div class="tag-row">${addAllHtml}</div>
        </div>

        <div class="insight-sub-group">
          <div class="panel-title-sm" style="margin-bottom:6px;">Recent Safety Score Trend</div>
          <canvas id="home-weekly-trend-chart" height="125"></canvas>
        </div>
      </div>
    `;

    _renderTrendMiniChart(scans);
  }

  function _renderTrendMiniChart(scans) {
    const canvas = document.getElementById("home-weekly-trend-chart");
    if (!canvas || !window.Chart) return;
    if (weeklyChart) weeklyChart.destroy();

    const recent = [...scans].slice(0, 7).reverse();
    const labels = recent.map((s) => (s.product_name || "Scan").slice(0, 10));
    const scores = recent.map((s) => (s.rating && s.rating.stars !== null ? Number(s.rating.stars) : 0));

    weeklyChart = new Chart(canvas, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Star Rating (/5)",
            data: scores,
            backgroundColor: scores.map((v) => (v >= 3.5 ? "#169b47" : v >= 2.5 ? "#e39b12" : "#dc2626")),
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { font: { size: 10 } } },
          y: { min: 0, max: 5, ticks: { stepSize: 1, font: { size: 10 } } },
        },
      },
    });
  }

  function renderHistoryTab(st) {
    const container = document.getElementById("home-recent-scans");
    if (!container) return;

    if (st.loading && !st.loadedOnce) {
      container.innerHTML = '<div class="empty-mini-card">Loading activity...</div>';
      return;
    }

    if (st.error) {
      container.innerHTML = `
        <div class="empty-mini-card">
          <span>${App.escapeHtml(st.error)}</span>
          <div style="margin-top:8px;">
            <button type="button" class="btn-outline-sm" onclick="FoodShieldStore.refresh()">Retry</button>
          </div>
        </div>
      `;
      return;
    }

    if (activeTab === "scans") {
      const scans = (st.scans || []).slice(0, 5);
      if (!scans.length) {
        container.innerHTML = `
          <div class="empty-mini-card">
            <span>No scanned packets yet. Tap <strong>Scan Product</strong> to analyse your first food label.</span>
          </div>
        `;
        return;
      }

      container.innerHTML = scans
        .map((s) => {
          const thumb = s.image_paths && s.image_paths[0] ? s.image_paths[0].url : "/static/img/hero_basket.png";
          const stars = s.rating && s.rating.stars !== null ? `★ ${Number(s.rating.stars).toFixed(1)}/5` : "Incomplete";
          const badge = _riskBadgeInfo(s);
          const dateStr = (s.created_at || "").slice(0, 10);
          return `
            <div class="scan-mini-row" onclick="App.openScanById(${s.id})">
              <img src="${App.escapeHtml(thumb)}" alt="" class="scan-mini-thumb" />
              <div class="scan-mini-info">
                <h4>${App.escapeHtml(s.product_name)}</h4>
                <p>${App.escapeHtml(s.brand || "Packaged Food")} • ${App.escapeHtml(dateStr)}</p>
              </div>
              <div class="home-scan-right">
                <span class="star-pill-sm">${stars}</span>
                <span class="risk-tag-xs ${badge.cls}">${badge.text}</span>
              </div>
            </div>
          `;
        })
        .join("");
    } else {
      const comps = (st.comparisons || []).slice(0, 5);
      if (!comps.length) {
        container.innerHTML = `
          <div class="empty-mini-card">
            <span>No product comparisons saved yet.</span>
            <div style="margin-top:8px;">
              <button type="button" class="btn-outline-sm" onclick="App.navigate('compare')">Compare Products</button>
            </div>
          </div>
        `;
        return;
      }

      container.innerHTML = comps
        .map((c) => {
          const sum = c.summary || {};
          const best = sum.better_overall_profile;
          const winnerText = best && best.product_name ? `Winner: ${best.product_name}` : "Side-by-side saved";
          const dateStr = (c.created_at || "").slice(0, 10);
          return `
            <div class="scan-mini-row" onclick="App.navigate('compare')">
              <div class="compare-vs-badge">VS</div>
              <div class="scan-mini-info">
                <h4>${App.escapeHtml(c.title)}</h4>
                <p>${App.escapeHtml(winnerText)} • ${App.escapeHtml(dateStr)}</p>
              </div>
              <span class="star-pill-sm">${best && best.stars ? `★ ${Number(best.stars).toFixed(1)}` : "View"}</span>
            </div>
          `;
        })
        .join("");
    }
  }

  function init() {
    FoodShieldStore.subscribe((st) => {
      render(st);
    });
  }

  return {
    init,
    switchTab,
    render,
  };
})();
