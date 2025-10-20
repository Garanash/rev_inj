from __future__ import annotations

from typing import List, Tuple

# OpenCascade / pythonocc-core
from OCC.Core.gp import gp_Pnt
from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeFace,
)
from OCC.Core.BRep import BRep_Builder
from OCC.Core.TopAbs import TopAbs_SHELL
from OCC.Core.TopoDS import TopoDS_Compound, TopoDS_Shell, TopoDS_Solid
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
from OCC.Core.BRepClass3d import BRepClass3d_SolidClassifier
from OCC.Core.ShapeFix import ShapeFix_Shell, ShapeFix_Solid
from OCC.Core.BRepLib import breplib_BuildCurves3d
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Sewing
from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCC.Core.IFSelect import IFSelect_RetDone

Vector3 = Tuple[float, float, float]


def _make_face_from_triangle(v1: Vector3, v2: Vector3, v3: Vector3):
    poly = BRepBuilderAPI_MakePolygon()
    poly.Add(gp_Pnt(v1[0], v1[1], v1[2]))
    poly.Add(gp_Pnt(v2[0], v2[1], v2[2]))
    poly.Add(gp_Pnt(v3[0], v3[1], v3[2]))
    poly.Close()
    wire = poly.Wire()
    face = BRepBuilderAPI_MakeFace(wire, True).Face()
    return face


def write_step(path: str, vertices: List[Vector3], faces: List[Tuple[int, int, int]]) -> None:
    """
    Создает faceted B-Rep STEP (каждый треугольник → планарная грань), затем сшивает оболочку.
    Важно: из STL невозможно восстановить точные NURBS — получится фасеточная B-Rep-модель.
    """
    # Сборка граней в оболочку через Sewing
    sewing = BRepBuilderAPI_Sewing(1.0e-7, True, True, True, True)
    for i1, i2, i3 in faces:
        f = _make_face_from_triangle(vertices[i1], vertices[i2], vertices[i3])
        sewing.Add(f)
    sewing.Perform()
    sewed_shape = sewing.SewedShape()

    # Попытка привести к оболочке/твёрдому телу
    shell_fix = ShapeFix_Shell()
    shell_fix.Init(sewed_shape)
    shell_fix.Perform()
    fixed_shell_shape = shell_fix.Shell()

    # Сформировать solid если оболочка замкнута
    solid_shape = None
    if not fixed_shell_shape.IsNull():
        mk_solid = BRepBuilderAPI_MakeSolid()
        mk_solid.Add(fixed_shell_shape)
        if mk_solid.IsDone():
            solid = mk_solid.Solid()
            sf_solid = ShapeFix_Solid(solid)
            sf_solid.Perform()
            solid_shape = sf_solid.Solid()

    writer = STEPControl_Writer()
    shape_to_write = solid_shape if solid_shape is not None else fixed_shell_shape if not fixed_shell_shape.IsNull() else sewed_shape
    status = writer.Transfer(shape_to_write, STEPControl_AsIs)
    if status != IFSelect_RetDone:
        raise RuntimeError("STEP transfer failed")
    status = writer.Write(path)
    if status != IFSelect_RetDone:
        raise RuntimeError("STEP write failed")


