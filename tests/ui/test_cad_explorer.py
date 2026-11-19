from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from labview_ai.ui.cad_explorer import CadExplorer


def test_local_mesh_view_can_select_hide_and_reset(qapp, tmp_path):
    source = tmp_path / "sample.obj"
    source.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
    viewer = CadExplorer("motor_mount", "Motor mount")
    viewer.show()
    assert viewer.import_path(source)
    item = viewer.tree.topLevelItem(0).child(0)
    assert viewer.canvas.selected == 0
    start = QPoint(120, 120)
    finish = QPoint(165, 145)
    yaw = viewer.canvas.yaw
    QTest.mousePress(viewer.canvas, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(viewer.canvas, finish)
    QTest.mouseRelease(viewer.canvas, Qt.MouseButton.LeftButton, pos=finish)
    assert viewer.canvas.yaw != yaw
    QTest.mousePress(viewer.canvas, Qt.MouseButton.RightButton, pos=start)
    QTest.mouseMove(viewer.canvas, finish)
    QTest.mouseRelease(viewer.canvas, Qt.MouseButton.RightButton, pos=finish)
    assert viewer.canvas.pan.x() != 0
    item.setCheckState(0, Qt.CheckState.Unchecked)
    assert not viewer.canvas.parts[0].visible
    viewer.canvas.zoom = 2
    viewer.reset.click()
    assert viewer.canvas.zoom == 1
    assert viewer.canvas.pan.isNull()
    assert "Unknown" in viewer.status.text()
    viewer.close()


def test_invalid_import_leaves_existing_scene_intact(qapp, tmp_path):
    viewer = CadExplorer("motor_mount", "Motor mount")
    source = tmp_path / "broken.stl"
    source.write_bytes(b"invalid")
    assert not viewer.import_path(source)
    assert viewer.canvas.parts == []
    assert "Invalid STL" in viewer.status.text()
    viewer.close()
