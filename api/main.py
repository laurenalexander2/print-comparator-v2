"""
FastAPI backend for Print Comparator v2.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
FRONTEND = ROOT / "frontend"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import cv2
import numpy as np
import base64
import json
from typing import Optional

from preprocess import preprocess
from align import align_images, align_from_points
from diffmaps import create_overlay, compute_diff_mask, color_overlay_two
from utils import bgr_to_rgb

app = FastAPI(title="Print Comparator v2")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static files
if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")


def _decode_image(file: UploadFile) -> np.ndarray:
    data = file.file.read()
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Failed to decode image")
    return img


def _encode_image_b64(img: np.ndarray, fmt: str = "png") -> str:
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    elif img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    _, buf = cv2.imencode(f".{fmt}", img)
    return base64.b64encode(buf).decode("utf-8")


def _compute_outputs(base_gray: np.ndarray, aligned_target: np.ndarray, mask_thresh: int = 30):
    """Compute overlay, tonal diff, mask, tonal overlay."""
    color_overlay = color_overlay_two(base_gray, aligned_target)
    diff = cv2.absdiff(base_gray, aligned_target)
    tonal_diff = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX)
    _, mask = cv2.threshold(diff, mask_thresh, 255, cv2.THRESH_BINARY)
    tonal_overlay = create_overlay(base_gray, mask, alpha=0.5)
    return {
        "color_overlay": color_overlay,
        "tonal_diff": cv2.cvtColor(tonal_diff, cv2.COLOR_GRAY2RGB),
        "mask": cv2.cvtColor(mask, cv2.COLOR_GRAY2RGB),
        "tonal_overlay": tonal_overlay,
    }


@app.get("/")
async def index():
    """Serve the main frontend page."""
    index_path = FRONTEND / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {"message": "Print Comparator v2 API. Serve frontend from /static or build."}


@app.post("/api/load")
async def load_images(
    base: UploadFile = File(...),
    target: UploadFile = File(...),
    max_width: int = Form(2000),
):
    """
    Load and preprocess images without aligning.
    Returns base, target, and dimensions for manual alignment (click-to-place).
    """
    base_bgr = _decode_image(base)
    target_bgr = _decode_image(target)

    base_gray = preprocess(base_bgr, max_width=max_width)
    target_gray = preprocess(target_bgr, max_width=max_width)

    h, w = base_gray.shape[:2]
    base_rgb = cv2.resize(
        cv2.cvtColor(base_bgr, cv2.COLOR_BGR2RGB), (w, h), interpolation=cv2.INTER_AREA
    )
    target_rgb = cv2.resize(
        cv2.cvtColor(target_bgr, cv2.COLOR_BGR2RGB),
        (target_gray.shape[1], target_gray.shape[0]),
        interpolation=cv2.INTER_AREA,
    )

    return {
        "base_size": {"w": w, "h": h},
        "target_size": {"w": target_gray.shape[1], "h": target_gray.shape[0]},
        "base": _encode_image_b64(base_rgb),
        "target": _encode_image_b64(target_rgb),
    }


@app.post("/api/align/auto")
async def align_auto(
    base: UploadFile = File(...),
    target: UploadFile = File(...),
    max_width: int = Form(2000),
    mask_thresh: int = Form(30),
):
    """Auto-align using AKAZE + RANSAC + ECC fallback."""
    base_bgr = _decode_image(base)
    target_bgr = _decode_image(target)

    base_gray = preprocess(base_bgr, max_width=max_width)
    target_gray = preprocess(target_bgr, max_width=max_width)

    aligned_target, H = align_images(base_gray, target_gray)
    outputs = _compute_outputs(base_gray, aligned_target, mask_thresh)

    base_rgb = cv2.cvtColor(base_bgr, cv2.COLOR_BGR2RGB)
    target_rgb = cv2.cvtColor(target_bgr, cv2.COLOR_BGR2RGB)
    h, w = base_gray.shape[:2]
    base_rgb = cv2.resize(base_rgb, (w, h), interpolation=cv2.INTER_AREA)
    target_rgb = cv2.resize(target_rgb, (w, h), interpolation=cv2.INTER_AREA)

    return {
        "base_size": {"w": w, "h": h},
        "target_size": {"w": target_gray.shape[1], "h": target_gray.shape[0]},
        "base": _encode_image_b64(base_rgb),
        "target": _encode_image_b64(target_rgb),
        "aligned_target": _encode_image_b64(aligned_target),
        "color_overlay": _encode_image_b64(outputs["color_overlay"]),
        "tonal_diff": _encode_image_b64(outputs["tonal_diff"]),
        "mask": _encode_image_b64(outputs["mask"]),
        "tonal_overlay": _encode_image_b64(outputs["tonal_overlay"]),
    }


@app.post("/api/align/manual")
async def align_manual(
    base: UploadFile = File(...),
    target: UploadFile = File(...),
    points: str = Form(...),
    max_width: int = Form(2000),
    mask_thresh: int = Form(30),
):
    """
    Align using manually specified point correspondences.
    points: JSON string like {"base_points": [[x,y],...], "target_points": [[x,y],...]}
    """
    base_bgr = _decode_image(base)
    target_bgr = _decode_image(target)

    base_gray = preprocess(base_bgr, max_width=max_width)
    target_gray = preprocess(target_bgr, max_width=max_width)

    try:
        data = json.loads(points)
        base_pts = np.array(data["base_points"], dtype=np.float32)
        target_pts = np.array(data["target_points"], dtype=np.float32)
    except (json.JSONDecodeError, KeyError) as e:
        raise HTTPException(status_code=400, detail=f"Invalid points format: {e}")

    if len(base_pts) < 4 or len(target_pts) < 4:
        raise HTTPException(status_code=400, detail="At least 4 point pairs required")

    base_shape = base_gray.shape[:2]
    try:
        aligned_target, H = align_from_points(
            target_gray, base_pts, target_pts, base_shape
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    outputs = _compute_outputs(base_gray, aligned_target, mask_thresh)

    base_rgb = cv2.cvtColor(base_bgr, cv2.COLOR_BGR2RGB)
    target_rgb = cv2.cvtColor(target_bgr, cv2.COLOR_BGR2RGB)
    h, w = base_gray.shape[:2]
    base_rgb = cv2.resize(base_rgb, (w, h), interpolation=cv2.INTER_AREA)
    target_rgb = cv2.resize(target_rgb, (w, h), interpolation=cv2.INTER_AREA)

    return {
        "base_size": {"w": w, "h": h},
        "target_size": {"w": target_gray.shape[1], "h": target_gray.shape[0]},
        "base": _encode_image_b64(base_rgb),
        "target": _encode_image_b64(target_rgb),
        "aligned_target": _encode_image_b64(aligned_target),
        "color_overlay": _encode_image_b64(outputs["color_overlay"]),
        "tonal_diff": _encode_image_b64(outputs["tonal_diff"]),
        "mask": _encode_image_b64(outputs["mask"]),
        "tonal_overlay": _encode_image_b64(outputs["tonal_overlay"]),
    }


def _generate_demo_images():
    """Generate synthetic print-like images for demo."""
    w, h = 600, 450
    base = np.ones((h, w), dtype=np.uint8) * 220
    target = base.copy()
    # Add some "print" marks
    cv2.rectangle(base, (100, 100), (500, 350), 80, 2)
    cv2.circle(base, (300, 225), 80, 60, 2)
    cv2.line(base, (150, 200), (450, 250), 90, 1)
    target = base.copy()
    cv2.rectangle(target, (105, 105), (505, 355), 70, 2)
    cv2.circle(target, (305, 230), 82, 50, 2)
    cv2.line(target, (155, 205), (455, 255), 85, 1)
    base_bgr = cv2.cvtColor(base, cv2.COLOR_GRAY2BGR)
    target_bgr = cv2.cvtColor(target, cv2.COLOR_GRAY2BGR)
    return base_bgr, target_bgr


@app.get("/api/demo")
async def get_demo():
    """Get demo comparison with synthetic images (works without any examples folder)."""
    base_bgr, target_bgr = _generate_demo_images()
    base_gray = preprocess(base_bgr, max_width=2000)
    target_gray = preprocess(target_bgr, max_width=2000)
    aligned_target, _ = align_images(base_gray, target_gray)
    outputs = _compute_outputs(base_gray, aligned_target)
    h, w = base_gray.shape[:2]
    base_rgb = cv2.resize(
        cv2.cvtColor(base_bgr, cv2.COLOR_BGR2RGB), (w, h), interpolation=cv2.INTER_AREA
    )
    target_rgb = cv2.resize(
        cv2.cvtColor(target_bgr, cv2.COLOR_BGR2RGB), (w, h), interpolation=cv2.INTER_AREA
    )
    return {
        "base_size": {"w": w, "h": h},
        "target_size": {"w": target_gray.shape[1], "h": target_gray.shape[0]},
        "base": _encode_image_b64(base_rgb),
        "target": _encode_image_b64(target_rgb),
        "aligned_target": _encode_image_b64(aligned_target),
        "color_overlay": _encode_image_b64(outputs["color_overlay"]),
        "tonal_diff": _encode_image_b64(outputs["tonal_diff"]),
        "mask": _encode_image_b64(outputs["mask"]),
        "tonal_overlay": _encode_image_b64(outputs["tonal_overlay"]),
    }


@app.get("/api/examples")
async def list_examples():
    """List available example pairs. Always includes 'demo'."""
    examples_dir = ROOT / "examples"
    out = [{"id": "demo", "base": "demo", "target": "Synthetic demo images"}]
    if examples_dir.exists():
        IMG_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
        for d in sorted(examples_dir.iterdir(), key=lambda p: p.name.lower()):
            if not d.is_dir():
                continue
            imgs = sorted(
                [p for p in d.iterdir() if p.suffix.lower() in IMG_EXTS],
                key=lambda p: p.name.lower(),
            )
            if len(imgs) == 2:
                out.append({"id": d.name, "base": imgs[0].name, "target": imgs[1].name})
    return {"examples": out}


@app.get("/api/examples/{example_id}")
async def get_example(example_id: str):
    """Get base and target images for an example pair."""
    if example_id == "demo":
        return await get_demo()
    examples_dir = ROOT / "examples" / example_id
    if not examples_dir.exists() or not examples_dir.is_dir():
        raise HTTPException(status_code=404, detail="Example not found")

    IMG_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
    imgs = sorted(
        [p for p in examples_dir.iterdir() if p.suffix.lower() in IMG_EXTS],
        key=lambda p: p.name.lower(),
    )
    if len(imgs) != 2:
        raise HTTPException(status_code=404, detail="Example must have exactly 2 images")

    base_bgr = cv2.imread(str(imgs[0]))
    target_bgr = cv2.imread(str(imgs[1]))
    if base_bgr is None or target_bgr is None:
        raise HTTPException(status_code=500, detail="Failed to read example images")

    base_gray = preprocess(base_bgr, max_width=2000)
    target_gray = preprocess(target_bgr, max_width=2000)

    aligned_target, _ = align_images(base_gray, target_gray)
    outputs = _compute_outputs(base_gray, aligned_target)

    h, w = base_gray.shape[:2]
    base_rgb = cv2.resize(
        cv2.cvtColor(base_bgr, cv2.COLOR_BGR2RGB), (w, h), interpolation=cv2.INTER_AREA
    )
    target_rgb = cv2.resize(
        cv2.cvtColor(target_bgr, cv2.COLOR_BGR2RGB), (w, h), interpolation=cv2.INTER_AREA
    )

    return {
        "base_size": {"w": w, "h": h},
        "target_size": {"w": target_gray.shape[1], "h": target_gray.shape[0]},
        "base": _encode_image_b64(base_rgb),
        "target": _encode_image_b64(target_rgb),
        "aligned_target": _encode_image_b64(aligned_target),
        "color_overlay": _encode_image_b64(outputs["color_overlay"]),
        "tonal_diff": _encode_image_b64(outputs["tonal_diff"]),
        "mask": _encode_image_b64(outputs["mask"]),
        "tonal_overlay": _encode_image_b64(outputs["tonal_overlay"]),
    }
