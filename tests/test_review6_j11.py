from pathlib import Path
import re,pytest


@pytest.mark.parametrize("page",["start","week"])
def test_upload_control_is_keyboard_focusable(page):
    src=(Path(__file__).resolve().parents[1]/"web"/(page+".js")).read_text(encoding="utf-8")
    controls=re.findall(r'(?:type="file"|type: "file")[^\n]+',src)
    assert controls and all("hidden" not in control.split("onchange")[0] for control in controls)
