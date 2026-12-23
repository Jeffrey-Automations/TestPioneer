# progress.md: TestPioneer

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-13, X-14, L-7).

## Open

- **#16** [DECIDE] The documentation site does not exist: `testpioneer.readthedocs.io` answers 404 and Read the Docs has no such project (checked 2026-12-23). `.readthedocs.yaml` is ready; importing the repository needs the owner's Read the Docs account. Until then the READMEs and the package metadata link to `docs/` on GitHub.
- **#22** [DECIDE] Release version 1.0 (U-20261223-19); when is the owner's decision. Everything it needs is done: 0.1.44 has the extras and the announcement, and PyBreeze's menu installs `test_pioneer[all]`. Merge `dev` into `main`: `publish.yml` releases 1.0.0 because it has no tag yet. If `main` has got another version since 0.1.44, merge it into `dev` first and keep `version = "1.0.0"`.
