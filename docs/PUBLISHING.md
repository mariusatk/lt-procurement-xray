# Publishing checklist (Streamlit Community Cloud)

The old repository has history that contains files with tender ids. **Never push that history to a public repository.**
Publish from a NEW repository with ONE commit.

## One-time facts
- The public app reads only `data/public/public_money_public.db` (4-5 MB). The full database stays on your machine.
- Public mode is the default. Do **not** set `PUBLIC_MODE` anywhere on the platform (no Secrets with `PUBLIC_MODE=0`).
- Python on the platform: choose it in *Advanced settings* when you create the app (default 3.12). Run the tests with the same
  version first. The platform installs only `requirements.txt` (streamlit and pandas, pinned).

## Steps, in order
1. **Old repository:** on GitHub open it > Settings > "Change repository visibility" > make it **private** (its history holds ids).
2. **Rebuild the public database** (after any data change): `python src\build_public_db.py` (it checks the file itself).
3. **Tests:** `python -m pytest tests` passes. Then, once, hide the full database (rename `data\processed\public_money.db` to
   `public_money.db.bak`), run the tests and `streamlit run src\app.py` again, click through the 7 pages, and rename it back.
4. **Noreply address:** GitHub > Settings > Emails > tick "Keep my email addresses private"; copy the address
   `ID+login@users.noreply.github.com`.
5. **Copy and scan** (new folder OUTSIDE the project):
   `python src\prepare_public_repo.py C:\path\to\public-money-x-ray`
   It copies the public files (no CLAUDE.md, no docs/design, no data other than data/public and data/reference), then scans.
   Look in the folder. Then make the commit:
   `python src\prepare_public_repo.py C:\path\to\public-money-x-ray --init --name "Your Name" --email ID+login@users.noreply.github.com`
   (a new folder per attempt; the script refuses a folder that is not empty).
6. **Scan by hand** in the new folder (the same check, with git):
   `git grep -n -E "ocds-70d2nz-[0-9a-f]{8}"` must print nothing, and `git log --format="%an %ae"` must show only the noreply address
   and one commit (`git log --oneline | wc -l` is 1).
7. **GitHub:** create a new EMPTY public repository (no README, no licence, no .gitignore from GitHub), then in the new folder:
   `git remote add origin https://github.com/<login>/<repository>.git` and `git push -u origin main`.
8. **Streamlit Community Cloud** (share.streamlit.io): sign in with GitHub > Create app > the repository, branch `main`, main file
   `src/app.py` > Advanced settings: Python version 3.12 (or 3.13), **no Secrets** > Deploy.
9. **After it is live:** open all 7 pages for 2023 and 2024; on "Statistiniai nuokrypiai" there must be a note that only summaries are
   shown, no tender rows, no download button; the footer shows the source, the licence, the changes note and the "not evidence of
   wrongdoing" sentence. Search the repository on GitHub for `ocds-70d2nz-0`: no text file may match. Look at the app log for errors.
10. **Later changes:** edit in the old working folder, rebuild the public database, repeat steps 5-6 into a new folder only if
    the old public history could contain something it must not; otherwise copy the changed files into the public clone and commit.
