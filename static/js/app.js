/* ==========================================================================
   FoodShield AI — Core App Router, Session Auth & Shared UI Helpers
   ========================================================================== */

const App = (() => {
  const state = {
    currentScreen: "home",
    historyStack: ["home"],
    user: null,
    authMode: "login", // "login" or "signup"
    latestScan: null,
    scansCache: [],
  };

  function toast(msg, isError = false) {
    const box = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast${isError ? " error" : ""}`;
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 3600);
  }

  function showLoading(message = "Processing...") {
    document.getElementById("loading-text").textContent = message;
    document.getElementById("loading-overlay").classList.remove("hidden");
  }

  function hideLoading() {
    document.getElementById("loading-overlay").classList.add("hidden");
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  async function apiFetch(url, options = {}) {
    const resp = await fetch(url, {
      credentials: "same-origin",
      ...options,
    });
    const contentType = resp.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await resp.json() : {};
    if (!resp.ok) {
      throw new Error(data.error || `Request failed (${resp.status})`);
    }
    return data;
  }

  function navigate(screenName, pushHistory = true) {
    const target = document.getElementById(`screen-${screenName}`);
    if (!target) return;

    document.querySelectorAll(".screen").forEach((s) => s.classList.remove("active"));
    target.classList.add("active");

    if (pushHistory && state.currentScreen !== screenName) {
      state.historyStack.push(screenName);
    }
    state.currentScreen = screenName;

    // Bottom navigation bar visibility & active tab
    const bottomNav = document.getElementById("bottom-nav");
    if (screenName === "auth") {
      bottomNav.classList.add("hidden");
    } else {
      bottomNav.classList.remove("hidden");
    }

    const navMap = {
      home: "home",
      dashboard: "home",
      admin: "home",
      scan: "scan",
      analysis: "scan",
      compare: "compare",
      ingredients: "ingredients",
      "health-risks": "health-risks",
    };
    const activeTab = navMap[screenName] || "home";
    document.querySelectorAll(".bottom-nav .nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.screen === activeTab);
    });
    document.querySelectorAll(".desktop-links button[data-top-nav]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.topNav === activeTab);
    });

    // Keep Compare Products width identical to all other application pages
    const shell = document.getElementById("app-shell");
    shell.classList.toggle("wide-mode", screenName === "admin");

    // Lifecycle hooks per screen
    if (screenName === "home") {
      loadHomeRecentScans();
    } else if (screenName === "compare") {
      Compare.loadAvailableScans();
    } else if (screenName === "ingredients") {
      Insights.renderIngredients();
    } else if (screenName === "health-risks") {
      Insights.renderHealthRisks();
    } else if (screenName === "dashboard") {
      Dashboard.load();
    } else if (screenName === "admin") {
      Dashboard.loadAdminPanel();
    }

    // Stop live camera when leaving scanner
    if (screenName !== "scan" && typeof Scanner !== "undefined") {
      Scanner.stopCamera();
    }
    // Close Alexva drawer when leaving Dashboard
    if (screenName !== "dashboard" && typeof Alexva !== "undefined") {
      Alexva.close();
    }
  }

  function goBack() {
    if (state.historyStack.length > 1) {
      state.historyStack.pop();
      const prev = state.historyStack[state.historyStack.length - 1];
      navigate(prev, false);
    } else {
      navigate("home", false);
    }
  }

  async function checkSession() {
    try {
      const data = await apiFetch("/api/auth/me");
      state.user = data.authenticated ? data.user : null;
    } catch (_e) {
      state.user = null;
    }
    updateAuthUI();
  }

  function updateAuthUI() {
    const user = state.user;
    const dashAdminBtn = document.getElementById("dash-admin-btn");
    const avatarSpan = document.getElementById("dash-avatar-initials");

    if (user) {
      const isAdmin = user.role === "admin";
      if (dashAdminBtn) dashAdminBtn.classList.toggle("hidden", !isAdmin);
      if (avatarSpan) avatarSpan.textContent = (user.full_name || "U").trim().charAt(0).toUpperCase();
    } else {
      if (dashAdminBtn) dashAdminBtn.classList.add("hidden");
      if (avatarSpan) avatarSpan.textContent = "?";
    }
  }

  function toggleAuthMode() {
    state.authMode = state.authMode === "login" ? "signup" : "login";
    const isSignup = state.authMode === "signup";
    document.getElementById("auth-name-group").classList.toggle("hidden", !isSignup);
    document.getElementById("auth-fullname").required = isSignup;
    document.getElementById("auth-heading").textContent = isSignup ? "Create Account" : "Welcome Back!";
    document.getElementById("auth-subheading").textContent = isSignup
      ? "Join FoodShield AI to save scans & product comparisons"
      : "Sign in to continue your journey";
    document.getElementById("auth-submit-btn").textContent = isSignup ? "Sign Up" : "Login";
    document.getElementById("auth-switch-prompt").textContent = isSignup
      ? "Already have an account?"
      : "Don't have an account?";
    document.getElementById("auth-switch-btn").textContent = isSignup ? "Login" : "Sign Up";
    document.getElementById("auth-error-msg").classList.add("hidden");
  }

  function togglePasswordVisibility() {
    const inp = document.getElementById("auth-password");
    inp.type = inp.type === "password" ? "text" : "password";
  }

  async function submitAuth(event) {
    event.preventDefault();
    const errBox = document.getElementById("auth-error-msg");
    errBox.classList.add("hidden");

    const email = document.getElementById("auth-email").value.trim();
    const password = document.getElementById("auth-password").value;
    const fullName = document.getElementById("auth-fullname").value.trim();

    try {
      const endpoint = state.authMode === "signup" ? "/api/auth/signup" : "/api/auth/login";
      const body = state.authMode === "signup" ? { full_name: fullName, email, password } : { email, password };
      const data = await apiFetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      state.user = data.user;
      updateAuthUI();
      toast(data.message || "Welcome!");
      document.getElementById("auth-password").value = "";
      navigate("dashboard");
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  }

  async function logout() {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
      state.user = null;
      updateAuthUI();
      toast("Logged out.");
      navigate("home");
    } catch (err) {
      toast(err.message, true);
    }
  }

  async function loadHomeRecentScans() {
    if (typeof FoodShieldStore !== "undefined") {
      await FoodShieldStore.refresh(false);
    }
  }

  async function openScanById(scanId) {
    try {
      showLoading("Loading analysis...");
      const data = await apiFetch(`/api/scan/${scanId}`);
      state.latestScan = data.scan;
      Analysis.render(data.scan);
      navigate("analysis");
    } catch (err) {
      toast(err.message, true);
    } finally {
      hideLoading();
    }
  }

  function openLatestAnalysis() {
    if (state.latestScan) {
      Analysis.render(state.latestScan);
      navigate("analysis");
    } else if (state.scansCache.length) {
      openScanById(state.scansCache[0].id);
    } else {
      toast("Scan a food packet first to view its AI analysis.");
      navigate("scan");
    }
  }

  function toggleAlertsModal() {
    if (typeof Notifications !== "undefined") {
      Notifications.toggle();
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    if (typeof Alexva !== "undefined") Alexva.init();
    try {
      await checkSession();
    } catch (_) {}
    if (typeof Home !== "undefined") Home.init();
    if (typeof Notifications !== "undefined") Notifications.init();
    await loadHomeRecentScans();
    document.querySelectorAll(".desktop-links button[data-top-nav]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.topNav === "home");
    });
  });

  return {
    state,
    toast,
    showLoading,
    hideLoading,
    escapeHtml,
    apiFetch,
    navigate,
    goBack,
    toggleAuthMode,
    togglePasswordVisibility,
    submitAuth,
    logout,
    loadHomeRecentScans,
    openScanById,
    openLatestAnalysis,
    toggleAlertsModal,
    checkSession,
  };
})();
