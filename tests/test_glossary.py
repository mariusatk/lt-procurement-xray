"""Tests for the glossary texts: every term is complete, neutral, and every help button points to an existing term."""
import ast
import re
from pathlib import Path

import pytest

import ui_texts

APP_SOURCE = (Path(__file__).resolve().parent.parent / "src" / "app.py").read_text(encoding="utf-8")
FORBIDDEN = ["korupc", "įtart", "sukčiav", "rizik", "apgaul", "nusikalt"]     # words the project never uses


def literal(name: str):
    """The value of a module-level constant of src/app.py (read from the source, without running the app)."""
    for node in ast.parse(APP_SOURCE).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == name:
            return ast.literal_eval(node.value)
    raise AssertionError(name)


GLOSSARY_TERMS = literal("GLOSSARY_TERMS")


def test_every_term_has_all_four_texts():
    for term in GLOSSARY_TERMS:
        for part in ("term", "plain", "legal", "app"):
            assert ui_texts.has_text(f"gl.{term}.{part}"), f"gl.{term}.{part}"
            assert len(ui_texts.t(f"gl.{term}.{part}", z="3,5", min_n=30)) >= (3 if part == "term" else 15)


def test_requested_terms_are_present():
    names = " | ".join(ui_texts.t(f"gl.{term}.term") for term in GLOSSARY_TERMS)
    for wanted in ["CPV", "Perkančioji organizacija", "Sutarties vertė", "Numatoma vertė", "Vieno pasiūlymo", "Tiesioginis",
                   "Atviras", "Ribotas", "Pasikliautinasis", "Mediana", "Kvartiliai", "Patikimasis z balas",
                   "Statistinis nuokrypis", "Aprėptis", "<3"]:
        assert wanted in names, wanted


def test_help_buttons_point_to_existing_terms():
    for page, terms in literal("TERM_HELP").items():
        assert set(terms) <= set(GLOSSARY_TERMS), page


def test_glossary_texts_are_neutral():
    for key, value in ui_texts.TEXTS["lt"].items():
        if key.startswith("gl."):
            assert not any(word in value.lower() for word in FORBIDDEN), key


def test_legal_part_does_not_claim_a_definition_we_do_not_know():
    # The legal line of every term either names the source of the definition or says that we do not examine it.
    for term in GLOSSARY_TERMS:
        legal = ui_texts.t(f"gl.{term}.legal")
        assert re.search(r"nenagrin|netikrin|neaiškin|nevertin|nenaudoj|ne teisin|nėra teisin|mūsų taisyklė|Reglament|Common Procurement|neteigi|statistin",
                         legal, re.I), term
