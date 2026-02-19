# align.py

import cv2
import numpy as np


def align_from_points(
    target_gray: np.ndarray,
    base_points: np.ndarray,
    target_points: np.ndarray,
    base_shape: tuple[int, int],
) -> tuple[np.ndarray, np.ndarray]:
    """
    Align target_gray onto base using manually specified point correspondences.

    Parameters
    ----------
    target_gray : np.ndarray
        Grayscale target image (source for the warp).
    base_points : np.ndarray
        Nx2 array of points in base image coordinates (destination).
    target_points : np.ndarray
        Nx2 array of corresponding points in target image coordinates (source).
    base_shape : tuple[int, int]
        (height, width) of the base image (output dimensions).

    Returns
    -------
    aligned : np.ndarray
        Target warped to align with base.
    H : np.ndarray
        3x3 homography matrix.
    """
    if len(base_points) < 4 or len(target_points) < 4:
        raise ValueError("At least 4 point pairs required for homography.")

    src_pts = np.float32(target_points).reshape(-1, 1, 2)
    dst_pts = np.float32(base_points).reshape(-1, 1, 2)

    H, _ = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, ransacReprojThreshold=5.0)
    if H is None:
        H, _ = cv2.findHomography(src_pts, dst_pts, 0)
    if H is None:
        raise ValueError("Could not compute homography from points. Check that points are not collinear.")

    h, w = base_shape
    aligned = cv2.warpPerspective(
        target_gray,
        H,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    return aligned, H


def _ecc_fallback(base_gray: np.ndarray, target_gray: np.ndarray):
    """
    Fallback alignment using ECC with an affine transform.
    """
    h, w = base_gray.shape[:2]

    if target_gray.shape[:2] != (h, w):
        tgt = cv2.resize(target_gray, (w, h), interpolation=cv2.INTER_LINEAR)
    else:
        tgt = target_gray.copy()

    im1 = base_gray.astype(np.float32) / 255.0
    im2 = tgt.astype(np.float32) / 255.0

    warp_mode = cv2.MOTION_AFFINE
    warp_matrix = np.eye(2, 3, dtype=np.float32)

    criteria = (
        cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
        100,
        1e-4,
    )

    try:
        cc, warp_matrix = cv2.findTransformECC(
            im1, im2, warp_matrix, warp_mode, criteria
        )

        aligned = cv2.warpAffine(
            tgt,
            warp_matrix,
            (w, h),
            flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )

        H = np.eye(3, dtype=np.float32)
        H[:2, :3] = warp_matrix
        return aligned, H
    except cv2.error:
        H = np.eye(3, dtype=np.float32)
        return tgt, H


def align_images(
    base_gray: np.ndarray,
    target_gray: np.ndarray,
    min_matches: int = 40,
    ratio_thresh: float = 0.75,
):
    """
    Align target_gray onto base_gray using AKAZE features + RANSAC homography.
    Falls back to ECC affine if feature matching fails.
    """
    h, w = base_gray.shape[:2]

    akaze = cv2.AKAZE_create()
    kp1, des1 = akaze.detectAndCompute(base_gray, None)
    kp2, des2 = akaze.detectAndCompute(target_gray, None)

    if des1 is None or des2 is None or len(kp1) < 10 or len(kp2) < 10:
        return _ecc_fallback(base_gray, target_gray)

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    matches = bf.knnMatch(des2, des1, k=2)

    good = []
    for m, n in matches:
        if m.distance < ratio_thresh * n.distance:
            good.append(m)

    if len(good) < min_matches:
        return _ecc_fallback(base_gray, target_gray)

    src_pts = np.float32([kp2[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp1[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)

    H, inlier_mask = cv2.findHomography(
        src_pts, dst_pts, cv2.RANSAC, ransacReprojThreshold=1.5
    )

    def _invalid_H(H_mat, mask):
        if H_mat is None:
            return True
        if not np.all(np.isfinite(H_mat)):
            return True
        det = np.linalg.det(H_mat)
        if det <= 0 or det < 0.1 or det > 10:
            return True
        if mask is None:
            return True
        if int(mask.sum()) < 0.7 * min_matches:
            return True
        return False

    if _invalid_H(H, inlier_mask):
        return _ecc_fallback(base_gray, target_gray)

    aligned = cv2.warpPerspective(
        target_gray,
        H,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )

    return aligned, H
