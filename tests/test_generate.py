import pytest
from readback import check

from deskbench.generate import generate

pytestmark = pytest.mark.container


def test_generated_requests_say_what_the_goal_says(tmp_path):
    generate(["plate", "match", "straggler", "adjust"], 6, 99, 3, "both", "none", 4, False, tmp_path)
    seen, bad = check(tmp_path)
    assert not bad and sum(n for kind, n in seen.items() if kind != "written by the template") >= 12


def test_a_wrong_sentence_is_noticed(tmp_path):
    generate(["match"], 3, 99, 3, "both", "none", 3, False, tmp_path)
    for f in tmp_path.glob("*.json"):
        text = f.read_text(encoding="utf-8").replace("left edge", "right edge").replace("largest", "smallest")
        f.write_text(text.replace(" mm down", " mm up").replace("to the left", "to the right"), encoding="utf-8")
    assert check(tmp_path)[1]
