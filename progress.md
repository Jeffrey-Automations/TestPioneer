# progress.md: TestPioneer

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-13, X-14, L-7).

## Open

- **#16** [DECIDE] The documentation site does not exist: `testpioneer.readthedocs.io` answers 404 and Read the Docs has no such project (checked 2026-12-23). `.readthedocs.yaml` is ready; importing the repository needs the owner's Read the Docs account. Until then the READMEs and the package metadata link to `docs/` on GitHub.
- **#22** [DECIDE] Version 1.0, which installs no runner by default. Written on the branch `feature/version-1.0`; when to release it is the owner's decision. In this order: (1) release `dev` to `main` as it is, so that a stable version has the extras and the announcement before 1.0 needs them (0.1.43 has neither); (2) merge `main` into `feature/version-1.0`, keeping `version = "1.0.0"` where `pyproject.toml` conflicts; (3) merge it into `dev` and release that to `main`. PyBreeze names every runner package in its own dependencies and needs no change there; only its menu entry that installs TestPioneer has to ask for `test_pioneer[all]`.
