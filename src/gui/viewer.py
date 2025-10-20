from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from typing import List, Tuple, Optional

from PyQt6 import QtWidgets, QtCore, QtGui
from PyQt6.QtWidgets import QFileDialog, QMessageBox
from PyQt6.QtOpenGLWidgets import QOpenGLWidget
from OpenGL import GL

from stl.parser import parse_stl
from m3d.model import M3DModel, compute_triangle_normal
from m3d.model import weld_vertices
from exporters.obj import write_obj
import os
import shutil
import subprocess


Vector3 = Tuple[float, float, float]


@dataclass
class Mesh:
    vertices: List[Vector3]
    faces: List[Tuple[int, int, int]]
    normals: Optional[List[Vector3]]


def load_mesh_from_stl(path: str) -> Mesh:
    triangles, normals = parse_stl(path)
    vertices: List[Vector3] = []
    faces: List[Tuple[int, int, int]] = []
    for tri in triangles:
        base_index = len(vertices)
        vertices.extend([tri[0], tri[1], tri[2]])
        faces.append((base_index, base_index + 1, base_index + 2))
    if normals is None:
        normals = []
        for i1, i2, i3 in faces:
            normals.append(compute_triangle_normal(vertices[i1], vertices[i2], vertices[i3]))
    return Mesh(vertices=vertices, faces=faces, normals=normals)


def load_mesh_from_m3d(path: str) -> Mesh:
    with open(path, 'r', encoding='utf-8') as f:
        model = M3DModel.from_json_str(f.read())
    normals = model.normals
    if normals is None:
        normals = []
        for i1, i2, i3 in model.faces:
            normals.append(
                compute_triangle_normal(model.vertices[i1], model.vertices[i2], model.vertices[i3])
            )
    return Mesh(vertices=model.vertices, faces=model.faces, normals=normals)


