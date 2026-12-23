# progress.md: TestPioneer

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-13, X-14, L-7).

## Open

- **#9** Platform roadmap, phase 4 (`docs/roadmap-platform-improvements.md` §1 and §2): the YAML-aware editor and the run/report workspace, in PyBreeze. Both things it waited for are there, as checked on 2026-12-23: `run`, `validate` and `schema` are released (from 0.1.38), and PyBreeze's report viewer and language service are on its `dev`. PyBreeze still runs `-e` only and requires `test_pioneer>=0.1.34`. To do there: "Validate" (`validate --format json`, shown as problems) and "Run with report" (`run --report_formats json,html,junit` with absolute `--report_path` and `--artifacts_path`), opening `testpioneer-junit.xml` in its viewer; its hand-kept list of workflow keys replaced by the published schema; diagnostics for `.yml` in its language server.
- **#16** [DECIDE] The documentation site does not exist: `testpioneer.readthedocs.io` answers 404 and Read the Docs has no such project (checked 2026-12-23). `.readthedocs.yaml` is ready; importing the repository needs the owner's Read the Docs account. Until then the READMEs and the package metadata link to `docs/` on GitHub.
