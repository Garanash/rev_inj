from __future__ import annotations

import argparse
from typing import Optional, List, Tuple

from stl.parser import parse_stl
from exporters.obj import write_obj
from exporters.step import write_step
from m3d.model import (
    M3DModel,
    weld_vertices,
    compute_triangle_normal,
    center_vertices,
    scale_vertices,
)


def convert(
    stl_path: str,
    out_path: str,
    *,
    units: str = "unitless",
    weld_tolerance: float = 0.0,
    recompute_normals: bool = False,
    scale: float = 1.0,
    center: bool = False,
    format: str = "m3d",
) -> None:
    triangles, normals = parse_stl(stl_path)

    vertices, faces = weld_vertices(triangles, tolerance=weld_tolerance)

    if scale and scale != 1.0:
        vertices = scale_vertices(vertices, scale)

    if center:
        vertices = center_vertices(vertices)

    if recompute_normals or normals is None:
        normals = []
        for i1, i2, i3 in faces:
            v1, v2, v3 = vertices[i1], vertices[i2], vertices[i3]
            normals.append(compute_triangle_normal(v1, v2, v3))

    fmt = format.lower()
    if fmt == "obj":
        write_obj(out_path, vertices, faces)
        return
    elif fmt == "step":
        write_step(out_path, vertices, faces)
        return
    else:
        model = M3DModel(
            vertices=vertices,
            faces=faces,
            normals=normals,
            units=units,
            metadata={"source": stl_path},
        )
        model.save(out_path, indent=2)


def _cli():
    p = argparse.ArgumentParser(description="Convert STL to editable M3D (JSON)")
    p.add_argument('stl', help='Входной STL (ascii или binary)')
    p.add_argument('out', help='Выходной файл (.m3d или .obj)')
    p.add_argument('--units', default='unitless', help='Единицы измерения (mm, cm, m, in, etc)')
    p.add_argument('--weld', type=float, default=0.0, help='Слияние вершин с допуском (например 1e-6)')
    p.add_argument('--recompute-normals', action='store_true', help='Пересчитать нормали')
    p.add_argument('--scale', type=float, default=1.0, help='Масштаб')
    p.add_argument('--center', action='store_true', help='Центрировать модель по AABB')
    p.add_argument('--format', choices=['m3d', 'obj', 'step'], default='m3d', help='Формат выхода')
    args = p.parse_args()
    convert(
        args.stl,
        args.out,
        units=args.units,
        weld_tolerance=args.weld,
        recompute_normals=args.recompute_normals,
        scale=args.scale,
        center=args.center,
        format=args.format,
    )


if __name__ == '__main__':
    _cli()


