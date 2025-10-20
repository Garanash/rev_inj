from __future__ import annotations

from typing import List, Tuple, Optional, Dict, Any
import random
import math
import numpy as np

Vector3 = Tuple[float, float, float]


def _to_np(points: List[Vector3]) -> np.ndarray:
    return np.asarray(points, dtype=float)


def fit_plane(points: List[Vector3]) -> Tuple[np.ndarray, float]:
    """
    Возвращает (normal, d) для уравнения плоскости n.x + d = 0 (||n||=1)
    Метод: PCA (SVD) по точкам.
    """
    P = _to_np(points)
    centroid = P.mean(axis=0)
    U, S, Vt = np.linalg.svd(P - centroid)
    normal = Vt[-1, :]
    normal = normal / np.linalg.norm(normal)
    d = -float(np.dot(normal, centroid))
    return normal, d


def plane_distance(normal: np.ndarray, d: float, p: Vector3) -> float:
    return abs(float(np.dot(normal, np.asarray(p)) + d))


def ransac_plane(
    points: List[Vector3],
    *,
    iterations: int = 200,
    inlier_threshold: float = 1e-3,
    min_inliers: int = 50,
) -> Optional[Dict[str, Any]]:
    if len(points) < 3:
        return None
    best: Optional[Dict[str, Any]] = None
    for _ in range(iterations):
        sample = random.sample(points, 3)
        n = np.cross(np.subtract(sample[1], sample[0]), np.subtract(sample[2], sample[0]))
        if np.linalg.norm(n) < 1e-12:
            continue
        n = n / np.linalg.norm(n)
        d = -float(np.dot(n, np.asarray(sample[0])))
        inliers = [p for p in points if plane_distance(n, d, p) <= inlier_threshold]
        if len(inliers) >= (best.get('count', 0) if best else 0) and len(inliers) >= min_inliers:
            # уточняем через PCA по инлайнерам
            n_refined, d_refined = fit_plane(inliers)
            best = {
                'type': 'plane',
                'normal': n_refined,
                'd': d_refined,
                'inliers': inliers,
                'count': len(inliers),
            }
    return best


def ransac_cylinder(
    points: List[Vector3],
    *,
    iterations: int = 400,
    inlier_threshold: float = 2e-3,
    min_inliers: int = 80,
) -> Optional[Dict[str, Any]]:
    """
    Простейшая подгонка кругового цилиндра: ось цилиндра через PCA (главное направление),
    радиус — среднее расстояние до оси; проверка инлайнеров.
    Подходит для достаточно «чистых» цилиндров из STL.
    """
    if len(points) < 10:
        return None
    P = _to_np(points)
    centroid = P.mean(axis=0)
    U, S, Vt = np.linalg.svd(P - centroid)
    axis = Vt[0, :]  # направление наибольшей дисперсии
    axis = axis / np.linalg.norm(axis)

    # расстояние точки до оси
    def dist_to_axis(p: np.ndarray) -> float:
        ap = p - centroid
        proj_len = np.dot(ap, axis)
        proj = axis * proj_len
        radial = ap - proj
        return float(np.linalg.norm(radial))

    radial_dist = np.asarray([dist_to_axis(p) for p in P])
    radius = float(np.median(radial_dist))
    inliers_mask = np.abs(radial_dist - radius) <= inlier_threshold
    inliers = P[inliers_mask]
    if inliers.shape[0] < min_inliers:
        return None
    return {
        'type': 'cylinder',
        'axis_point': centroid,
        'axis_dir': axis,
        'radius': radius,
        'inliers': inliers.tolist(),
        'count': int(inliers.shape[0]),
    }


