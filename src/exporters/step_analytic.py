from __future__ import annotations

from typing import List, Tuple
import numpy as np

from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Ax2, gp_Ax1
from OCC.Core.Geom import Geom_Plane, Geom_CylindricalSurface
from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeFace,
)
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Sewing
from OCC.Core.ShapeFix import ShapeFix_Shell, ShapeFix_Solid
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
from OCC.Core.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCC.Core.IFSelect import IFSelect_RetDone

Vector3 = Tuple[float, float, float]


def write_step_analytic(path: str, planes: List[dict], cylinders: List[dict]) -> None:
    sewing = BRepBuilderAPI_Sewing(1.0e-7, True, True, True, True)

    for pl in planes:
        n = pl['normal']
        d = pl['d']
        # построим ограниченную грань по облаку точек (биндинг упрощен — плоскость + большая рамка)
        geom = Geom_Plane(gp_Pnt(0, 0, -d/float(n[2]) if abs(float(n[2]))>1e-12 else 0.0), gp_Dir(n[0], n[1], n[2]))
        face = BRepBuilderAPI_MakeFace(geom, -1e3, 1e3, -1e3, 1e3, 1.0e-7).Face()
        sewing.Add(face)

    for cy in cylinders:
        axp = cy['axis_point']
        axd = cy['axis_dir']
        r = cy['radius']
        surf = Geom_CylindricalSurface(gp_Ax3:=None)
        # OpenCascade требует ось цилиндра Ax3; в pythonocc создадим Ax2 на оси и зададим цилиндр
        ax2 = gp_Ax2(gp_Pnt(*axp), gp_Dir(*axd))
        cyl = Geom_CylindricalSurface(ax2, float(r))
        face = BRepBuilderAPI_MakeFace(cyl, -1e3, 1e3, -1e3, 1e3, 1.0e-7).Face()
        sewing.Add(face)

    sewing.Perform()
    shape = sewing.SewedShape()

    sfsh = ShapeFix_Shell()
    sfsh.Init(shape)
    sfsh.Perform()
    shell = sfsh.Shell()

    mk = BRepBuilderAPI_MakeSolid()
    if not shell.IsNull():
        mk.Add(shell)
    solid = mk.Solid() if mk.IsDone() else shape

    writer = STEPControl_Writer()
    writer.Transfer(solid, STEPControl_AsIs)
    if writer.Write(path) != IFSelect_RetDone:
        raise RuntimeError('STEP write failed')


