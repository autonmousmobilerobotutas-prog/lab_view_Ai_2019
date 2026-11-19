import struct

import pytest

from labview_ai.robot.cad import CadError, load_mesh


def test_import_binary_stl_and_reject_corruption(tmp_path):
    source = tmp_path / "authorized.stl"
    triangle = struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 10, 0, 0, 0, 12, 0, 0)
    contents = b"mesh".ljust(80, b"\0") + struct.pack("<I", 1) + triangle
    source.write_bytes(contents)
    assert load_mesh(source).faces == (((0, 0, 0), (10, 0, 0), (0, 12, 0)),)
    source.write_bytes(contents[:-3])
    with pytest.raises(CadError):
        load_mesh(source)


def test_obj_reads_triangles_without_external_dependency(tmp_path):
    source = tmp_path / "component.obj"
    source.write_text("mtllib missing.mtl\nv 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3\nf 1 3 4\n")
    assert len(load_mesh(source).faces) == 2
