/**
 * Alexva Chatbot Module (Dashboard Only)
 * Inline SVG cute green orb robot avatar, floating rotating speech bubble,
 * 20 healthy salads + 12 juices knowledge, and motivational FoodShield assistant.
 */
const Alexva = (() => {
  const HISTORY_KEY = "foodshield_alexva_history_v6";
  const LEGACY_KEYS = [
    "foodshield_alexva_history_v1",
    "foodshield_alexva_history_v2",
    "foodshield_alexva_history_v3",
    "foodshield_alexva_history_v4",
    "foodshield_alexva_history_v5",
  ];

  const GREETING =
    "Hi! I'm Alexva, your FoodShield buddy. Ask me anything about FoodShield AI, food labels, healthy juices and salads, or staying motivated!";

  const SUGGESTED_QUESTIONS = [
    "What is FoodShield AI?",
    "Healthy salad ideas",
    "Fresh juice recipes",
    "Motivate me",
  ];

  const FLOATING_BUBBLES = [
    "Need a healthy recipe?",
    "Drink water!",
    "You're doing great!",
  ];

  const ERROR_REPLY = "Oops, my circuits got tangled! Please try again.";
  const REQUEST_TIMEOUT_MS = 15000;
  const BUBBLE_ROTATE_MS = 8000;

  let isOpen = false;
  let isSending = false;
  let happyTimer = null;
  let bubbleTimer = null;
  let bubbleIdx = 0;
  let svgCounter = 0;

  function renderOrbSvg(mood = "idle", compact = false) {
    svgCounter += 1;
    const uid = `orb-${svgCounter}`;
    const moodClass =
      mood === "thinking" ? "is-thinking" : mood === "happy" ? "is-happy" : "";
    return `
      <svg class="alexva-orb-svg ${moodClass}" viewBox="0 0 80 80" aria-hidden="true">
        <defs>
          <radialGradient id="${uid}-body" cx="35%" cy="28%" r="72%">
            <stop offset="0%" stop-color="#86efac" />
            <stop offset="55%" stop-color="#22c55e" />
            <stop offset="100%" stop-color="#15803d" />
          </radialGradient>
          <linearGradient id="${uid}-screen" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#f2fff7" />
            <stop offset="100%" stop-color="#d9fbe5" />
          </linearGradient>
        </defs>
        <!-- Antenna -->
        <line x1="40" y1="16" x2="40" y2="8" stroke="#15803d" stroke-width="3" stroke-linecap="round" />
        <circle class="alexva-bulb" cx="40" cy="6.5" r="4.5" fill="#fde047" stroke="#eab308" stroke-width="1.2" />
        <!-- Side ear arcs -->
        <path d="M13 35 C7 35, 7 49, 13 49" fill="none" stroke="#16a34a" stroke-width="4" stroke-linecap="round" />
        <path d="M67 35 C73 35, 73 49, 67 49" fill="none" stroke="#16a34a" stroke-width="4" stroke-linecap="round" />
        <!-- Glowing green orb body -->
        <circle cx="40" cy="43" r="27" fill="url(#${uid}-body)" stroke="#ffffff" stroke-width="${compact ? 2 : 2.4}" />
        <!-- Lighter face screen -->
        <rect x="19" y="25" width="42" height="33" rx="15" fill="url(#${uid}-screen)" stroke="#bbf7d0" stroke-width="1.5" />
        <!-- Rosy cheeks -->
        <ellipse cx="26" cy="47" rx="4.2" ry="2.5" fill="#fda4af" opacity="0.72" />
        <ellipse cx="54" cy="47" rx="4.2" ry="2.5" fill="#fda4af" opacity="0.72" />
        <!-- Big dark eyes with white highlights -->
        <g class="alexva-eyes-group">
          <g class="alexva-eye">
            <circle cx="31" cy="39" r="4.6" fill="#0f291a" />
            <circle cx="29.5" cy="37.2" r="1.6" fill="#ffffff" />
            <circle cx="32.4" cy="40.5" r="0.8" fill="#ffffff" opacity="0.8" />
          </g>
          <g class="alexva-eye">
            <circle cx="49" cy="39" r="4.6" fill="#0f291a" />
            <circle cx="47.5" cy="37.2" r="1.6" fill="#ffffff" />
            <circle cx="50.4" cy="40.5" r="0.8" fill="#ffffff" opacity="0.8" />
          </g>
        </g>
        <!-- Mouth expressions -->
        <path class="alexva-smile-idle" d="M35 48 Q40 53 45 48" fill="none" stroke="#0f291a" stroke-width="2.4" stroke-linecap="round" />
        <path class="alexva-smile-happy" d="M33 47 Q40 56 47 47 Z" fill="#15803d" stroke="#0f291a" stroke-width="2" stroke-linejoin="round" />
        <g class="alexva-think-mouth">
          <circle cx="35.5" cy="50" r="1.5" fill="#0f291a" />
          <circle cx="40" cy="50" r="1.5" fill="#0f291a" />
          <circle cx="44.5" cy="50" r="1.5" fill="#0f291a" />
        </g>
      </svg>
    `;
  }

  function setMood(mood) {
    const fabSlot = document.getElementById("alexva-fab-avatar");
    const hdrSlot = document.getElementById("alexva-header-avatar");
    if (fabSlot) fabSlot.innerHTML = renderOrbSvg(mood, false);
    if (hdrSlot) hdrSlot.innerHTML = renderOrbSvg(mood, true);
  }

  function syncSpeechBubbleVisibility() {
    const bubble = document.getElementById("alexva-speech-bubble");
    if (!bubble) return;
    bubble.classList.toggle("hidden", isOpen);
  }

  function startSpeechBubbleRotation() {
    const bubble = document.getElementById("alexva-speech-bubble");
    if (!bubble) return;
    bubble.textContent = FLOATING_BUBBLES[bubbleIdx];
    syncSpeechBubbleVisibility();

    if (bubbleTimer) clearInterval(bubbleTimer);
    bubbleTimer = setInterval(() => {
      if (isOpen) return;
      const el = document.getElementById("alexva-speech-bubble");
      if (!el) return;
      el.classList.add("is-fading");
      setTimeout(() => {
        bubbleIdx = (bubbleIdx + 1) % FLOATING_BUBBLES.length;
        el.textContent = FLOATING_BUBBLES[bubbleIdx];
        el.classList.remove("is-fading");
      }, 220);
    }, BUBBLE_ROTATE_MS);
  }

  function loadHistory() {
    try {
      LEGACY_KEYS.forEach((k) => localStorage.removeItem(k));
      const raw = JSON.parse(localStorage.getItem(HISTORY_KEY) || "null");
      if (Array.isArray(raw) && raw.length) return raw;
    } catch (_) {}
    return [{ role: "assistant", text: GREETING, chips: [] }];
  }

  function saveHistory(messages) {
    try {
      localStorage.setItem(HISTORY_KEY, JSON.stringify(messages.slice(-30)));
    } catch (_) {}
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatInlineMarkdown(text) {
    return escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.+?)\*/g, "<em>$1</em>");
  }

  function formatReplyHtml(text) {
    const blocks = String(text || "").split(/\n{2,}/);
    return blocks
      .map((block) => {
        const lines = block.split("\n").map((l) => l.trimEnd()).filter(Boolean);
        if (!lines.length) return "";
        const chunks = [];
        let listType = null;
        let listItems = [];

        const flushList = () => {
          if (!listType || !listItems.length) return;
          if (listType === "ul") {
            chunks.push(`<ul class="alexva-list">${listItems.join("")}</ul>`);
          } else {
            chunks.push(`<ol class="alexva-steps">${listItems.join("")}</ol>`);
          }
          listType = null;
          listItems = [];
        };

        let paraLines = [];
        const flushPara = () => {
          if (!paraLines.length) return;
          chunks.push(`<p class="alexva-para">${paraLines.map(formatInlineMarkdown).join("<br>")}</p>`);
          paraLines = [];
        };

        lines.forEach((line) => {
          if (/^([•-])\s+/.test(line)) {
            flushPara();
            if (listType && listType !== "ul") flushList();
            listType = "ul";
            listItems.push(`<li>${formatInlineMarkdown(line.replace(/^([•-])\s+/, ""))}</li>`);
          } else if (/^\d+[.)]\s+/.test(line)) {
            flushPara();
            if (listType && listType !== "ol") flushList();
            listType = "ol";
            listItems.push(`<li>${formatInlineMarkdown(line.replace(/^\d+[.)]\s+/, ""))}</li>`);
          } else {
            flushList();
            paraLines.push(line);
          }
        });
        flushList();
        flushPara();
        return chunks.join("");
      })
      .join("");
  }

  function getUserContextPayload() {
    const state =
      typeof FoodShieldStore !== "undefined" ? FoodShieldStore.getState() : null;
    const scans = Array.isArray(state?.scans) ? state.scans : [];
    const comparisons = Array.isArray(state?.comparisons) ? state.comparisons : [];
    const rated = scans.filter(
      (s) => s && s.stars !== null && s.stars !== undefined && !Number.isNaN(Number(s.stars))
    );
    const avg_rating = rated.length
      ? Number(
          (
            rated.reduce((sum, s) => sum + Number(s.stars), 0) / rated.length
          ).toFixed(2)
        )
      : null;

    return {
      total_scans: scans.length,
      total_comparisons: comparisons.length,
      scans: scans.slice(0, 12).map((s) => ({
        id: s.id,
        product_name: s.product_name,
        brand: s.brand,
        stars: s.stars,
        nutrition: s.nutrition || {},
        additives: s.additives || [],
        allergens: s.allergens || [],
        created_at: s.created_at,
      })),
      comparisons: comparisons.slice(0, 8),
      avg_rating,
    };
  }

  function renderSuggestions() {
    const el = document.getElementById("alexva-suggestions");
    if (!el) return;
    el.innerHTML = SUGGESTED_QUESTIONS.map(
      (q) =>
        `<button type="button" class="alexva-chip" data-q="${escapeHtml(q)}">${escapeHtml(q)}</button>`
    ).join("");
    el.querySelectorAll(".alexva-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const q = btn.getAttribute("data-q") || btn.textContent;
        askSuggested(q);
      });
    });
  }

  function renderMessages(typing = false) {
    const container = document.getElementById("alexva-messages");
    if (!container) return;
    const msgs = loadHistory();

    let html = msgs
      .map((m) => {
        const isUser = m.role === "user";
        if (isUser) {
          return `<div class="alexva-msg-row user"><div class="alexva-msg user"><div class="alexva-bubble">${formatReplyHtml(m.text)}</div></div></div>`;
        }
        const chips = Array.isArray(m.chips) ? m.chips : [];
        const inlineChipsHtml = chips.length
          ? `<div class="alexva-inline-chips">${chips
              .map(
                (c) =>
                  `<button type="button" class="alexva-inline-chip" data-q="${escapeHtml(c)}">${escapeHtml(c)}</button>`
              )
              .join("")}</div>`
          : "";
        return `
          <div class="alexva-msg-row bot">
            <span class="alexva-msg-avatar">${renderOrbSvg("idle", true)}</span>
            <div class="alexva-msg bot"><div class="alexva-bubble">${formatReplyHtml(m.text)}</div></div>
          </div>${inlineChipsHtml}`;
      })
      .join("");

    if (typing) {
      html += `
        <div class="alexva-msg-row bot">
          <span class="alexva-msg-avatar">${renderOrbSvg("thinking", true)}</span>
          <div class="alexva-msg bot"><div class="alexva-bubble typing-dots" aria-label="Alexva is thinking"><span></span><span></span><span></span></div></div>
        </div>`;
    }

    container.innerHTML = html;
    container.querySelectorAll(".alexva-inline-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const q = btn.getAttribute("data-q") || btn.textContent;
        askSuggested(q);
      });
    });
    container.scrollTop = container.scrollHeight;
  }

  function toggle() {
    const drawer = document.getElementById("alexva-drawer");
    if (!drawer) return;
    isOpen = !isOpen;
    drawer.classList.toggle("hidden", !isOpen);
    syncSpeechBubbleVisibility();
    if (isOpen) {
      renderMessages();
      const input = document.getElementById("alexva-input");
      if (input) input.focus();
    }
  }

  function open() {
    const drawer = document.getElementById("alexva-drawer");
    if (!drawer) return;
    isOpen = true;
    drawer.classList.remove("hidden");
    syncSpeechBubbleVisibility();
    renderMessages();
    const input = document.getElementById("alexva-input");
    if (input) input.focus();
  }

  function close() {
    const drawer = document.getElementById("alexva-drawer");
    if (!drawer) return;
    isOpen = false;
    drawer.classList.add("hidden");
    syncSpeechBubbleVisibility();
  }

  function clearChat() {
    saveHistory([{ role: "assistant", text: GREETING, chips: [] }]);
    setMood("idle");
    renderMessages();
  }

  function askSuggested(question) {
    const input = document.getElementById("alexva-input");
    if (input) input.value = question;
    sendMessage();
  }

  async function sendMessage(event) {
    if (event) event.preventDefault();
    if (isSending) return;

    const input = document.getElementById("alexva-input");
    const sendBtn = document.getElementById("alexva-send-btn");
    const text = (input ? input.value : "").trim();
    if (!text) return;

    const priorMsgs = loadHistory();
    const historyToSend = priorMsgs.slice(-10).map((m) => ({ role: m.role, text: m.text }));
    const msgs = [...priorMsgs, { role: "user", text }];
    saveHistory(msgs);
    if (input) input.value = "";

    isSending = true;
    if (sendBtn) sendBtn.disabled = true;
    if (happyTimer) {
      clearTimeout(happyTimer);
      happyTimer = null;
    }
    setMood("thinking");
    renderMessages(true);

    const scanId =
      typeof App !== "undefined"
        ? App.state?.latestScan?.id || App.state?.scansCache?.[0]?.id || null
        : null;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

    try {
      const resp = await fetch("/api/chat/alexva", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          message: text,
          scan_id: scanId,
          history: historyToSend,
          user_context: getUserContextPayload(),
        }),
      });
      const data = await resp.json().catch(() => ({}));
      let reply = resp.ok && data.reply ? data.reply : ERROR_REPLY;
      let chips = Array.isArray(data.suggested_chips) ? data.suggested_chips : [];

      if (
        typeof AlexvaRecipes !== "undefined" &&
        AlexvaRecipes.isRecipeIntent(text) &&
        data.mode !== "recipe_mode"
      ) {
        const localRecipe = AlexvaRecipes.resolve(text, priorMsgs);
        if (localRecipe) {
          reply = localRecipe.reply;
          chips = localRecipe.chips;
        }
      }

      msgs.push({ role: "assistant", text: reply, chips });
      saveHistory(msgs);
      setMood(reply !== ERROR_REPLY ? "happy" : "idle");
      happyTimer = setTimeout(() => setMood("idle"), 2400);
    } catch (_) {
      const localRecipe =
        typeof AlexvaRecipes !== "undefined" ? AlexvaRecipes.resolve(text, priorMsgs) : null;
      if (localRecipe) {
        msgs.push({ role: "assistant", text: localRecipe.reply, chips: localRecipe.chips });
        setMood("happy");
        happyTimer = setTimeout(() => setMood("idle"), 2400);
      } else {
        msgs.push({ role: "assistant", text: ERROR_REPLY, chips: [] });
        setMood("idle");
      }
      saveHistory(msgs);
    } finally {
      clearTimeout(timer);
      isSending = false;
      if (sendBtn) sendBtn.disabled = false;
      renderMessages(false);
    }
  }

  function init() {
    setMood("idle");
    renderSuggestions();
    renderMessages();
    startSpeechBubbleRotation();
  }

  return { init, toggle, open, close, clearChat, askSuggested, sendMessage };
})();
