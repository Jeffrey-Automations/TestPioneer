# progress.md: TestPioneer

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-13, X-14, L-7).

## Open

- **#9** [BLOCKED] Platform roadmap, phase 4 (`docs/roadmap-platform-improvements.md` §1 and §2): the YAML-aware editor and the run/report workspace, in PyBreeze. Written and waiting for the owner's review and merge: https://github.com/Jeffrey-Automations/PyBreeze/pull/190 (a draft against its `dev`; U-20261223-07). Once it is merged, tick phase 4 in the roadmap and drop "from its pull request #190 on" from `architecture.md` §6.
- **#16** [DECIDE] The documentation site does not exist: `testpioneer.readthedocs.io` answers 404 and Read the Docs has no such project (checked 2026-12-23). `.readthedocs.yaml` is ready; importing the repository needs the owner's Read the Docs account. Until then the READMEs and the package metadata link to `docs/` on GitHub.
- **#17** Unit tests on Linux and macOS, and linting, typing and security checks in CI (roadmap phase 6). CI only runs on Windows, while the package metadata says it is OS independent.
- **#18** One extra per runner (roadmap phase 7): the four core runners bring 70 packages and 165 MB, the engine needs 2 and 1.6 MB (measured 2026-12-23).
- **#19** `retry`, step outputs, `matrix` and the CLI additions (roadmap phase 8).
- **#20** Run history (roadmap phase 9).
- **#21** GitHub Action and pre-commit hook (roadmap phase 10).
