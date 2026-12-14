"""Tests for the pure parts of src/prepare_public_repo.py (no git, no network, made-up files)."""
import prepare_public_repo as pp


def test_private_paths_are_left_out_and_public_ones_stay():
    assert not pp.is_public_path("CLAUDE.md")
    assert not pp.is_public_path("docs/design/mockup_overview.html")
    assert not pp.is_public_path("data/processed/public_money.db")
    assert not pp.is_public_path("data/raw/2023.csv.tar.gz")
    assert pp.is_public_path("data/public/public_money_public.db")
    assert pp.is_public_path("data/reference/cpv_divisions.csv")
    assert pp.is_public_path("src/app.py") and pp.is_public_path("docs/methodology.md") and pp.is_public_path("LICENSE")


def test_scan_finds_ids_private_strings_and_dev_packages(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "list.csv").write_text("ocds-70d2nz-" + "0123abcd-ffff-1111\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text("C:/Users/" + "Kompi" + "uteris/Desktop", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("streamlit==1.68.0\npytest\n", encoding="utf-8")
    problems = " | ".join(pp.scan_folder(tmp_path))
    assert "contains a tender id" in problems and "Kompi" + "uteris" in problems and "development package pytest" in problems


def test_scan_accepts_the_bare_prefix_and_a_clean_folder(tmp_path):
    (tmp_path / "doc.md").write_text("OCID prefix `ocds-70d2nz` is the same in all years", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("streamlit==1.68.0\npandas==3.1.2\n", encoding="utf-8")
    assert pp.scan_folder(tmp_path) == []
