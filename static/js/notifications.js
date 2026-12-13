/* ==========================================================================
   FoodShield AI — Home Notifications, Hydration Reminders & Unsafe Scan Alerts
   ========================================================================== */

const Notifications = (() => {
  const STORAGE_KEY = "foodshield_home_notifications_v1";
  let reminderTimer = null;
  let settingsOpen = false;

  function _todayStr() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function _defaultState() {
    return {
      date: _todayStr(),
      glasses: 0,
      goalGlasses: 8, // 8 glasses ~ 2.5 L
      intervalHours: 2,
      remindersEnabled: true,
      browserNotifications: false,
      lastReminderAt: 0,
      alerts: [],
      seenScanIds: [],
      dismissedScanIds: [],
    };
  }

  function _loadState() {
    const today = _todayStr();
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed.date !== today) {
          // Reset water count at midnight while preserving settings & existing unread alerts
          return {
            ..._defaultState(),
            ...parsed,
            date: today,
            glasses: 0,
            lastReminderAt: 0,
          };
        }
        return { ..._defaultState(), ...parsed };
      }
    } catch (_e) {}
    return _defaultState();
  }

  function _saveState(st) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(st));
    } catch (_e) {}
  }

  function getDailyMotivation() {
    const msgs = FOODSHIELD_CONSTANTS.MOTIVATIONAL_MESSAGES;
    const d = new Date();
    const dayOfYear = Math.floor((d - new Date(d.getFullYear(), 0, 0)) / 86400000);
    return msgs[dayOfYear % msgs.length];
  }

  function _isWithinActiveWindow(date = new Date()) {
    const hr = date.getHours();
    return hr >= 8 && hr < 22; // 8 AM to 10 PM
  }

  function _syncUnsafeScanAlerts(scans) {
    const st = _loadState();
    let changed = false;
    (scans || []).forEach((s) => {
      if (st.seenScanIds.includes(s.id) || st.dismissedScanIds.includes(s.id)) return;
      const rat = s.rating || {};
      const ana = s.analysis || {};
      const sev = (ana.primary_alert && ana.primary_alert.severity) || "";
      const risks = (ana.health_risks && ana.health_risks.risks) || [];
      const hasHighRisk =
        sev === "high" ||
        (rat.stars !== null && rat.stars !== undefined && Number(rat.stars) <= 2.5) ||
        risks.some((r) => String(r.risk_level || "").toLowerCase().includes("high"));

      if (hasHighRisk) {
        st.seenScanIds.push(s.id);
        st.alerts.unshift({
          id: `scan_${s.id}`,
          scanId: s.id,
          type: "unsafe_scan",
          title: `High-Risk Alert: ${s.product_name}`,
          message:
            (ana.primary_alert && `${ana.primary_alert.title} — ${ana.primary_alert.message}`) ||
            "High nutritional or ingredient concern detected in this scan.",
          time: s.created_at || new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          read: false,
        });
        changed = true;
      }
    });
    if (changed) {
      st.alerts = st.alerts.slice(0, 25);
      _saveState(st);
    }
    return st;
  }

  function updateBadge() {
    const st = _loadState();
    const unread = (st.alerts || []).filter((a) => !a.read).length;
    const badge = document.getElementById("home-notif-badge");
    if (!badge) return;
    if (unread > 0) {
      badge.textContent = unread > 9 ? "9+" : String(unread);
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }
  }

  function _pushInAppReminder(title, message) {
    const st = _loadState();
    st.alerts.unshift({
      id: `rem_${Date.now()}`,
      type: "hydration",
      title,
      message,
      time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      read: false,
    });
    st.alerts = st.alerts.slice(0, 25);
    st.lastReminderAt = Date.now();
    _saveState(st);
    updateBadge();
    renderPanelBody();
    App.toast(`${title}: ${message}`);

    if (st.browserNotifications && "Notification" in window && Notification.permission === "granted") {
      try {
        new Notification(`FoodShield AI — ${title}`, { body: message });
      } catch (_e) {}
    }
  }

  function _checkScheduledReminder() {
    const st = _loadState();
    if (!st.remindersEnabled) return;
    if (st.glasses >= st.goalGlasses) return;
    if (!_isWithinActiveWindow()) return;

    const intervalMs = Math.max(0.5, Number(st.intervalHours || 2)) * 3600000;
    if (!st.lastReminderAt || Date.now() - st.lastReminderAt >= intervalMs) {
      const msg = `${getDailyMotivation()} (${st.glasses} / ${st.goalGlasses} glasses done today)`;
      _pushInAppReminder("Hydration Reminder", msg);
    }
  }

  function startScheduler() {
    if (reminderTimer) clearInterval(reminderTimer);
    reminderTimer = setInterval(_checkScheduledReminder, 60000);
  }

  function addGlass() {
    const st = _loadState();
    st.glasses = Math.min(30, (Number(st.glasses) || 0) + 1);
    _saveState(st);
    renderPanelBody();
    updateBadge();
    App.toast(`Water logged: ${st.glasses} / ${st.goalGlasses} glasses!`);
  }

  function markAllRead() {
    const st = _loadState();
    st.alerts = (st.alerts || []).map((a) => ({ ...a, read: true }));
    _saveState(st);
    updateBadge();
    renderPanelBody();
  }

  function clearAlerts() {
    const st = _loadState();
    st.alerts.forEach((a) => {
      if (a.scanId && !st.dismissedScanIds.includes(a.scanId)) {
        st.dismissedScanIds.push(a.scanId);
      }
    });
    st.alerts = [];
    _saveState(st);
    updateBadge();
    renderPanelBody();
  }

  function toggleSettings() {
    settingsOpen = !settingsOpen;
    renderPanelBody();
  }

  async function saveSettings(event) {
    event.preventDefault();
    const st = _loadState();
    const goal = parseInt(document.getElementById("notif-goal-glasses").value, 10);
    const interval = parseFloat(document.getElementById("notif-interval-hrs").value);
    const enabled = Boolean(document.getElementById("notif-enabled-chk").checked);
    const browserPref = Boolean(document.getElementById("notif-browser-chk").checked);

    if (goal >= 1 && goal <= 24) st.goalGlasses = goal;
    if (interval >= 0.5 && interval <= 12) st.intervalHours = interval;
    st.remindersEnabled = enabled;
    st.browserNotifications = browserPref;

    if (browserPref && "Notification" in window && Notification.permission === "default") {
      try {
        const perm = await Notification.requestPermission();
        if (perm !== "granted") {
          App.toast("Browser notification permission declined; using in-app notifications.", true);
        }
      } catch (_e) {}
    }

    _saveState(st);
    settingsOpen = false;
    startScheduler();
    renderPanelBody();
    App.toast("Hydration reminder settings saved.");
  }

  function sendTestHydrationAlert() {
    const st = _loadState();
    _pushInAppReminder(
      "Hydration Reminder",
      `${getDailyMotivation()} Drink 1 glass now (${st.glasses} / ${st.goalGlasses} glasses today).`
    );
  }

  function renderPanelBody() {
    const body = document.getElementById("alerts-modal-body");
    if (!body) return;
    const st = _loadState();
    const pct = Math.min(100, Math.round((st.glasses / Math.max(1, st.goalGlasses)) * 100));
    const litresGoal = (st.goalGlasses * 0.3125).toFixed(1); // 8 glasses ~ 2.5 L
    const motivation = getDailyMotivation();

    const userBar = App.state.user
      ? `<div class="notif-account-strip">
           <span>Signed in as <strong>${App.escapeHtml(App.state.user.full_name)}</strong></span>
           <div style="display:flex;gap:6px;">
             <button type="button" class="btn-outline-sm" onclick="Notifications.close(); App.navigate('dashboard')">Dashboard</button>
             <button type="button" class="btn-outline-sm" onclick="Notifications.close(); App.logout()">Logout</button>
           </div>
         </div>`
      : `<div class="notif-account-strip">
           <span>Guest session</span>
           <button type="button" class="btn-outline-sm" onclick="Notifications.close(); App.navigate('auth')">Login / Sign Up</button>
         </div>`;

    const settingsHtml = settingsOpen
      ? `<form class="notif-settings-form" onsubmit="Notifications.saveSettings(event)">
           <div class="form-grid-2">
             <div class="form-group" style="margin-bottom:6px;">
               <label for="notif-goal-glasses">Daily Goal (glasses)</label>
               <input type="number" id="notif-goal-glasses" min="1" max="24" value="${st.goalGlasses}" />
             </div>
             <div class="form-group" style="margin-bottom:6px;">
               <label for="notif-interval-hrs">Interval (hours)</label>
               <input type="number" id="notif-interval-hrs" min="0.5" max="12" step="0.5" value="${st.intervalHours}" />
             </div>
           </div>
           <label class="notif-chk-row">
             <input type="checkbox" id="notif-enabled-chk" ${st.remindersEnabled ? "checked" : ""} />
             <span>Enable reminders (8 AM – 10 PM)</span>
           </label>
           <label class="notif-chk-row">
             <input type="checkbox" id="notif-browser-chk" ${st.browserNotifications ? "checked" : ""} />
             <span>Browser Notification alerts</span>
           </label>
           <div style="display:flex;gap:6px;margin-top:8px;">
             <button type="submit" class="btn-green-sm" style="flex:1;">Save Settings</button>
             <button type="button" class="btn-outline-sm" onclick="Notifications.sendTestHydrationAlert()">Test Reminder</button>
           </div>
         </form>`
      : "";

    const alertsHtml = (st.alerts || []).length
      ? st.alerts
          .map(
            (a) => `
          <div class="notif-alert-item ${a.read ? "read" : "unread"} ${a.type === "unsafe_scan" ? "unsafe" : ""}"
               onclick="${a.scanId ? `Notifications.close(); App.openScanById(${a.scanId})` : ""}">
            <div class="notif-alert-head">
              <strong>${App.escapeHtml(a.title)}</strong>
              <span>${App.escapeHtml(a.time || "")}</span>
            </div>
            <p>${App.escapeHtml(a.message)}</p>
          </div>
        `
          )
          .join("")
      : `<div class="empty-mini-card">No unread alerts. Scan products or log water to see updates here.</div>`;

    body.innerHTML = `
      ${userBar}

      <div class="notif-motivation-box">
        <span class="quote-kicker">Daily Health Boost</span>
        <p>"${App.escapeHtml(motivation)}"</p>
      </div>

      <div class="notif-hydration-box">
        <div class="notif-hyd-head">
          <div>
            <strong>Hydration Tracker</strong>
            <small>${st.glasses} / ${st.goalGlasses} glasses (~${litresGoal} L goal)</small>
          </div>
          <button type="button" class="btn-green-sm" onclick="Notifications.addGlass()">+1 Glass</button>
        </div>
        <div class="hydration-progress-track">
          <div class="hydration-progress-fill" style="width: ${pct}%;"></div>
        </div>
      </div>

      <div class="notif-toolbar">
        <button type="button" class="btn-outline-sm" onclick="Notifications.markAllRead()">Mark all as read</button>
        <button type="button" class="btn-outline-sm" onclick="Notifications.clearAlerts()">Clear</button>
        <button type="button" class="btn-outline-sm" onclick="Notifications.toggleSettings()">Settings</button>
      </div>

      ${settingsHtml}

      <div class="notif-alerts-list">${alertsHtml}</div>
    `;
  }

  function toggle() {
    const modal = document.getElementById("alerts-modal");
    if (!modal) return;
    const opening = modal.classList.contains("hidden");
    if (opening) {
      const storeState = FoodShieldStore.getState();
      _syncUnsafeScanAlerts(storeState.scans);
      renderPanelBody();
      updateBadge();
    }
    modal.classList.toggle("hidden");
  }

  function close() {
    const modal = document.getElementById("alerts-modal");
    if (modal) modal.classList.add("hidden");
  }

  function init() {
    FoodShieldStore.subscribe((st) => {
      _syncUnsafeScanAlerts(st.scans);
      updateBadge();
    });
    updateBadge();
    startScheduler();
  }

  return {
    init,
    toggle,
    close,
    addGlass,
    markAllRead,
    clearAlerts,
    toggleSettings,
    saveSettings,
    sendTestHydrationAlert,
    getDailyMotivation,
    updateBadge,
  };
})();
