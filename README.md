# Print Comparator v2

Computer-vision print comparison with **auto** and **manual** alignment. Built with FastAPI + vanilla JS.

Successor to [ai_state_detector_full](https://github.com/laurenalexander2/ai_state_detector_full) with full control over the UI, including click-to-place manual alignment.

## Features

- **Auto alignment**: AKAZE features + RANSAC homography, ECC fallback
- **Manual alignment**: Click 4+ corresponding points on base and target for precise control
- Color overlay, tonal difference, binary mask, tonal overlay
- Download comparison as PNG

## Setup

```bash
cd print-comparator-v2
python -m venv .venv
source .venv/bin/activate   # or `.venv\Scripts\activate` on Windows
pip install -r requirements.txt
```

## Run

```bash
uvicorn api.main:app --reload
```

Open http://127.0.0.1:8000

## Project structure

```
print-comparator-v2/
├── src/           # Core logic (align, preprocess, diffmaps, utils)
├── api/           # FastAPI backend
├── frontend/      # Static HTML/CSS/JS
├── examples/      # Optional: folders with base + target image pairs
└── requirements.txt
```

## Examples

Add example pairs under `examples/<name>/` with two images each (alphabetically first = base, second = target). Supported: jpg, png, tif, tiff.
