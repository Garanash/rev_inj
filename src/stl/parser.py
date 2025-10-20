from __future__ import annotations

import os
import struct
from typing import BinaryIO, Iterable, List, Tuple, Optional

Vector3 = Tuple[float, float, float]


class STLFormatError(Exception):
    pass


def _is_binary_stl(fp: BinaryIO) -> bool:
    head = fp.read(512)
    if len(head) < 84:
        return False
    # Binary STL: 80-byte header + 4-byte uint32 count
    try:
        count = struct.unpack_from('<I', head, 80)[0]
    except struct.error:
        return False
    # Heuristic: file size must match 84 + 50*count
    try:
        fp.seek(0, os.SEEK_END)
        size = fp.tell()
        fp.seek(0)
    except Exception:
        return False
    return size == 84 + 50 * count


def parse_stl(path: str) -> Tuple[List[Tuple[Vector3, Vector3, Vector3]], Optional[List[Vector3]]]:
    """
    Возвращает (triangles, normals) из STL. Для ASCII нормали читаются из строк normal,
    для бинарного — из записей граней. Если нормали невалидны, вычисляются пользователем позже.
    """
    with open(path, 'rb') as fp:
        if _is_binary_stl(fp):
            return _parse_binary(fp)
        fp.seek(0)
        return _parse_ascii(fp)


def _parse_binary(fp: BinaryIO) -> Tuple[List[Tuple[Vector3, Vector3, Vector3]], List[Vector3]]:
    header = fp.read(80)
    face_count = struct.unpack('<I', fp.read(4))[0]
    triangles: List[Tuple[Vector3, Vector3, Vector3]] = []
    normals: List[Vector3] = []
    for _ in range(face_count):
        data = fp.read(50)
        if len(data) != 50:
            raise STLFormatError('Unexpected EOF in binary STL')
        nx, ny, nz, *coords = struct.unpack('<12fH', data)
        v1 = (coords[0], coords[1], coords[2])
        v2 = (coords[3], coords[4], coords[5])
        v3 = (coords[6], coords[7], coords[8])
        triangles.append((v1, v2, v3))
        normals.append((nx, ny, nz))
    return triangles, normals


def _parse_ascii(fp: BinaryIO) -> Tuple[List[Tuple[Vector3, Vector3, Vector3]], Optional[List[Vector3]]]:
    def to_float_triplet(parts: List[str]) -> Vector3:
        return (float(parts[0]), float(parts[1]), float(parts[2]))

    triangles: List[Tuple[Vector3, Vector3, Vector3]] = []
    normals: List[Vector3] = []
    current: List[Vector3] = []
    current_normal: Optional[Vector3] = None

    for raw in fp.read().decode('utf-8', errors='ignore').splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split()
        head = parts[0].lower()
        if head == 'facet' and len(parts) >= 5 and parts[1].lower() == 'normal':
            current_normal = to_float_triplet(parts[2:5])
        elif head == 'vertex' and len(parts) >= 4:
            current.append(to_float_triplet(parts[1:4]))
        elif head == 'endfacet':
            if len(current) != 3:
                raise STLFormatError('Facet does not contain exactly 3 vertices')
            triangles.append((current[0], current[1], current[2]))
            normals.append(current_normal if current_normal else (0.0, 0.0, 0.0))
            current = []
            current_normal = None
    return triangles, (normals if normals else None)


