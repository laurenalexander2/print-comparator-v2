import cv2
import numpy as np
from typing import Tuple


def edge_difference(
    base: np.ndarray,
    aligned: np.ndarray,
    low_threshold: int = 80,
    high_threshold: int = 220,
    blur_ksize: int = 5,
) -> np.ndarray:
    if base.shape != aligned.shape:
        raise ValueError("Images must have the same shape for difference computation.")

    base_blur = cv2.GaussianBlur(base, (blur_ksize, blur_ksize), 0)
    aligned_blur = cv2.GaussianBlur(aligned, (blur_ksize, blur_ksize), 0)

    edges1 = cv2.Canny(base_blur, low_threshold, high_threshold)
    edges2 = cv2.Canny(aligned_blur, low_threshold, high_threshold)

    diff = cv2.absdiff(edges1, edges2)
    return diff


def compute_diff_mask(
    base: np.ndarray,
    aligned: np.ndarray,
    use_edges: bool = True
) -> Tuple[np.ndarray, np.ndarray]:
    if base.shape != aligned.shape:
        raise ValueError("Base and aligned images must have the same shape.")

    if use_edges:
        ink1 = cv2.adaptiveThreshold(
            base, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            35, 10
        )
        ink2 = cv2.adaptiveThreshold(
            aligned, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV,
            35, 10
        )

        diff_ink = cv2.bitwise_xor(ink1, ink2)
        kernel = np.ones((3, 3), np.uint8)
        opened = cv2.morphologyEx(diff_ink, cv2.MORPH_OPEN, kernel, iterations=1)

        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(
            opened, connectivity=8
        )
        clean_mask = opened.copy()
        min_area = 30
        for label in range(1, num_labels):
            area = stats[label, cv2.CC_STAT_AREA]
            if area < min_area:
                clean_mask[labels == label] = 0

        norm_diff = clean_mask.copy()
        return norm_diff.astype("uint8"), clean_mask.astype("uint8")

    else:
        diff = cv2.absdiff(base, aligned)
        norm_diff = cv2.normalize(diff, None, 0, 255, cv2.NORM_MINMAX)
        _, mask = cv2.threshold(
            norm_diff, 0, 255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        kernel = np.ones((3, 3), np.uint8)
        clean_mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        return norm_diff.astype("uint8"), clean_mask.astype("uint8")


def create_overlay(
    base: np.ndarray,
    mask: np.ndarray,
    alpha: float = 0.5,
) -> np.ndarray:
    if base.ndim != 2:
        raise ValueError("Base image must be grayscale.")
    if mask.shape != base.shape:
        raise ValueError("Mask must have same shape as base image.")

    base_u8 = base.astype("uint8")
    base_bgr = cv2.cvtColor(base_u8, cv2.COLOR_GRAY2BGR)
    overlay = base_bgr.copy()
    overlay[mask == 255] = (0, 0, 255)
    blended = cv2.addWeighted(overlay, alpha, base_bgr, 1 - alpha, 0)
    return blended


def color_overlay_two(base: np.ndarray, aligned: np.ndarray) -> np.ndarray:
    """
    Base = red, aligned/target = cyan (G+B). Matches original Streamlit make_color_overlay.
    """
    b = base.astype(np.float32) / 255.0
    t = aligned.astype(np.float32) / 255.0
    z = np.zeros_like(b)
    base_rgb = np.stack([b, z, z], axis=2)   # red
    targ_rgb = np.stack([z, t, t], axis=2)  # cyan
    out = np.clip(base_rgb + targ_rgb, 0, 1)
    overlay_rgb = (out * 255).astype(np.uint8)
    return cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR)
