"""Prepare a NEW, clean folder for the public repository (no old history). Never pushes, never contacts GitHub.

What it does, in order:
  1. checks that the target folder does not exist (or is empty) and that the files a public repo needs exist here
  2. lists the project files (tracked + new, minus everything in .gitignore) and removes what must stay private (EXCLUDE_*)
  3. copies the rest into the target folder (a plain copy, no .git folder)
  4. scans the copy: tender ids in any text file, the local user folder name, an e-mail address, the dev packages in
     requirements.txt, and the public database itself (build_public_db.check_public_db)
  5. only with --init: git init (branch main), sets the author to the name and the GitHub noreply address you give, one commit.
     It stops there. Pushing and creating the repository on GitHub are your steps (docs/PUBLISHING.md).

Run (from the project folder, without -I):
    python src/prepare_public_repo.py C:\\path\\to\\new-folder                       (steps 1-4: copy and scan)
    python src/prepare_public_repo.py C:\\path\\to\\new-folder --init --name "Your Name" --email 12345+yourlogin@users.noreply.github.com

Why the noreply address: a commit carries its author's e-mail for ever. GitHub gives every account a noreply address
(GitHub > Settings > Emails > "Keep my email addresses private"; it looks like ID+login@users.noreply.github.com).
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

from analysis import PROJECT_DIR, PUBLIC_DB_PATH
from build_public_db import check_public_db

EXCLUDE_FILES = {"CLAUDE.md"}                      # working instructions of the project owner (private)
EXCLUDE_PREFIXES = ("docs/design/", ".claude/")     # the design mock-up (invented sample numbers) and local tool settings
KEEP_UNDER_DATA = ("data/public/", "data/reference/")   # of everything in data/, only these two folders are public
REQUIRED = ["LICENSE", "DATA_LICENSE.md", "README.md", "requirements.txt", ".streamlit/config.toml", "src/app.py",
            "data/public/public_money_public.db", "data/reference/cpv_divisions.csv", "docs/methodology.md", "docs/methodology_lt.md",
            "docs/data_sources.md"]
ID_PATTERN = re.compile(r"ocds-70d2nz-[0-9a-f]{8}")
PRIVATE_STRINGS = ["Kompiuteris", "@gmail.", "@hotmail.", "@outlook."]   # a local user folder name, private e-mail providers
DEV_PACKAGES = ["pytest", "openpyxl"]


def is_public_path(path: str) -> bool:
    """True when the project file may go into the public repository."""
    path = path.replace("\\", "/")
    if path in EXCLUDE_FILES or path.startswith(EXCLUDE_PREFIXES):
        return False
    if path.startswith("data/") and not path.startswith(KEEP_UNDER_DATA):
        return False
    return True


def project_files() -> list:
    """Tracked files plus new files that .gitignore does not hide (so a LICENSE you have not committed yet is included)."""
    output = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=PROJECT_DIR,
                            capture_output=True, text=True, check=True).stdout
    return sorted({line for line in output.splitlines() if line and (PROJECT_DIR / line).is_file()})


def scan_folder(root: Path) -> list:
    """Problems found in the copied folder (an empty list = nothing found). Text files only; the database is checked apart."""
    problems = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts):
        relative = path.relative_to(root).as_posix()
        if path.suffix.lower() in {".db", ".png", ".jpg", ".ico", ".gz", ".xlsx"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if ID_PATTERN.search(text):
            problems.append(f"{relative}: contains a tender id ({len(ID_PATTERN.findall(text))} times)")
        for needle in PRIVATE_STRINGS:
            if needle in text and relative != "src/prepare_public_repo.py":
                problems.append(f"{relative}: contains '{needle}'")
    requirements = (root / "requirements.txt").read_text(encoding="utf-8") if (root / "requirements.txt").exists() else ""
    for package in DEV_PACKAGES:
        if re.search(rf"^\s*{package}\b", requirements, flags=re.MULTILINE | re.IGNORECASE):
            problems.append(f"requirements.txt lists the development package {package} (it belongs in requirements-dev.txt)")
    database = root / "data" / "public" / "public_money_public.db"
    if database.exists():
        problems += [f"public database: {p}" for p in check_public_db(database)]
    return problems


def run_git(folder: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=folder, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy the public part of the project into a new folder and scan it.")
    parser.add_argument("target", help="the NEW folder (must not exist or must be empty)")
    parser.add_argument("--init", action="store_true", help="also run git init and make one commit (never pushes)")
    parser.add_argument("--name", help="author name for the commit (with --init)")
    parser.add_argument("--email", help="GitHub noreply address for the commit (with --init)")
    arguments = parser.parse_args()
    target = Path(arguments.target).resolve()

    if target.exists() and any(target.iterdir()):
        sys.exit(f"STOP: {target} exists and is not empty. Use a new folder.")
    if PROJECT_DIR in target.parents or target == PROJECT_DIR:
        sys.exit("STOP: the new folder must be OUTSIDE the project folder.")
    missing = [f for f in REQUIRED if not (PROJECT_DIR / f).exists()]
    if missing:
        sys.exit("STOP: missing files: " + ", ".join(missing) + (
            "\n  (run src/build_public_db.py for the public database)" if "data/public/public_money_public.db" in missing else ""))
    if arguments.init and not (arguments.name and arguments.email):
        sys.exit("STOP: --init needs --name and --email (the GitHub noreply address).")
    if arguments.init and not arguments.email.endswith("@users.noreply.github.com"):
        sys.exit("STOP: the e-mail must be the GitHub noreply address (ID+login@users.noreply.github.com), not a private one.")

    files = [f for f in project_files() if is_public_path(f)]
    for relative in files:
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT_DIR / relative, destination)
    print(f"Copied {len(files)} files to {target}")

    problems = scan_folder(target)
    if problems:
        print("SCAN FOUND PROBLEMS - do not publish this folder:\n  - " + "\n  - ".join(problems))
        sys.exit(1)
    print("Scan: no tender ids in text files, no private strings, no dev packages in requirements.txt, public database clean.")

    if arguments.init:
        run_git(target, "init", "-b", "main")
        run_git(target, "config", "user.name", arguments.name)
        run_git(target, "config", "user.email", arguments.email)
        run_git(target, "add", "-A")
        run_git(target, "commit", "-m", "Initial public version")
        print("One commit made. Nothing was pushed. Next: create the empty repository on GitHub and push (docs/PUBLISHING.md).")
    else:
        print("Look at the folder. When it is fine, run the same command again with --init --name ... --email ... (or git init yourself).")


if __name__ == "__main__":
    main()
