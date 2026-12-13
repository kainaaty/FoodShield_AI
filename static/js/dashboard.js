/* ==========================================================================
   FoodShield AI — User Dashboard, Wellness Trackers & Admin Analytics
   ========================================================================== */

const Dashboard = (() => {
  let adminProdCatChart = null;
  let cachedData = null;
  let activeSubtab = "scans";
  let reminderTimers = [];

  const MOTIVATIONAL_QUOTES = [
    "Your health is your greatest wealth.",
    "Small healthy choices create a healthier future.",
    "Take care of your body. It is the only place you have to live.",
    "Every healthy choice is an investment in yourself.",
    "Nourish your body with clean, mindful food every day.",
    "Consistency in small daily habits builds lifelong vitality.",
    "Read what is inside your food — knowledge empowers better health.",
    "Hydration, whole foods, and movement are your daily superpowers.",
    "Good nutrition is not restriction; it is daily self-respect.",
    "Strong habits today shape an energetic tomorrow.",
  ];

  const DAILY_HABITS = [
    { key: "water", title: "Drink sufficient water", desc: "Sip water steadily across the day to stay hydrated.", icon: "droplet" },
    { key: "fruits", title: "Eat fresh fruits", desc: "Enjoy whole seasonal fruits for natural vitamins and antioxidants.", icon: "apple" },
    { key: "vegetables", title: "Include vegetables in daily meals", desc: "Add colourful vegetables to lunch and dinner for micronutrients.", icon: "leaf" },
    { key: "protein", title: "Include protein-rich foods", desc: "Support muscle and satiety with dals, eggs, dairy, nuts, or legumes.", icon: "bolt" },
    { key: "fibre", title: "Include fibre-rich foods", desc: "Choose whole grains, seeds, oats, and vegetables for smooth digestion.", icon: "grain" },
    { key: "limit_sugar", title: "Avoid excessive sugar", desc: "Check food labels and limit sugary drinks and sweet snacks.", icon: "shield" },
    { key: "limit_salt", title: "Reduce excessive salt intake", desc: "Balance salty packaged snacks with fresh home-cooked meals.", icon: "shield" },
    { key: "balanced_meals", title: "Maintain balanced meals", desc: "Combine complex carbs, protein, healthy fats, and produce.", icon: "scale" },
    { key: "sleep", title: "Get adequate sleep", desc: "Aim for 7–8 hours of restful sleep to support daily recovery.", icon: "moon" },
    { key: "active", title: "Stay physically active", desc: "Include walking, stretching, or light exercise in your routine.", icon: "heart" },
  ];

  let wellnessState = {
    date: _todayStr(),
    hydration: { log_date: _todayStr(), target_ml: 2000, consumed_ml: 0 },
    hydration_history: [],
    completed_habits: [],
    reminders: {
      water_enabled: true,
      water_interval_min: 60,
      produce_enabled: true,
      produce_interval_min: 180,
      habits_enabled: true,
      habits_interval_min: 120,
      browser_notifications: false,
    },
  };

  function _todayStr() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function _guestStorageKey() {
    return "foodshield_guest_wellness_v1";
  }

  function _loadGuestWellness() {
    const today = _todayStr();
    try {
      const raw = localStorage.getItem(_guestStorageKey());
      if (raw) {
        const parsed = JSON.parse(raw);
        const hist = Array.isArray(parsed.hydration_history) ? parsed.hydration_history : [];
        let targetMl = (parsed.hydration && parsed.hydration.target_ml) || 2000;
        let consumedMl = 0;
        let completedHabits = [];

        if (parsed.date === today) {
          consumedMl = (parsed.hydration && parsed.hydration.consumed_ml) || 0;
          completedHabits = Array.isArray(parsed.completed_habits) ? parsed.completed_habits : [];
        } else if (parsed.date && parsed.hydration) {
          // Archive previous day's record without deleting history and reset today's progress
          const prevDate = parsed.date;
          if (!hist.some((h) => h.log_date === prevDate)) {
            hist.unshift({
              log_date: prevDate,
              target_ml: targetMl,
              consumed_ml: parsed.hydration.consumed_ml || 0,
            });
          }
        }

        wellnessState = {
          date: today,
          hydration: { log_date: today, target_ml: targetMl, consumed_ml: consumedMl },
          hydration_history: hist.slice(0, 14),
          completed_habits: completedHabits,
          reminders: { ...wellnessState.reminders, ...(parsed.reminders || {}) },
        };
        _saveGuestWellness();
        return;
      }
    } catch (_e) {}
    wellnessState.date = today;
    wellnessState.hydration = { log_date: today, target_ml: 2000, consumed_ml: 0 };
    _saveGuestWellness();
  }

  function _saveGuestWellness() {
    try {
      const today = _todayStr();
      const hist = (wellnessState.hydration_history || []).filter((h) => h.log_date !== today);
      hist.unshift({
        log_date: today,
        target_ml: wellnessState.hydration.target_ml,
        consumed_ml: wellnessState.hydration.consumed_ml,
      });
      wellnessState.hydration_history = hist.slice(0, 14);
      localStorage.setItem(_guestStorageKey(), JSON.stringify(wellnessState));
    } catch (_e) {}
  }

  function _rotateQuote() {
    const el = document.getElementById("dash-motivational-quote");
    if (!el) return;
    let idx = 0;
    try {
      const prev = parseInt(localStorage.getItem("foodshield_quote_idx") || "-1", 10);
      idx = isNaN(prev) ? 0 : (prev + 1) % MOTIVATIONAL_QUOTES.length;
      localStorage.setItem("foodshield_quote_idx", String(idx));
    } catch (_e) {}
    el.textContent = `"${MOTIVATIONAL_QUOTES[idx]}"`;
  }

  function handleAuthButton() {
    if (App.state.user) {
      App.toggleAlertsModal();
    } else {
      App.navigate("auth");
    }
  }

  async function load() {
    _rotateQuote();
    const welcomeEl = document.getElementById("dash-welcome-name");
    const guestBanner = document.getElementById("dash-guest-notice");

    if (!App.state.user) {
      welcomeEl.textContent = "Welcome, Guest!";
      guestBanner.classList.remove("hidden");
      const currentSt = typeof FoodShieldStore !== "undefined" ? FoodShieldStore.getState() : { scans: App.state.scansCache || [], comparisons: [] };
      const applyGuestStats = (st) => {
        const scansList = st.scans || [];
        const compsList = st.comparisons || [];
        document.getElementById("stat-scans-count").textContent = String(scansList.length);
        document.getElementById("stat-comparisons-count").textContent = String(compsList.length);
        cachedData = {
          recent_scans: scansList,
          recent_comparisons: compsList,
        };
        renderSubtab(activeSubtab);
      };
      _loadGuestWellness();
      renderWellnessUI();
      applyGuestStats(currentSt);
      if (typeof FoodShieldStore !== "undefined") {
        const freshSt = await FoodShieldStore.refresh(!currentSt.loadedOnce);
        applyGuestStats(freshSt);
      }
      return;
    }

    guestBanner.classList.add("hidden");
    try {
      const [data, well] = await Promise.all([
        App.apiFetch("/api/dashboard"),
        App.apiFetch("/api/dashboard/wellness"),
      ]);
      cachedData = data;
      const firstName = (data.user.full_name || "User").split(" ")[0];
      welcomeEl.textContent = `Welcome, ${firstName}!`;
      document.getElementById("stat-scans-count").textContent = String(data.stats.scans_count);
      document.getElementById("stat-comparisons-count").textContent = String(data.stats.comparisons_count);

      wellnessState = well;
      renderWellnessUI();
      renderSubtab(activeSubtab);
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  function renderWellnessUI() {
    renderHydration();
    renderHabits();
    renderReminders();
    scheduleReminders();
  }

  function renderHydration() {
    const h = wellnessState.hydration || { target_ml: 2000, consumed_ml: 0, log_date: _todayStr() };
    const target = Math.max(250, Number(h.target_ml) || 2000);
    const consumed = Math.max(0, Number(h.consumed_ml) || 0);
    const remaining = Math.max(0, target - consumed);
    const pct = Math.min(100, Math.round((consumed / target) * 100));

    const dateBadge = document.getElementById("hydration-date-badge");
    if (dateBadge) dateBadge.textContent = h.log_date || _todayStr();

    document.getElementById("hydration-consumed-text").textContent = `${consumed} ml`;
    document.getElementById("hydration-goal-text").textContent = `${target} ml (${(target / 1000).toFixed(1)} L)`;
    document.getElementById("hydration-remaining-text").textContent = `${remaining} ml`;
    document.getElementById("hydration-progress-bar").style.width = `${pct}%`;
    document.getElementById("hydration-pct-label").textContent =
      remaining === 0 ? "100% — Daily goal reached!" : `${pct}% of daily goal`;
    document.getElementById("hydration-target-input").value = String(target);
  }

  async function _saveWellnessPatch(patch) {
    if (!App.state.user) {
      if (patch.hydration) {
        if (patch.hydration.target_ml !== undefined) wellnessState.hydration.target_ml = patch.hydration.target_ml;
        if (patch.hydration.add_ml !== undefined) {
          wellnessState.hydration.consumed_ml = (wellnessState.hydration.consumed_ml || 0) + patch.hydration.add_ml;
        }
      }
      if (patch.completed_habits !== undefined) {
        wellnessState.completed_habits = patch.completed_habits;
      }
      if (patch.reminders !== undefined) {
        wellnessState.reminders = { ...wellnessState.reminders, ...patch.reminders };
      }
      _saveGuestWellness();
      renderWellnessUI();
      return;
    }

    const updated = await App.apiFetch("/api/dashboard/wellness", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    });
    wellnessState = updated;
    renderWellnessUI();
  }

  async function addWater(presetMl = null) {
    const inp = document.getElementById("hydration-add-ml");
    const ml = presetMl !== null ? Number(presetMl) : Number(inp ? inp.value : 250);
    if (!ml || ml <= 0 || ml > 5000) {
      App.toast("Enter a valid water amount between 1 and 5000 ml.", true);
      return;
    }
    try {
      await _saveWellnessPatch({ hydration: { add_ml: Math.round(ml) } });
      App.toast(`Added ${Math.round(ml)} ml of water.`);
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function updateHydrationTarget() {
    const inp = document.getElementById("hydration-target-input");
    const target = Number(inp ? inp.value : 2000);
    if (!target || target < 250 || target > 10000) {
      App.toast("Goal must be between 250 ml and 10,000 ml.", true);
      return;
    }
    try {
      await _saveWellnessPatch({ hydration: { target_ml: Math.round(target) } });
      App.toast(`Daily hydration goal set to ${Math.round(target)} ml.`);
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  function _habitIconSvg(kind) {
    const map = {
      droplet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>',
      apple: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20.94c1.5 0 2.75 1.06 4 1.06 3 0 6-8 6-12.22A4.91 4.91 0 0 0 17 5c-2.22 0-4 1.44-5 2-1-.56-2.78-2-5-2a4.9 4.9 0 0 0-5 4.78C2 14 5 22 8 22c1.25 0 2.5-1.06 4-1.06z"/><path d="M10 2c1 .5 2 2 2 5"/></svg>',
      leaf: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10z"/></svg>',
      bolt: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
      grain: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v20"/><path d="M7 7c2 2 5 2 5 2s3 0 5-2"/><path d="M7 14c2 2 5 2 5 2s3 0 5-2"/></svg>',
      shield: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
      scale: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3v18"/><path d="M5 7h14"/><path d="M3 14l2-7 2 7a2 2 0 0 1-4 0z"/><path d="M17 14l2-7 2 7a2 2 0 0 1-4 0z"/></svg>',
      moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>',
      heart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/></svg>',
    };
    return map[kind] || map.leaf;
  }

  function renderHabits() {
    const listEl = document.getElementById("daily-habits-list");
    const badge = document.getElementById("habits-done-badge");
    if (!listEl) return;

    const doneSet = new Set(wellnessState.completed_habits || []);
    if (badge) badge.textContent = `${doneSet.size} / ${DAILY_HABITS.length}`;

    listEl.innerHTML = DAILY_HABITS.map((h) => {
      const checked = doneSet.has(h.key);
      return `
        <label class="habit-item ${checked ? "done" : ""}">
          <input type="checkbox" class="habit-check" ${checked ? "checked" : ""} onchange="Dashboard.toggleHabit('${h.key}', this.checked)" />
          <div class="habit-icon-box">${_habitIconSvg(h.icon)}</div>
          <div class="habit-text">
            <h4>${App.escapeHtml(h.title)}</h4>
            <p>${App.escapeHtml(h.desc)}</p>
          </div>
        </label>
      `;
    }).join("");
  }

  async function toggleHabit(key, isDone) {
    const current = new Set(wellnessState.completed_habits || []);
    if (isDone) current.add(key);
    else current.delete(key);
    try {
      await _saveWellnessPatch({ completed_habits: Array.from(current) });
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  function renderReminders() {
    const box = document.getElementById("daily-reminders-controls");
    if (!box) return;
    const r = wellnessState.reminders || {};
    const permText =
      "Notification" in window ? `Browser permission: ${Notification.permission}` : "In-app toast alerts active";

    const intervalOpts = (selected) =>
      [15, 30, 60, 90, 120, 180, 240]
        .map((m) => `<option value="${m}" ${Number(selected) === m ? "selected" : ""}>Every ${m >= 60 ? `${m / 60}h` : `${m}m`}</option>`)
        .join("");

    box.innerHTML = `
      <div class="reminder-row">
        <label class="reminder-label">
          <input type="checkbox" id="rem-water-en" ${r.water_enabled ? "checked" : ""} onchange="Dashboard.saveReminders()" />
          <span>Drinking water</span>
        </label>
        <select id="rem-water-int" onchange="Dashboard.saveReminders()">${intervalOpts(r.water_interval_min || 60)}</select>
      </div>
      <div class="reminder-row">
        <label class="reminder-label">
          <input type="checkbox" id="rem-produce-en" ${r.produce_enabled ? "checked" : ""} onchange="Dashboard.saveReminders()" />
          <span>Eating fruits &amp; vegetables</span>
        </label>
        <select id="rem-produce-int" onchange="Dashboard.saveReminders()">${intervalOpts(r.produce_interval_min || 180)}</select>
      </div>
      <div class="reminder-row">
        <label class="reminder-label">
          <input type="checkbox" id="rem-habits-en" ${r.habits_enabled ? "checked" : ""} onchange="Dashboard.saveReminders()" />
          <span>Healthy food habits</span>
        </label>
        <select id="rem-habits-int" onchange="Dashboard.saveReminders()">${intervalOpts(r.habits_interval_min || 120)}</select>
      </div>
      <div class="reminder-row">
        <label class="reminder-label">
          <input type="checkbox" id="rem-browser-notif" ${r.browser_notifications ? "checked" : ""} onchange="Dashboard.toggleBrowserNotifications(this.checked)" />
          <span>Browser desktop alerts</span>
        </label>
        <button type="button" class="btn-outline-sm" onclick="Dashboard.sendTestReminder()">Test Reminder</button>
      </div>
      <small class="coords-hint">${App.escapeHtml(permText)} • Reminders trigger while FoodShield AI is open.</small>
    `;
  }

  async function saveReminders() {
    const prefs = {
      water_enabled: Boolean(document.getElementById("rem-water-en")?.checked),
      water_interval_min: Number(document.getElementById("rem-water-int")?.value || 60),
      produce_enabled: Boolean(document.getElementById("rem-produce-en")?.checked),
      produce_interval_min: Number(document.getElementById("rem-produce-int")?.value || 180),
      habits_enabled: Boolean(document.getElementById("rem-habits-en")?.checked),
      habits_interval_min: Number(document.getElementById("rem-habits-int")?.value || 120),
      browser_notifications: Boolean(document.getElementById("rem-browser-notif")?.checked),
    };
    try {
      await _saveWellnessPatch({ reminders: prefs });
      App.toast("Reminder preferences saved.");
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function toggleBrowserNotifications(enabled) {
    if (enabled && "Notification" in window && Notification.permission === "default") {
      try {
        const perm = await Notification.requestPermission();
        if (perm !== "granted") {
          App.toast("Browser notification permission not granted; using in-app alerts.", true);
        }
      } catch (_e) {}
    }
    await saveReminders();
  }

  function _fireReminder(title, body) {
    App.toast(`${title}: ${body}`);
    const r = wellnessState.reminders || {};
    if (r.browser_notifications && "Notification" in window && Notification.permission === "granted") {
      try {
        new Notification(`FoodShield AI — ${title}`, { body });
      } catch (_e) {}
    }
  }

  function sendTestReminder() {
    _fireReminder("Hydration & Wellness Reminder", "Time for a glass of water and mindful healthy choices!");
  }

  function scheduleReminders() {
    reminderTimers.forEach((id) => clearInterval(id));
    reminderTimers = [];
    const r = wellnessState.reminders || {};

    if (r.water_enabled) {
      const ms = Math.max(1, Number(r.water_interval_min || 60)) * 60000;
      reminderTimers.push(
        setInterval(() => _fireReminder("Hydration Reminder", "Drink a glass of water toward your daily goal!"), ms)
      );
    }
    if (r.produce_enabled) {
      const ms = Math.max(1, Number(r.produce_interval_min || 180)) * 60000;
      reminderTimers.push(
        setInterval(() => _fireReminder("Fruits & Vegetables", "Remember to include fresh fruits or veggies today!"), ms)
      );
    }
    if (r.habits_enabled) {
      const ms = Math.max(1, Number(r.habits_interval_min || 120)) * 60000;
      reminderTimers.push(
        setInterval(() => _fireReminder("Healthy Habits Check-in", "Review your Daily Healthy Habits checklist."), ms)
      );
    }
  }

  function switchTab(tab, btn) {
    activeSubtab = tab;
    document.querySelectorAll(".dash-subtabs .subtab").forEach((el) => el.classList.remove("active"));
    if (btn) btn.classList.add("active");
    renderSubtab(tab);
  }

  function toggleFullActivity() {
    document.getElementById("dash-activity-lists").scrollIntoView({ behavior: "smooth" });
  }

  function renderSubtab(tab) {
    const box = document.getElementById("dash-tab-content");
    if (!box || !cachedData) return;

    if (tab === "scans") {
      const scans = cachedData.recent_scans || [];
      if (!scans.length) {
        box.innerHTML = '<div class="empty-mini-card">No scans recorded yet.</div>';
        return;
      }
      box.innerHTML = scans
        .map((s) => {
          const thumb = s.image_paths && s.image_paths[0] ? s.image_paths[0].url : "/static/img/hero_basket.png";
          const stars = s.rating && s.rating.stars !== null ? `★ ${Number(s.rating.stars).toFixed(1)}/5` : "Incomplete";
          return `
          <div class="scan-mini-row" style="margin-bottom:8px;" onclick="App.openScanById(${s.id})">
            <img src="${App.escapeHtml(thumb)}" alt="" class="scan-mini-thumb" />
            <div class="scan-mini-info">
              <h4>${App.escapeHtml(s.product_name)}</h4>
              <p>${App.escapeHtml(s.created_at || "")}</p>
            </div>
            <span class="star-pill-sm">${stars}</span>
          </div>
        `;
        })
        .join("");
    } else if (tab === "comparisons") {
      const comps = cachedData.recent_comparisons || [];
      if (!comps.length) {
        box.innerHTML = '<div class="empty-mini-card">No product comparisons saved yet.</div>';
        return;
      }
      box.innerHTML = comps
        .map(
          (c) => `
        <div class="admin-rep-card">
          <strong>${App.escapeHtml(c.title)}</strong>
          <div style="font-size:11.5px;color:#617168;margin-top:3px;">${App.escapeHtml((c.summary && c.summary.recommendation) || "")}</div>
        </div>
      `
        )
        .join("");
    }
  }

  async function loadAdminPanel() {
    const container = document.getElementById("admin-content");
    if (!App.state.user || App.state.user.role !== "admin") {
      container.innerHTML = `
        <div class="empty-state-card">
          <h3>Administrator Access Required</h3>
          <p>Log in with an authorized administrator account to inspect FoodShield scan analytics.</p>
          <button type="button" class="btn-primary-pill" onclick="App.navigate('auth')">Go to Login</button>
        </div>
      `;
      return;
    }

    try {
      const analytics = await App.apiFetch("/api/admin/analytics");
      const totals = analytics.totals || {};
      const topProds = Object.entries(analytics.frequently_scanned_products || {})
        .map(([k, v]) => `<li><strong>${App.escapeHtml(k)}:</strong> ${v} scan(s)</li>`)
        .join("") || "<li>No scans yet.</li>";

      container.innerHTML = `
        <div class="activity-stats-3" style="margin-bottom:14px;">
          <div class="stat-pill-card stat-blue"><div class="stat-num">${totals.total_scans ?? 0}</div><div class="stat-label">Total Scans</div></div>
          <div class="stat-pill-card stat-green"><div class="stat-num">${totals.total_comparisons ?? 0}</div><div class="stat-label">Comparisons</div></div>
          <div class="stat-pill-card stat-amber"><div class="stat-num">${totals.avg_star_rating ?? "-"}</div><div class="stat-label">Avg Rating</div></div>
        </div>

        <div class="card-panel" style="margin-bottom:12px;">
          <div class="panel-title-sm">Scanned Product-Category Trends (${totals.total_scans ?? 0} Scans)</div>
          <canvas id="admin-prodcat-chart" height="160"></canvas>
        </div>

        <div class="card-panel" style="margin-bottom:12px;">
          <div class="panel-title-sm">Frequently Scanned Products</div>
          <ul class="bullet-list">${topProds}</ul>
        </div>
      `;

      renderAdminCharts(analytics);
    } catch (err) {
      container.innerHTML = `<div class="empty-state-card"><h3>Error</h3><p>${App.escapeHtml(err.message)}</p></div>`;
    }
  }

  function renderAdminCharts(analytics) {
    if (!window.Chart) return;
    const prodCtx = document.getElementById("admin-prodcat-chart");
    const prodMap = analytics.product_category_trends || {};

    if (adminProdCatChart) adminProdCatChart.destroy();

    if (prodCtx) {
      const labels = Object.keys(prodMap);
      adminProdCatChart = new Chart(prodCtx, {
        type: "bar",
        data: {
          labels: labels.length ? labels : ["No Scans"],
          datasets: [
            {
              label: "Scans",
              data: labels.length ? Object.values(prodMap) : [0],
              backgroundColor: "#1aa74e",
              borderRadius: 6,
            },
          ],
        },
        options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } } },
      });
    }
  }

  return {
    handleAuthButton,
    load,
    addWater,
    updateHydrationTarget,
    toggleHabit,
    saveReminders,
    toggleBrowserNotifications,
    sendTestReminder,
    switchTab,
    toggleFullActivity,
    loadAdminPanel,
  };
})();
