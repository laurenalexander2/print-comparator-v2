/**
 * Print Comparator v2 - Main app logic
 */
const API_BASE = "";

let baseFile = null;
let targetFile = null;
let lastResult = null;
let exampleList = [];
let sampleIndex = 0;
let sampleLoadedOnce = false;
let manualZoom = 100;

const elements = {
  modeAuto: document.querySelector('input[name="mode"][value="auto"]'),
  modeManual: document.querySelector('input[name="mode"][value="manual"]'),
  baseInput: document.getElementById("base-input"),
  targetInput: document.getElementById("target-input"),
  basePreview: document.getElementById("base-preview"),
  targetPreview: document.getElementById("target-preview"),
  basePreviewImg: document.getElementById("base-preview-img"),
  targetPreviewImg: document.getElementById("target-preview-img"),
  trySampleBtn: document.getElementById("try-sample-btn"),
  sampleLabel: document.getElementById("sample-label"),
  alignAutoBtn: document.getElementById("align-auto-btn"),
  alignManualBtn: document.getElementById("align-manual-btn"),
  resetPointsBtn: document.getElementById("reset-points-btn"),
  manualInstructions: document.getElementById("manual-instructions"),
  pointStatus: document.getElementById("point-status"),
  clickSection: document.getElementById("click-section"),
  resultsSection: document.getElementById("results-section"),
  baseClickImg: document.getElementById("base-click-img"),
  targetClickImg: document.getElementById("target-click-img"),
  baseWrapper: document.getElementById("base-click-wrapper"),
  targetWrapper: document.getElementById("target-click-wrapper"),
  zoomSlider: document.getElementById("zoom-slider"),
  zoomValue: document.getElementById("zoom-value"),
  zoomOutBtn: document.getElementById("zoom-out-btn"),
  zoomInBtn: document.getElementById("zoom-in-btn"),
  status: document.getElementById("status"),
  error: document.getElementById("error"),
};

function setStatus(msg) {
  if (elements.status) elements.status.textContent = msg || "";
}

function setError(msg) {
  const el = elements.error;
  if (!el) return;
  el.textContent = msg || "";
  el.style.display = msg ? "block" : "none";
}

function parseApiError(err) {
  if (typeof err.detail === "string") return err.detail;
  if (Array.isArray(err.detail)) return err.detail.map((d) => d.msg || d.loc?.join(".")).join("; ");
  return err.detail?.toString() || "Request failed";
}

function hasFiles() {
  return baseFile && targetFile;
}

function updateButtons() {
  const has = hasFiles();
  const isManual = elements.modeManual?.checked;
  if (elements.alignAutoBtn) elements.alignAutoBtn.disabled = !has || isManual;
  if (elements.alignManualBtn) elements.alignManualBtn.disabled = !has || !isManual;
  if (elements.resetPointsBtn) {
    elements.resetPointsBtn.style.display = isManual && has ? "inline-block" : "none";
  }
  if (elements.manualInstructions) {
    elements.manualInstructions.style.display = isManual && has ? "block" : "none";
  }
}

function showFilePreview(input, previewBox, previewImg) {
  const file = input?.files?.[0];
  const placeholder = previewBox?.querySelector(".preview-placeholder");
  if (!file) {
    if (previewImg) previewImg.style.display = "none";
    if (placeholder) placeholder.style.display = "block";
    previewBox?.classList.remove("has-image");
    return;
  }
  const reader = new FileReader();
  reader.onload = (e) => {
    previewImg.src = e.target.result;
    previewImg.style.display = "block";
    if (placeholder) placeholder.style.display = "none";
    previewBox?.classList.add("has-image");
  };
  reader.readAsDataURL(file);
}

function showResults(data) {
  lastResult = data;
  elements.resultsSection.style.display = "block";
  elements.clickSection.style.display = "none";

  const setImg = (id, b64) => {
    const img = document.getElementById(id);
    if (img && b64) img.src = `data:image/png;base64,${b64}`;
  };

  setImg("result-base", data.base);
  setImg("result-target", data.target);
  setImg("result-overlay", data.color_overlay);
  setImg("result-tonal", data.tonal_diff);
  setImg("result-mask", data.mask);
  setImg("result-tonal-overlay", data.tonal_overlay);
}

