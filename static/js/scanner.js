/* ==========================================================================
   FoodShield AI — Product Scanner, Multi-Image Queue, Camera & Barcode
   ========================================================================== */

const Scanner = (() => {
  // Queue entries: { id, file, role: 'front'|'back', previewUrl }
  let imageQueue = [];
  let mediaStream = null;
  let zxingControls = null;
  let barcodeScannerActive = false;
  let detectedBarcode = null;

  function triggerFileInput(role) {
    const map = {
      front: "input-front-files",
      back: "input-back-files",
    };
    const inp = document.getElementById(map[role] || "input-front-files");
    if (inp) {
      inp.value = "";
      inp.click();
    }
  }

  function handleFilesSelected(event, role) {
    const files = Array.from(event.target.files || []);
    if (!files.length) return;

    const allowed = ["image/jpeg", "image/png", "image/webp", "image/jpg"];
    for (const file of files) {
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      if (!allowed.includes(file.type) && !["jpg", "jpeg", "png", "webp"].includes(ext)) {
        App.toast(`Unsupported file "${file.name}". Use JPG, JPEG, PNG, or WEBP.`, true);
        continue;
      }
      const previewUrl = URL.createObjectURL(file);
      imageQueue.push({
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
        file,
        role,
        previewUrl,
      });
    }
    renderQueue();
  }

  function replaceImage(itemId) {
    const item = imageQueue.find((q) => q.id === itemId);
    if (!item) return;
    const tempInput = document.createElement("input");
    tempInput.type = "file";
    tempInput.accept = ".jpg,.jpeg,.png,.webp,image/*";
    tempInput.onchange = (e) => {
      const f = e.target.files && e.target.files[0];
      if (!f) return;
      URL.revokeObjectURL(item.previewUrl);
      item.file = f;
      item.previewUrl = URL.createObjectURL(f);
      renderQueue();
    };
    tempInput.click();
  }

  function removeImage(itemId) {
    const idx = imageQueue.findIndex((q) => q.id === itemId);
    if (idx === -1) return;
    URL.revokeObjectURL(imageQueue[idx].previewUrl);
    imageQueue.splice(idx, 1);
    renderQueue();
  }

  function clearQueue() {
    imageQueue.forEach((item) => URL.revokeObjectURL(item.previewUrl));
    imageQueue = [];
    renderQueue();
  }

  function renderQueue() {
    const tray = document.getElementById("uploaded-images-tray");
    const previewImg = document.getElementById("viewfinder-preview");
    const placeholder = document.getElementById("viewfinder-placeholder");

    if (!imageQueue.length) {
      tray.classList.add("hidden");
      tray.innerHTML = "";
      if (!mediaStream) {
        previewImg.classList.add("hidden");
        placeholder.classList.remove("hidden");
      }
      return;
    }

    tray.classList.remove("hidden");
    tray.innerHTML = imageQueue
      .map(
        (item) => `
      <div class="tray-item">
        <img src="${item.previewUrl}" alt="${App.escapeHtml(item.role)}" onclick="Scanner.focusPreview('${item.id}')" />
        <span class="tray-role-tag">${App.escapeHtml(item.role)}</span>
        <div class="tray-actions">
          <button type="button" onclick="Scanner.replaceImage('${item.id}')">Swap</button>
          <button type="button" class="rm" onclick="Scanner.removeImage('${item.id}')">×</button>
        </div>
      </div>
    `
      )
      .join("");

    // Show latest image in viewfinder if live camera is off
    if (!mediaStream) {
      previewImg.src = imageQueue[imageQueue.length - 1].previewUrl;
      previewImg.classList.remove("hidden");
      placeholder.classList.add("hidden");
    }
  }

  function focusPreview(itemId) {
    const item = imageQueue.find((q) => q.id === itemId);
    if (!item || mediaStream) return;
    const previewImg = document.getElementById("viewfinder-preview");
    previewImg.src = item.previewUrl;
    previewImg.classList.remove("hidden");
  }

  async function ensureCameraStarted() {
    if (mediaStream) return true;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      App.toast("Live camera is not supported in this browser. Upload Front/Back images or enter barcode manually.", true);
      return false;
    }
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      const video = document.getElementById("camera-video");
      video.srcObject = mediaStream;
      video.classList.remove("hidden");
      document.getElementById("viewfinder-preview").classList.add("hidden");
      document.getElementById("viewfinder-placeholder").classList.add("hidden");
      document.getElementById("capture-frame-btn").classList.remove("hidden");
      return true;
    } catch (err) {
      App.toast(`Camera access unavailable: ${err.message}`, true);
      return false;
    }
  }

  async function toggleCamera() {
    if (mediaStream) {
      stopCamera();
      return;
    }
    await ensureCameraStarted();
  }

  function stopCamera() {
    if (zxingControls && typeof zxingControls.stop === "function") {
      try {
        zxingControls.stop();
      } catch (_e) {}
      zxingControls = null;
    }
    barcodeScannerActive = false;
    if (mediaStream) {
      mediaStream.getTracks().forEach((t) => t.stop());
      mediaStream = null;
    }
    const video = document.getElementById("camera-video");
    if (video) {
      video.srcObject = null;
      video.classList.add("hidden");
    }
    const captureBtn = document.getElementById("capture-frame-btn");
    if (captureBtn) captureBtn.classList.add("hidden");
    renderQueue();
  }

  function captureCameraFrame() {
    const video = document.getElementById("camera-video");
    if (!video || !mediaStream) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 1280;
    canvas.height = video.videoHeight || 720;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const role = imageQueue.some((i) => i.role === "front") ? "back" : "front";
        const file = new File([blob], `camera_${role}_${Date.now()}.jpg`, { type: "image/jpeg" });
        imageQueue.push({
          id: `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
          file,
          role,
          previewUrl: URL.createObjectURL(file),
        });
        App.toast(`Captured ${role} label image.`);
        stopCamera();
      },
      "image/jpeg",
      0.94
    );
  }

  function openBarcodePanel() {
    document.getElementById("barcode-panel").classList.remove("hidden");
    const inp = document.getElementById("barcode-input");
    if (inp) inp.focus();
  }

  function closeBarcodePanel() {
    document.getElementById("barcode-panel").classList.add("hidden");
    if (barcodeScannerActive) stopCamera();
  }

  async function startLiveBarcodeScan() {
    openBarcodePanel();
    const statusEl = document.getElementById("barcode-status-msg");
    statusEl.textContent = "Starting camera for barcode scanning...";

    try {
      const started = await ensureCameraStarted();
      const video = document.getElementById("camera-video");
      if (!started || !mediaStream) {
        statusEl.textContent = "Camera unavailable — enter the barcode digits manually above.";
        return;
      }

      if ("BarcodeDetector" in window) {
        const detector = new window.BarcodeDetector({
          formats: ["ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39"],
        });
        barcodeScannerActive = true;
        statusEl.textContent = "Point camera at the packet barcode...";
        const scanTick = async () => {
          if (!barcodeScannerActive || !mediaStream) return;
          try {
            const codes = await detector.detect(video);
            if (codes && codes.length) {
              document.getElementById("barcode-input").value = codes[0].rawValue;
              statusEl.textContent = `Detected barcode: ${codes[0].rawValue}`;
              stopCamera();
              lookupBarcode();
              return;
            }
          } catch (_e) {}
          requestAnimationFrame(scanTick);
        };
        requestAnimationFrame(scanTick);
      } else if (window.ZXingBrowser && window.ZXingBrowser.BrowserMultiFormatReader) {
        const reader = new window.ZXingBrowser.BrowserMultiFormatReader();
        barcodeScannerActive = true;
        statusEl.textContent = "ZXing scanner active — hold barcode steadily inside frame...";
        zxingControls = await reader.decodeFromVideoElement(video, (result) => {
          if (result && barcodeScannerActive) {
            const code = result.getText();
            document.getElementById("barcode-input").value = code;
            statusEl.textContent = `Detected barcode: ${code}`;
            stopCamera();
            lookupBarcode();
          }
        });
      } else {
        statusEl.textContent = "Live barcode decoder unavailable in this browser; please enter the barcode number manually.";
      }
    } catch (err) {
      statusEl.textContent = `Could not start barcode camera: ${err.message}`;
    }
  }

  function _renderDetectedCard(data) {
    const card = document.getElementById("barcode-detected-card");
    if (!card) return;
    const prev = data.product_preview || {};
    const nut = prev.nutrition || {};
    const thumb = prev.image_url || "/static/img/hero_basket.png";

    const pills = [];
    if (nut.calories !== null && nut.calories !== undefined) pills.push(`${nut.calories} kcal`);
    if (nut.total_sugar_g !== null && nut.total_sugar_g !== undefined) pills.push(`Sugar: ${nut.total_sugar_g}g`);
    if (nut.sodium_mg !== null && nut.sodium_mg !== undefined) pills.push(`Sodium: ${nut.sodium_mg}mg`);
    if (nut.total_fat_g !== null && nut.total_fat_g !== undefined) pills.push(`Fat: ${nut.total_fat_g}g`);

    card.classList.remove("hidden");
    card.innerHTML = `
      <div class="barcode-detected-top">
        <img src="${App.escapeHtml(thumb)}" alt="${App.escapeHtml(prev.product_name || "Product")}" />
        <div style="flex:1;min-width:0;">
          <h4>${App.escapeHtml(prev.product_name || "Detected Product")}</h4>
          <p>${App.escapeHtml(prev.brand || "Unknown Brand")} • Source: ${App.escapeHtml(data.source || "Open Food Facts")}</p>
        </div>
      </div>
      ${
        pills.length
          ? `<div class="barcode-nut-pills">${pills.map((p) => `<span class="tag-pill">${App.escapeHtml(p)}</span>`).join("")}</div>`
          : `<p style="font-size:11.5px;color:#617168;">Limited nutrition facts listed; click Analyse Product for full label details.</p>`
      }
      <button type="button" class="btn-primary-pill full-w" style="padding:10px 14px;" onclick="Scanner.analyzeDetectedBarcode()">
        Analyse Product
      </button>
    `;
  }

  async function lookupBarcode() {
    const code = document.getElementById("barcode-input").value.trim().replace(/\s+/g, "");
    const statusEl = document.getElementById("barcode-status-msg");
    const card = document.getElementById("barcode-detected-card");
    detectedBarcode = null;
    if (card) {
      card.classList.add("hidden");
      card.innerHTML = "";
    }
    if (!code) {
      statusEl.textContent = "Enter a 6–18 digit barcode number first.";
      return;
    }

    try {
      statusEl.textContent = "Searching product database (Open Food Facts & local scans)...";
      const data = await App.apiFetch(`/api/barcode/${encodeURIComponent(code)}`);
      if (data.found) {
        detectedBarcode = data.barcode;
        statusEl.textContent = `Product detected for barcode ${data.barcode}. Click "Analyse Product" below.`;
        _renderDetectedCard(data);
      } else {
        statusEl.textContent =
          data.message || "Barcode not found. Please upload front and back package photos to scan with OCR.";
      }
    } catch (err) {
      statusEl.textContent = err.message;
    }
  }

  async function analyzeDetectedBarcode() {
    const code = detectedBarcode || document.getElementById("barcode-input").value.trim().replace(/\s+/g, "");
    if (!code) {
      App.toast("Enter or lookup a barcode first.", true);
      return;
    }
    try {
      App.showLoading("Analysing barcode product & generating insights...");
      const data = await App.apiFetch("/api/barcode/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ barcode: code }),
      });
      App.state.latestScan = data.scan;
      Analysis.render(data.scan, data.warnings || []);
      App.navigate("analysis");
      if (typeof FoodShieldStore !== "undefined") FoodShieldStore.notifyMutation();
    } catch (err) {
      App.toast(err.message, true);
    } finally {
      App.hideLoading();
    }
  }

  async function submitForAnalysis() {
    if (!imageQueue.length) {
      App.toast("Please upload at least one food packet image (Front or Back).", true);
      return;
    }

    const formData = new FormData();
    imageQueue.forEach((item) => {
      if (item.role === "front") formData.append("front_images", item.file);
      else formData.append("back_images", item.file);
    });

    const barcode = document.getElementById("barcode-input").value.trim();
    if (barcode) formData.append("barcode", barcode);

    try {
      App.showLoading("Preprocessing image with OpenCV & running OCR...");
      const data = await App.apiFetch("/api/scan/analyze", {
        method: "POST",
        body: formData,
      });
      App.state.latestScan = data.scan;
      clearQueue();
      Analysis.render(data.scan, data.warnings || []);
      App.navigate("analysis");
      if (typeof FoodShieldStore !== "undefined") FoodShieldStore.notifyMutation();
    } catch (err) {
      App.toast(err.message, true);
    } finally {
      App.hideLoading();
    }
  }

  async function appendBackLabelToScan(scanId) {
    const inp = document.createElement("input");
    inp.type = "file";
    inp.accept = ".jpg,.jpeg,.png,.webp,image/*";
    inp.multiple = true;
    inp.onchange = async (e) => {
      const files = Array.from(e.target.files || []);
      if (!files.length) return;
      const formData = new FormData();
      files.forEach((f) => formData.append("back_images", f));
      try {
        App.showLoading("Merging back-label OCR with product scan...");
        const data = await App.apiFetch(`/api/scan/${scanId}/add-images`, {
          method: "POST",
          body: formData,
        });
        App.state.latestScan = data.scan;
        Analysis.render(data.scan, data.warnings || []);
        App.toast("Back label merged and re-analysed.");
        if (typeof FoodShieldStore !== "undefined") FoodShieldStore.notifyMutation();
      } catch (err) {
        App.toast(err.message, true);
      } finally {
        App.hideLoading();
      }
    };
    inp.click();
  }

  return {
    triggerFileInput,
    handleFilesSelected,
    replaceImage,
    removeImage,
    focusPreview,
    toggleCamera,
    stopCamera,
    captureCameraFrame,
    openBarcodePanel,
    closeBarcodePanel,
    startLiveBarcodeScan,
    lookupBarcode,
    analyzeDetectedBarcode,
    submitForAnalysis,
    appendBackLabelToScan,
  };
})();
