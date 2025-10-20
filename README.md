STL → M3D конвертер

Утилита для преобразования `.stl` (ASCII/бинарный) в редактируемый `.m3d` (JSON).

Установка (Windows PowerShell, Python 3.9+):

```bash
python -m venv .venv
. .venv/Scripts/Activate.ps1
pip install -e .
```

Запуск:

```bash
stl2m3d input.stl output.m3d --weld 1e-6 --recompute-normals --scale 1.0 --center --units mm

Экспорт в стандартизованный формат OBJ (подходит для KOMPAS-3D):

```bash
stl2m3d input.stl output.obj --format obj
```

Экспорт в STEP (B-Rep для CAD, KOMPAS-3D):

```bash
stl2m3d input.stl output.step --format step
```
Примечание: из STL невозможно автоматически восстановить точные NURBS-поверхности,
поэтому генерируется фасеточная B-Rep-оболочка или твердое тело из планарных граней.
```

Графический просмотрщик:

```bash
stlviewer
# В меню Файл → Открыть STL / Открыть M3D
```

Формат .m3d (JSON):

```json
{
  "m3d_version": 1,
  "units": "mm",
  "vertices": [[0,0,0], [1,0,0], [0,1,0]],
  "faces": [[0,1,2]],
  "normals": [[0,0,1]],
  "metadata": {"source": "input.stl"}
}
```


