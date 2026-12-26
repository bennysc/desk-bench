import pytest

from deskbench.task import freeze, frozen


def test_a_frozen_version_notices_a_changed_task_and_is_never_overwritten(tmp_path):
    (tmp_path / "tasks").mkdir()
    one = tmp_path / "tasks" / "a-1.json"
    one.write_text('{"prompt": "x",\n "steps": 1}')
    freeze("v0", ["a-1"], tmp_path)
    one.write_bytes(b'{"steps": 1,\r\n "prompt": "x"}')  # the same, written another way
    assert frozen("v0", tmp_path) == ["a-1"]
    with pytest.raises(SystemExit, match="exists already"):
        freeze("v0", ["a-1"], tmp_path)
    one.write_text('{"prompt": "y", "steps": 1}')
    with pytest.raises(SystemExit, match="a-1"):
        frozen("v0", tmp_path)
