/**
 * Click-to-place alignment: collect corresponding point pairs.
 * Alternating mode: click base, then target, then base, then target...
 */
const AlignmentCollector = {
  basePoints: [],
  targetPoints: [],
  nextClick: "base",
  baseImg: null,
  targetImg: null,
  baseWrapper: null,
  targetWrapper: null,
  onPointsChange: null,

  init(baseImgId, targetImgId, baseWrapperId, targetWrapperId) {
    this.baseImg = document.getElementById(baseImgId);
    this.targetImg = document.getElementById(targetImgId);
    this.baseWrapper = document.getElementById(baseWrapperId);
    this.targetWrapper = document.getElementById(targetWrapperId);
    this.basePoints = [];
    this.targetPoints = [];
    this.nextClick = "base";
    this._bindClicks();
  },

  _bindClicks() {
    if (!this.baseImg || !this.targetImg || !this.baseWrapper || !this.targetWrapper) return;
    // Attach to img so we only get clicks on the image
    this.baseImg.onclick = (e) => { e.stopPropagation(); this._handleClick(e, "base"); };
    this.targetImg.onclick = (e) => { e.stopPropagation(); this._handleClick(e, "target"); };
    this.baseImg.style.cursor = "crosshair";
    this.targetImg.style.cursor = "crosshair";
  },

  _handleClick(e, which) {
    if (which !== this.nextClick) return;

    const img = which === "base" ? this.baseImg : this.targetImg;
    const wrapper = which === "base" ? this.baseWrapper : this.targetWrapper;
    if (!img || !img.src) return;

    // Use offsetX/offsetY - they're relative to the img when we click on it
    const relX = e.offsetX;
    const relY = e.offsetY;

    const nw = img.naturalWidth || img.clientWidth || 1;
    const nh = img.naturalHeight || img.clientHeight || 1;
    const cw = img.clientWidth || 1;
    const ch = img.clientHeight || 1;
    const scaleX = nw / cw;
    const scaleY = nh / ch;

    const x = Math.round(relX * scaleX);
    const y = Math.round(relY * scaleY);

    const wrapperRect = wrapper.getBoundingClientRect();
    const pctX = (wrapperRect.width > 0) ? ((e.clientX - wrapperRect.left) / wrapperRect.width) * 100 : 50;
    const pctY = (wrapperRect.height > 0) ? ((e.clientY - wrapperRect.top) / wrapperRect.height) * 100 : 50;

    if (which === "base") {
      this.basePoints.push([x, y]);
      this._addMarker(wrapper, pctX, pctY, this.basePoints.length);
      this.nextClick = "target";
    } else {
      this.targetPoints.push([x, y]);
      this._addMarker(wrapper, pctX, pctY, this.targetPoints.length);
      this.nextClick = "base";
    }

    this._notify();
  },

  _addMarker(wrapper, pctX, pctY, label) {
    const marker = document.createElement("div");
    marker.className = "point-marker";
    marker.textContent = label;
    marker.style.left = `${pctX}%`;
    marker.style.top = `${pctY}%`;
    marker.style.transform = "translate(-50%, -50%)";
    marker.style.position = "absolute";
    marker.style.pointerEvents = "none";
    wrapper.appendChild(marker);
  },

  _notify() {
    if (this.onPointsChange) {
      this.onPointsChange(this.basePoints.length, this.targetPoints.length);
    }
  },

  getPoints() {
    return {
      base_points: this.basePoints,
      target_points: this.targetPoints,
    };
  },

  clear() {
    this.basePoints = [];
    this.targetPoints = [];
    this.nextClick = "base";
    this._clearMarkers(this.baseWrapper);
    this._clearMarkers(this.targetWrapper);
    this._notify();
  },

  _clearMarkers(wrapper) {
    if (!wrapper) return;
    const markers = wrapper.querySelectorAll(".point-marker");
    markers.forEach((m) => m.remove());
  },

  hasEnoughPoints() {
    return this.basePoints.length >= 4 && this.targetPoints.length >= 4;
  },

  getPointCount() {
    return { base: this.basePoints.length, target: this.targetPoints.length };
  },
};
