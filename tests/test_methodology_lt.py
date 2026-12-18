"""The Methodology page shows the Lithuanian document docs/methodology_lt.md (the English docs/methodology.md stays for GitHub).

Checks: the file has the same numbered sections as the English one; it uses no forbidden words (Lithuanian or English);
it uses the terms of src/ui_texts.py; the page loads it (no "English only" notice); the public repository copies it.
"""
import re
from pathlib import Path

import pytest

import prepare_public_repo as pp

ROOT = Path(__file__).resolve().parent.parent
LT = ROOT / "docs" / "methodology_lt.md"
EN = ROOT / "docs" / "methodology.md"
PUBLIC_DB = ROOT / "data" / "public" / "public_money_public.db"

FORBIDDEN = ["korupc", "įtar", "sukčiav", "rizik", "apgaul", "nusikalt",       # Lithuanian stems the project never uses
             "corruption", "suspicious", "fraud", "risky"]                      # and their English forms


def headings(path):
    return [line[3:].strip() for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]


def test_lithuanian_file_has_the_same_numbered_sections_as_the_english_one():
    lt, en = headings(LT), headings(EN)
    assert [h.split(".")[0] for h in lt] == [h.split(".")[0] for h in en] == [str(n) for n in range(1, len(en) + 1)]
    assert LT.read_text(encoding="utf-8").startswith("# Metodika")


def test_lithuanian_file_has_no_forbidden_words():
    text = LT.read_text(encoding="utf-8").lower()
    assert [word for word in FORBIDDEN if word in text] == []


def test_lithuanian_file_uses_the_terms_of_the_app_texts():
    text = LT.read_text(encoding="utf-8")
    for term in ["pasikliautinasis intervalas", "sutarčių skyrimo", "CPV skyrius", "statistiniais nuokrypiais", "„<3“"]:
        assert term in text, term
    for old_term in ["apdovanoj", "robustus", "tikėtinas 95"]:                  # terms replaced in the app texts
        assert old_term not in text.lower(), old_term
    assert "pažeidimo" in text                          # "not evidence of wrongdoing", kept in the limits section


def test_lithuanian_file_keeps_every_number_and_code_name_of_the_english_one():
    lt, en = LT.read_text(encoding="utf-8"), EN.read_text(encoding="utf-8")
    for code in set(re.findall(r"`[^`]+`", en)):
        assert code in lt, code                         # file, column and function names stay as they are
    for number in ["11,7 mlrd.", "4,58 mlrd.", "26 %", "43 %", "1,96", "14 %", "2–12", "45"]:
        assert number in lt, number


needs_db = pytest.mark.skipif(not PUBLIC_DB.exists(), reason="public database not present")


@needs_db
@pytest.mark.parametrize("public", ["1", "0"])
def test_methodology_page_shows_the_lithuanian_document(monkeypatch, public):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("PUBLIC_MODE", public)
    if public == "0" and not (ROOT / "data" / "processed" / "public_money.db").exists():
        pytest.skip("full database not present")
    script = f'''
import sys, os
sys.path.insert(0, r"{ROOT / "src"}")
os.chdir(r"{ROOT}")
__file__ = r"{ROOT / "src" / "app.py"}"      # the app finds docs/ from its own file path
src = open(r"{ROOT / "src" / "app.py"}", encoding="utf-8").read().rsplit("\\nmain()", 1)[0]
exec(compile(src, "app.py", "exec"), globals())
page_methodology(load_tenders(2023))
'''
    at = AppTest.from_string(script, default_timeout=180)
    at.session_state["year"] = 2023
    at.run()
    assert not at.exception
    assert [e.label for e in at.expander] == headings(LT)           # all 8 sections, in order, numbers 1-8, no folded rest
    assert not any("tik anglų kalba" in i.value for i in at.info)    # no "English only" notice
    page_text = " ".join(m.value for m in at.markdown)
    assert "Kaip šiame projekte gaunami skaičiai" in page_text      # the Lithuanian intro of the file
    assert "Trumpai lietuviškai" not in page_text                   # the summary box is gone
    assert "What one row is" not in " ".join(e.label for e in at.expander)


def test_the_public_repository_copies_and_requires_the_lithuanian_file():
    assert "docs/methodology_lt.md" in pp.REQUIRED
    assert pp.is_public_path("docs/methodology_lt.md") and pp.is_public_path("docs/methodology.md")
