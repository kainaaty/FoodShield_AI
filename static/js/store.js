/* ==========================================================================
   FoodShield AI — Shared Reactive Data Store (Scans & Comparisons)
   ========================================================================== */

const FoodShieldStore = (() => {
  const SYNC_KEY = "foodshield_data_sync_ts";
  let state = {
    scans: [],
    comparisons: [],
    loading: false,
    error: null,
    loadedOnce: false,
  };
  let inFlight = null;
  const listeners = new Set();

  function subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  }

  function _emit() {
    listeners.forEach((fn) => {
      try {
        fn(state);
      } catch (_e) {}
    });
  }

  async function refresh(silent = false) {
    if (inFlight) return inFlight;

    if (!silent && !state.loadedOnce) {
      state.loading = true;
      state.error = null;
      _emit();
    }

    inFlight = (async () => {
      try {
        const [scansData, compData] = await Promise.all([
          App.apiFetch("/api/scans"),
          App.apiFetch("/api/comparisons"),
        ]);
        state.scans = scansData.scans || [];
        state.comparisons = compData.comparisons || [];
        state.loading = false;
        state.error = null;
        state.loadedOnce = true;

        if (state.scans.length && !App.state.latestScan) {
          App.state.latestScan = state.scans[0];
        }
        App.state.scansCache = state.scans;
        _emit();
        return state;
      } catch (err) {
        state.loading = false;
        if (!state.loadedOnce) {
          state.error = err.message || "Could not load scans and comparisons.";
        }
        _emit();
        return state;
      } finally {
        inFlight = null;
      }
    })();

    return inFlight;
  }

  function notifyMutation() {
    try {
      localStorage.setItem(SYNC_KEY, String(Date.now()));
    } catch (_e) {}
    return refresh(true);
  }

  function getState() {
    return state;
  }

  // Sync automatically when tab regains focus or another tab updates data
  window.addEventListener("focus", () => {
    refresh(true);
  });
  window.addEventListener("storage", (e) => {
    if (e.key === SYNC_KEY) {
      refresh(true);
    }
  });

  return {
    subscribe,
    refresh,
    notifyMutation,
    getState,
  };
})();
