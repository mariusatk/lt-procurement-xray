# Publishing checklist (Streamlit Community Cloud)

The old repository has history that contains files with tender ids. **Never push that history to a public repository.**
Publish from a NEW repository with ONE commit.

Live app: <https://lt-procurement-xray-muwx4umkaezdwyfrksta3e.streamlit.app/>
Public repository: <https://github.com/mariusatk/lt-procurement-xray> (its local clone: `$env:USERPROFILE\Desktop\public-money-x-ray`)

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
   `python src\prepare_public_repo.py $env:USERPROFILE\Desktop\public-money-x-ray`
   It copies the public files (no CLAUDE.md, no docs/design, no data other than data/public and data/reference), then scans.
   Look in the folder. Then make the commit:
   `python src\prepare_public_repo.py $env:USERPROFILE\Desktop\public-money-x-ray --init --name "Your Name" --email ID+login@users.noreply.github.com`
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
10. **Later changes:** see "Updating the public repo later" below (ordinary commits on the existing public repository).

## Updating the public repo later

Rule: the public repository only ever gets **new, ordinary commits on top of its existing history**. Never `git push --force`,
never `git commit --amend` or `git rebase` on something already pushed, never a second `git init` for the same repository.
In PowerShell `$env:USERPROFILE` is your user folder (for example `C:\Users\<you>`). The public clone is `$env:USERPROFILE\Desktop\public-money-x-ray` (its `origin` is the public repository, its author e-mail is
the GitHub noreply address). The working project is `$env:USERPROFILE\Desktop\Public money X-ray`.

**Check before every update**
- the tests pass (step 1) and, if the data or the anomaly method changed, the public database was rebuilt and checked itself;
- the scan of the fresh copy says "no tender ids in text files, no private strings, no dev packages ..., public database clean" (step 2);
- after `git add -A` in the public clone, `git grep --cached` for tender ids prints nothing (step 5);
- `git diff --cached --stat` lists only the files you meant to change (a changed `data\public\public_money_public.db` only when the data
  changed: it adds about 5 MB to the repository history every time);
- the author e-mail of the clone ends with `@users.noreply.github.com` (step 6).

**Steps (Windows PowerShell)**

1. In the working project: tests, and the public database only when the data or the method changed.
```powershell
cd "$env:USERPROFILE\Desktop\Public money X-ray"
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe src\build_public_db.py
```
   Expect `passed` (no `failed`), and for the second command `check_public_db: no problems`.

2. A fresh copy of the public files in a temporary folder that does not exist yet (the script copies the current README, LICENSE,
   code and data from the working project and scans the copy):
```powershell
.venv\Scripts\python.exe src\prepare_public_repo.py "$env:USERPROFILE\Desktop\public-update-tmp"
```
   Expect `Copied ... files` and `Scan: no tender ids in text files ...`. If it prints `SCAN FOUND PROBLEMS`, stop and fix first.

3. Bring the public clone up to date and make sure it is clean:
```powershell
cd "$env:USERPROFILE\Desktop\public-money-x-ray"
git status
git pull
```
   Expect `nothing to commit, working tree clean` and `Already up to date.` (anything else: look at it before going on).

4. Copy the fresh files over the clone. The **first** path is the source (the temporary copy), the **second** the destination (the clone);
   `/MIR` makes the clone identical to the copy (it also removes files that no longer exist) and `/XD .git` keeps the history folder out of it.
```powershell
robocopy "$env:USERPROFILE\Desktop\public-update-tmp" "$env:USERPROFILE\Desktop\public-money-x-ray" /MIR /XD .git
$LASTEXITCODE
```
   Robocopy numbers 0 to 7 mean success (1 = files were copied, 0 = nothing changed); 8 or more means an error: stop.

5. Look at what changed and scan the clone with git:
```powershell
git add -A
git diff --cached --stat
git grep --cached -n -E "ocds-70d2nz-[0-9a-f]{8}"
```
   The stat lists the files you changed. The `git grep` prints **nothing** (no output = no tender ids in text files).

6. Check the author, then commit and push:
```powershell
git config user.email
git commit -m "Describe the change in a few words"
git push
```
   The e-mail ends with `@users.noreply.github.com` (if not: `git config user.email "12345678+mariusatk@users.noreply.github.com"` first).
   `git push` ends with a line like `main -> main`. No `--force`.

7. Remove the temporary folder:
```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\Desktop\public-update-tmp"
```

8. The app on Streamlit Community Cloud updates itself after the push (usually in a minute or two). If it does not: open the app >
   Manage app > the three dots > Reboot. Click through the pages once (2023 and 2024) and look at the log.

If the public clone was deleted or is broken: `git clone https://github.com/mariusatk/lt-procurement-xray.git $env:USERPROFILE\Desktop\public-money-x-ray`, then
set the author in it (`git config user.name "Your Name"` and `git config user.email "ID+login@users.noreply.github.com"`) and go on from step 2.