function applyManualZoom() {
  const scale = manualZoom / 100;
  if (elements.baseWrapper) elements.baseWrapper.style.transform = `scale(${scale})`;
  if (elements.targetWrapper) elements.targetWrapper.style.transform = `scale(${scale})`;
  if (elements.zoomValue) elements.zoomValue.textContent = `${manualZoom}%`;
  if (elements.zoomSlider) elements.zoomSlider.value = manualZoom;
}

function showClickMode(baseB64, targetB64) {
  elements.clickSection.style.display = "block";
  elements.resultsSection.style.display = "none";
  elements.baseClickImg.src = `data:image/png;base64,${baseB64}`;
  elements.targetClickImg.src = `data:image/png;base64,${targetB64}`;

  manualZoom = 100;
  applyManualZoom();

  AlignmentCollector.clear();
  AlignmentCollector.init(
    "base-click-img",
    "target-click-img",
    "base-click-wrapper",
    "target-click-wrapper"
  );
  AlignmentCollector.onPointsChange = (baseCount, targetCount) => {
    const next = AlignmentCollector.nextClick === "base" ? "base" : "target";
    elements.pointStatus.textContent = `Next: click on ${next} — Points: ${baseCount} pairs`;
    elements.alignManualBtn.disabled = !AlignmentCollector.hasEnoughPoints();
  };
  elements.alignManualBtn.disabled = true;
}

async function loadExamples() {
  try {
    const res = await fetch(`${API_BASE}/api/examples`);
    const data = await res.json();
    exampleList = data.examples || [];
    elements.trySampleBtn.disabled = exampleList.length === 0;
    updateSampleButtonLabel();
  } catch (e) {
    setError("Failed to load examples: " + e.message);
    elements.trySampleBtn.disabled = true;
  }
}

function updateSampleButtonLabel() {
  const btn = elements.trySampleBtn;
  const label = elements.sampleLabel;
  if (!btn) return;
  btn.textContent = sampleLoadedOnce ? "Try next sample" : "Try a sample";
  if (label && exampleList.length > 0) {
    const ex = exampleList[sampleIndex];
    label.textContent = ex.id === "demo" ? "(demo)" : `(${ex.id} of ${exampleList.length})`;
  }
}

