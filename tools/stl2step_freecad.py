import sys

"""
Использование:
  FreeCADCmd.exe tools/stl2step_freecad.py input.stl output.step

Импортирует STL как Mesh, превращает в Shape (треугольные планарные грани), экспортирует STEP.
"""

try:
    import FreeCAD  # noqa: F401
    import Mesh
    import Part
except Exception as e:
    sys.stderr.write(f"FreeCAD Python modules not found: {e}\n")
    sys.exit(1)

if len(sys.argv) < 3:
    print("Usage: FreeCADCmd.exe tools/stl2step_freecad.py input.stl output.step")
    sys.exit(2)

src = sys.argv[1]
dst = sys.argv[2]

mesh = Mesh.Mesh()
mesh.read(src)
shape = Part.Shape()
shape.makeShapeFromMesh(mesh.Topology, 0.1)  # допуск аппроксимации
solid = Part.Solid(Part.Shell(shape.Faces)) if shape.Faces else shape
Part.export([solid], dst)
print(f"Written STEP: {dst}")


