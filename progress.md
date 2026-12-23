# progress.md: TestPioneer

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-13, X-14, L-7).

## Open

- **#9** [BLOCKED] Platform roadmap, phase 4 (`docs/roadmap-platform-improvements.md` §1 and §2): the YAML-aware editor and the run/report workspace, in PyBreeze. Written and waiting for the owner's review and merge: https://github.com/Jeffrey-Automations/PyBreeze/pull/190 (a draft against its `dev`; U-20261223-07). Once it is merged, tick phase 4 in the roadmap and drop "from its pull request #190 on" from `architecture.md` §6.
- **#16** [DECIDE] The documentation site does not exist: `testpioneer.readthedocs.io` answers 404 and Read the Docs has no such project (checked 2026-12-23). `.readthedocs.yaml` is ready; importing the repository needs the owner's Read the Docs account. Until then the READMEs and the package metadata link to `docs/` on GitHub.
- **#19** `retry`, step outputs, `matrix` and the CLI additions (roadmap phase 8).
- **#20** Run history (roadmap phase 9).
- **#21** GitHub Action and pre-commit hook (roadmap phase 10).
- **#22** [DECIDE] Version 1.0: take the four runner packages out of `dependencies` in `pyproject.toml` and `dev.toml`, and drop the test and the notes that say they are there until then (`test_runner_extras.py`, `docs/runners.rst`, the READMEs). Announced in the documentation; when to release 1.0 is the owner's decision. PyBreeze installs plain `test_pioneer` and has to ask for the extras it needs first.
