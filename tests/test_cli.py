import io
import json

from support_assistant.cli import main
from support_assistant.offline import OfflineLLM


def test_offline_llm_answers_from_first_source_as_valid_json():
    user = '<sources>\n<source id="refund-policy">\nRefunds are issued to the original method. More text.\n</source>\n</sources>'
    data = json.loads(OfflineLLM().complete("sys", user))
    assert data["sources"] == ["refund-policy"]
    assert data["answer"].startswith("Refunds are issued")
    assert 0.0 <= data["confidence"] <= 1.0


def test_cli_offline_answers_each_line_and_shows_layer(tmp_path):
    stdin = io.StringIO("What are your support hours?\nThe tracking shows delivered but nothing arrived\n")
    out = io.StringIO()
    code = main(["--offline", "--log", str(tmp_path / "l.jsonl")], stdin=stdin, stdout=out)
    text = out.getvalue()
    assert code == 0
    assert "[layer=rules" in text
    assert "[layer=llm" in text
