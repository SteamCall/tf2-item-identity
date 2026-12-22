import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(
    "file", [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))], ids=lambda f: f.name
)
def test_documentation(file):
    text = file.read_text("utf8")
    for block in re.findall(r"```python\n(.*?)```", text, re.S):
        exec(compile(block, file.name, "exec"), {})
    for link in re.findall(r"\]\(([^)#]+)", text):
        if "://" not in link:
            assert (file.parent / link).exists()