async function loadSample() {
  if (exampleList.length === 0) return;

  const ex = exampleList[sampleIndex];
  sampleIndex = (sampleIndex + 1) % exampleList.length;
  sampleLoadedOnce = true;
  updateSampleButtonLabel();

  setStatus("Loading sample...");
  setError("");
  try {
    const res = await fetch(`${API_BASE}/api/examples/${encodeURIComponent(ex.id)}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(parseApiError(err));
    }
    const data = await res.json();
    showResults(data);
    setStatus(`Sample "${ex.id}" loaded (auto-aligned).`);
  } catch (e) {
    setError(e.message);
    setStatus("");
  }
}

async function alignAuto() {
  if (!baseFile || !targetFile) return;

  setStatus("Aligning (auto)...");
  setError("");
  const form = new FormData();
  form.append("base", baseFile);
  form.append("target", targetFile);
  form.append("max_width", "2000");
  form.append("mask_thresh", "30");

  try {
    const res = await fetch(`${API_BASE}/api/align/auto`, {
      method: "POST",
      body: form,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(parseApiError(data));
    showResults(data);
    setStatus("Auto alignment complete.");
  } catch (e) {
    setError(e.message);
    setStatus("");
  }
}

async function alignManual() {
  if (!baseFile || !targetFile) return;
  if (!AlignmentCollector.hasEnoughPoints()) return;

  setStatus("Aligning (manual)...");
  setError("");
  const points = AlignmentCollector.getPoints();

  const form = new FormData();
  form.append("base", baseFile);
  form.append("target", targetFile);
  form.append("points", JSON.stringify(points));
  form.append("max_width", "2000");
  form.append("mask_thresh", "30");

  try {
    const res = await fetch(`${API_BASE}/api/align/manual`, {
      method: "POST",
      body: form,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(parseApiError(data));
    showResults(data);
    setStatus("Manual alignment complete.");
  } catch (e) {
    setError(e.message);
    setStatus("");
  }
}

async function loadForManual() {
  if (!baseFile || !targetFile) return;

  setStatus("Loading images for manual alignment...");
  setError("");
  const form = new FormData();
  form.append("base", baseFile);
  form.append("target", targetFile);
  form.append("max_width", "2000");

  try {
    const res = await fetch(`${API_BASE}/api/load`, {
      method: "POST",
      body: form,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(parseApiError(data));
    showClickMode(data.base, data.target);
    setStatus("Click corresponding points on base and target (min 4 pairs).");
  } catch (e) {
    setError(e.message);
    setStatus("");
  }
}

function downloadResult() {
  if (!lastResult) return;

  const imgs = [
    lastResult.base,
    lastResult.target,
    lastResult.color_overlay,
    lastResult.tonal_diff,
    lastResult.mask,
    lastResult.tonal_overlay,
  ];
  const labels = ["Base", "Target", "Overlay", "Tonal diff", "Mask", "Tonal overlay"];

  const loadImg = (b64) =>
    new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.src = `data:image/png;base64,${b64}`;
    });

  (async () => {
    const cols = 3;
    const rows = 2;
    const cellW = 400;
    const cellH = 300;
    const pad = 10;

    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d");
    canvas.width = cols * cellW + (cols + 1) * pad;
    canvas.height = rows * cellH + (rows + 1) * pad + 24;

    ctx.fillStyle = "#f8f9fa";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    for (let i = 0; i < imgs.length; i++) {
      const img = await loadImg(imgs[i]);
      const col = i % cols;
      const row = Math.floor(i / cols);
      const x = pad + col * (cellW + pad);
      const y = pad + row * (cellH + pad + 24);

      const scale = Math.min(cellW / img.width, cellH / img.height);
      const w = img.width * scale;
      const h = img.height * scale;
      const ox = x + (cellW - w) / 2;
      const oy = y + (cellH - h) / 2;

      ctx.drawImage(img, ox, oy, w, h);
      ctx.fillStyle = "#64748b";
      ctx.font = "13px DM Sans, sans-serif";
      ctx.fillText(labels[i], x, y + cellH + 18);
    }

    const link = document.createElement("a");
    link.download = "print_comparison.png";
    link.href = canvas.toDataURL("image/png");
    link.click();
  })();
}

function resetPoints() {
  AlignmentCollector.clear();
  elements.pointStatus.textContent = "Next: click on base — Points: 0 pairs";
  elements.alignManualBtn.disabled = true;
}

function onModeChange() {
  const isManual = elements.modeManual?.checked;
  if (isManual && hasFiles()) {
    loadForManual();
  } else {
    elements.clickSection.style.display = "none";
    if (lastResult) elements.resultsSection.style.display = "block";
  }
  updateButtons();
}

function onFilesChange() {
  baseFile = elements.baseInput?.files?.[0] || null;
  targetFile = elements.targetInput?.files?.[0] || null;
  showFilePreview(elements.baseInput, elements.basePreview, elements.basePreviewImg);
  showFilePreview(elements.targetInput, elements.targetPreview, elements.targetPreviewImg);
  updateButtons();
  if (elements.modeManual?.checked && hasFiles()) {
    loadForManual();
  }
}

document.addEventListener("DOMContentLoaded", () => {
  loadExamples();

  elements.modeAuto?.addEventListener("change", onModeChange);
  elements.modeManual?.addEventListener("change", onModeChange);

  elements.baseInput?.addEventListener("change", onFilesChange);
  elements.targetInput?.addEventListener("change", onFilesChange);

  elements.trySampleBtn?.addEventListener("click", loadSample);
  elements.alignAutoBtn?.addEventListener("click", alignAuto);
  elements.alignManualBtn?.addEventListener("click", alignManual);
  elements.resetPointsBtn?.addEventListener("click", resetPoints);

  elements.zoomSlider?.addEventListener("input", () => {
    manualZoom = Math.min(800, Math.max(50, parseInt(elements.zoomSlider.value, 10)));
    applyManualZoom();
  });
  elements.zoomOutBtn?.addEventListener("click", () => {
    manualZoom = Math.max(50, manualZoom - 25);
    applyManualZoom();
  });
  elements.zoomInBtn?.addEventListener("click", () => {
    manualZoom = Math.min(800, manualZoom + 25);
    applyManualZoom();
  });

  const downloadBtn = document.getElementById("download-btn");
  if (downloadBtn) downloadBtn.addEventListener("click", downloadResult);

  updateButtons();
});
