from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Tuple, Optional
import json
import math


Vector3 = Tuple[float, float, float]


@dataclass
class M3DModel:
    """
    Простая редактируемая модель в формате .m3d (JSON на диске):
    - vertices: список уникальных вершин (x, y, z)
    - faces: индексы вершин по тройкам (треугольники)
    - normals: нормали по треугольникам (опционально)
    - metadata: произвольные метаданные
    - units: единицы измерения (по умолчанию "unitless")
    """
    vertices: List[Vector3]
    faces: List[Tuple[int, int, int]]
    normals: Optional[List[Vector3]] = None
    metadata: Dict[str, object] = field(default_factory=dict)
    units: str = "unitless"

    def to_json_str(self, indent: int = 2) -> str:
        payload = {
            "m3d_version": 1,
            "units": self.units,
            "vertices": self.vertices,
            "faces": self.faces,
            "normals": self.normals,
            "metadata": self.metadata,
        }
        return json.dumps(payload, ensure_ascii=False, indent=indent)

    @staticmethod
    def from_json_str(data: str) -> "M3DModel":
        payload = json.loads(data)
        return M3DModel(
            vertices=[tuple(map(float, v)) for v in payload.get("vertices", [])],
            faces=[tuple(map(int, f)) for f in payload.get("faces", [])],
            normals=[tuple(map(float, n)) for n in payload.get("normals")] if payload.get("normals") else None,
            metadata=payload.get("metadata", {}),
            units=payload.get("units", "unitless"),
        )

    def save(self, path: str, indent: int = 2) -> None:
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_json_str(indent=indent))


def _round_to_tolerance(value: float, tolerance: float) -> float:
    if tolerance <= 0:
        return value
    return round(value / tolerance) * tolerance


def weld_vertices(
    triangles: List[Tuple[Vector3, Vector3, Vector3]],
    tolerance: float = 0.0,
) -> Tuple[List[Vector3], List[Tuple[int, int, int]]]:
    """
    Объединяет совпадающие вершины с допуском tolerance.
    Возвращает (vertices, faces).
    triangles: список треугольников без нормалей: [(v1, v2, v3), ...]
    """
    vertex_to_index: Dict[Tuple[float, float, float], int] = {}
    vertices: List[Vector3] = []
    faces: List[Tuple[int, int, int]] = []

    def quantize(v: Vector3) -> Tuple[float, float, float]:
        if tolerance <= 0:
            return (v[0], v[1], v[2])
        return (
            _round_to_tolerance(v[0], tolerance),
            _round_to_tolerance(v[1], tolerance),
            _round_to_tolerance(v[2], tolerance),
        )

    for v1, v2, v3 in triangles:
        idxs: List[int] = []
        for v in (v1, v2, v3):
            qv = quantize(v)
            if qv in vertex_to_index:
                idxs.append(vertex_to_index[qv])
            else:
                vertex_to_index[qv] = len(vertices)
                vertices.append(qv)
                idxs.append(vertex_to_index[qv])
        faces.append((idxs[0], idxs[1], idxs[2]))
    return vertices, faces


def compute_triangle_normal(v1: Vector3, v2: Vector3, v3: Vector3) -> Vector3:
    ax, ay, az = v2[0] - v1[0], v2[1] - v1[1], v2[2] - v1[2]
    bx, by, bz = v3[0] - v1[0], v3[1] - v1[1], v3[2] - v1[2]
    nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length == 0:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)


def center_vertices(vertices: List[Vector3]) -> List[Vector3]:
    if not vertices:
        return vertices
    min_x = min(v[0] for v in vertices)
    min_y = min(v[1] for v in vertices)
    min_z = min(v[2] for v in vertices)
    max_x = max(v[0] for v in vertices)
    max_y = max(v[1] for v in vertices)
    max_z = max(v[2] for v in vertices)
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    cz = (min_z + max_z) / 2.0
    return [(v[0] - cx, v[1] - cy, v[2] - cz) for v in vertices]


def scale_vertices(vertices: List[Vector3], factor: float) -> List[Vector3]:
    if factor == 1.0:
        return vertices
    return [(v[0] * factor, v[1] * factor, v[2] * factor) for v in vertices]