class GLMeshWidget(QOpenGLWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mesh: Optional[Mesh] = None
        self.bg_color = (0.08, 0.08, 0.1, 1.0)
        self.rot_x = -20.0
        self.rot_y = 20.0
        self.distance = 3.0
        self.center: Vector3 = (0.0, 0.0, 0.0)
        self._last_pos: Optional[QtCore.QPoint] = None
        self.current_path: Optional[str] = None

    def sizeHint(self):
        return QtCore.QSize(900, 700)

    def initializeGL(self):
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glEnable(GL.GL_CULL_FACE)
        GL.glEnable(GL.GL_LIGHTING)
        GL.glEnable(GL.GL_LIGHT0)
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_POSITION, (1.0, 1.0, 1.0, 0.0))
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_DIFFUSE, (0.95, 0.95, 0.95, 1.0))
        GL.glLightfv(GL.GL_LIGHT0, GL.GL_SPECULAR, (0.3, 0.3, 0.3, 1.0))
        GL.glMaterialfv(GL.GL_FRONT_AND_BACK, GL.GL_AMBIENT_AND_DIFFUSE, (0.7, 0.8, 1.0, 1.0))

    def resizeGL(self, w: int, h: int):
        GL.glViewport(0, 0, w, max(1, h))
        GL.glMatrixMode(GL.GL_PROJECTION)
        GL.glLoadIdentity()
        aspect = w / float(max(1, h))
        self._perspective(45.0, aspect, 0.01, 1000.0)
        GL.glMatrixMode(GL.GL_MODELVIEW)

    def _perspective(self, fovy, aspect, znear, zfar):
        f = 1.0 / math.tan(math.radians(fovy) / 2.0)
        GL.glLoadMatrixf([
            f / aspect, 0, 0, 0,
            0, f, 0, 0,
            0, 0, (zfar + znear) / (znear - zfar), -1,
            0, 0, (2 * zfar * znear) / (znear - zfar), 0,
        ])

    def paintGL(self):
        GL.glClearColor(*self.bg_color)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)

        GL.glLoadIdentity()
        GL.glTranslatef(0.0, 0.0, -self.distance)
        GL.glRotatef(self.rot_x, 1.0, 0.0, 0.0)
        GL.glRotatef(self.rot_y, 0.0, 1.0, 0.0)
        GL.glTranslatef(-self.center[0], -self.center[1], -self.center[2])

        if not self.mesh:
            return

        GL.glBegin(GL.GL_TRIANGLES)
        for face_index, (i1, i2, i3) in enumerate(self.mesh.faces):
            if self.mesh.normals and face_index < len(self.mesh.normals):
                nx, ny, nz = self.mesh.normals[face_index]
                GL.glNormal3f(nx, ny, nz)
            v1, v2, v3 = self.mesh.vertices[i1], self.mesh.vertices[i2], self.mesh.vertices[i3]
            GL.glVertex3f(*v1)
            GL.glVertex3f(*v2)
            GL.glVertex3f(*v3)
        GL.glEnd()

    def set_mesh(self, mesh: Mesh):
        self.mesh = mesh
        self._fit_view()
        self.update()
        # center remains, path handled by MainWindow

    def _fit_view(self):
        if not self.mesh or not self.mesh.vertices:
            return
        xs = [v[0] for v in self.mesh.vertices]
        ys = [v[1] for v in self.mesh.vertices]
        zs = [v[2] for v in self.mesh.vertices]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z, max_z = min(zs), max(zs)
        cx = (min_x + max_x) * 0.5
        cy = (min_y + max_y) * 0.5
        cz = (min_z + max_z) * 0.5
        self.center = (cx, cy, cz)
        size = max(max_x - min_x, max_y - min_y, max_z - min_z)
        self.distance = max(3.0, size * 1.5) if size > 0 else 3.0
        self.rot_x, self.rot_y = -20.0, 20.0

    def mousePressEvent(self, event: QtGui.QMouseEvent):
        self._last_pos = event.position().toPoint()

    def mouseMoveEvent(self, event: QtGui.QMouseEvent):
        if self._last_pos is None:
            return
        pos = event.position().toPoint()
        dx = pos.x() - self._last_pos.x()
        dy = pos.y() - self._last_pos.y()
        if event.buttons() & QtCore.Qt.MouseButton.LeftButton:
            self.rot_x += dy * 0.5
            self.rot_y += dx * 0.5
            self.update()
        elif event.buttons() & QtCore.Qt.MouseButton.RightButton:
            # панорамирование
            self.center = (
                self.center[0] - dx * 0.005 * self.distance,
                self.center[1] + dy * 0.005 * self.distance,
                self.center[2],
            )
            self.update()
        self._last_pos = pos

    def wheelEvent(self, event: QtGui.QWheelEvent):
        delta = event.angleDelta().y() / 120.0
        factor = 0.9 if delta > 0 else 1.1
        self.distance = max(0.1, self.distance * factor)
        self.update()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("STL/M3D Viewer")
        self.viewer = GLMeshWidget(self)
        self.setCentralWidget(self.viewer)
        self._build_menu()
        self._build_toolbar()
        self._refresh_capabilities()

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("Файл")

        open_stl = QtGui.QAction("Открыть STL…", self)
        open_stl.triggered.connect(self._open_stl)
        file_menu.addAction(open_stl)

        open_m3d = QtGui.QAction("Открыть M3D…", self)
        open_m3d.triggered.connect(self._open_m3d)
        file_menu.addAction(open_m3d)

        file_menu.addSeparator()
        exit_action = QtGui.QAction("Выход", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        export_menu = self.menuBar().addMenu("Экспорт")
        self.act_exp_m3d = QtGui.QAction("Сохранить как M3D…", self)
        self.act_exp_m3d.triggered.connect(self._export_m3d)
        export_menu.addAction(self.act_exp_m3d)

        self.act_exp_obj = QtGui.QAction("Сохранить как OBJ…", self)
        self.act_exp_obj.triggered.connect(self._export_obj)
        export_menu.addAction(self.act_exp_obj)

        self.act_exp_step = QtGui.QAction("Сохранить как STEP…", self)
        self.act_exp_step.triggered.connect(self._export_step)
        export_menu.addAction(self.act_exp_step)

    def _build_toolbar(self):
        tb = self.addToolBar("Конвертация")
        self.act_conv_m3d = QtGui.QAction("→ M3D", self)
        self.act_conv_m3d.setToolTip("Сохранить текущую модель как M3D")
        self.act_conv_m3d.triggered.connect(self._export_m3d)
        tb.addAction(self.act_conv_m3d)

        self.act_conv_obj = QtGui.QAction("→ OBJ", self)
        self.act_conv_obj.setToolTip("Сохранить текущую модель как OBJ")
        self.act_conv_obj.triggered.connect(self._export_obj)
        tb.addAction(self.act_conv_obj)

        self.act_conv_step = QtGui.QAction("→ STEP", self)
        self.act_conv_step.setToolTip("Сохранить текущую модель как STEP (требуется pythonocc-core или FreeCADCmd)")
        self.act_conv_step.triggered.connect(self._export_step)
        tb.addAction(self.act_conv_step)

    def _has_step_support(self) -> bool:
        try:
            from exporters import step  # noqa: F401
            return True
        except Exception:
            return bool(shutil.which('FreeCADCmd') or shutil.which('FreeCADCmd.exe'))

    def _refresh_capabilities(self):
        has_step = self._has_step_support()
        for act in [self.act_exp_step, self.act_conv_step]:
            act.setEnabled(bool(has_step))

    def _open_stl(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите STL", filter="STL Files (*.stl)")
        if not path:
            return
        try:
            mesh = load_mesh_from_stl(path)
            self.viewer.set_mesh(mesh)
            self.viewer.current_path = path
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось открыть STL: {e}")

    def _open_m3d(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите M3D", filter="M3D Files (*.m3d)")
        if not path:
            return
        try:
            mesh = load_mesh_from_m3d(path)
            self.viewer.set_mesh(mesh)
            self.viewer.current_path = path
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось открыть M3D: {e}")

    def _export_m3d(self):
        if not self.viewer.mesh:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Сохранить M3D", filter="M3D (*.m3d)")
        if not out:
            return
        # weld для M3D
        tris = []
        v = self.viewer.mesh.vertices
        for i1, i2, i3 in self.viewer.mesh.faces:
            tris.append((v[i1], v[i2], v[i3]))
        vertices, faces = weld_vertices(tris, tolerance=1e-6)
        model = M3DModel(vertices=vertices, faces=faces, normals=None, metadata={}, units="unitless")
        model.save(out)

    def _export_obj(self):
        if not self.viewer.mesh:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Сохранить OBJ", filter="OBJ (*.obj)")
        if not out:
            return
        write_obj(out, self.viewer.mesh.vertices, self.viewer.mesh.faces)

    def _export_step(self):
        if not self.viewer.mesh:
            return
        out, _ = QFileDialog.getSaveFileName(self, "Сохранить STEP", filter="STEP (*.step *.stp)")
        if not out:
            return
        # Пытаемся через pythonocc-core
        try:
            from exporters.step import write_step  # type: ignore
            write_step(out, self.viewer.mesh.vertices, self.viewer.mesh.faces)
            return
        except Exception:
            # Fallback: FreeCADCmd
            freecad = shutil.which('FreeCADCmd') or shutil.which('FreeCADCmd.exe')
            if not freecad:
                QMessageBox.critical(self, "STEP экспорт", "Не найден pythonocc-core и FreeCADCmd. Установите один из них для STEP.")
                return
            # Сохраним временный STL рядом с исходным путем
            temp_stl = out + ".tmp.stl"
            try:
                # выгружаем текущую сетку в STL (минимально)
                with open(temp_stl, 'w', encoding='utf-8') as f:
                    # простой ASCII STL
                    f.write("solid mesh\n")
                    v = self.viewer.mesh.vertices
                    for i1, i2, i3 in self.viewer.mesh.faces:
                        f.write(" facet normal 0 0 1\n  outer loop\n")
                        for idx in (i1, i2, i3):
                            x, y, z = v[idx]
                            f.write(f"   vertex {x} {y} {z}\n")
                        f.write("  endloop\n endfacet\n")
                    f.write("endsolid mesh\n")
                subprocess.check_call([freecad, 'tools/stl2step_freecad.py', temp_stl, out])
            finally:
                try:
                    os.remove(temp_stl)
                except Exception:
                    pass


def main():
    app = QtWidgets.QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()


