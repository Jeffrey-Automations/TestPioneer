# TestPioneer

[![CI](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml/badge.svg)](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![Python](https://img.shields.io/pypi/pyversions/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Language: English | [繁體中文](README/README_zh-TW.md) | [简体中文](README/README_zh-CN.md)**

TestPioneer runs automated tests from one YAML file: API, web, load, GUI and file scripts, one after the other or side by side, together with the servers and files they need. Every run ends with one report and an exit status that a CI job can use.

![The report of a failed run: the outcome in a sentence, the steps by time, and the failed request with its message](https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/docs/images/report.png)

## What It Does

- **One file for all tests.** Five runners, for APIs, web pages, load, files and desktop programs, behind the same few keys. Installed packages can add more.
- **Prepares and cleans up.** Starts the server under test, waits until it answers, downloads and unpacks data, and stops the server even when a test failed.
- **Says what failed and why.** The reports of all runners become one HTML and JSON report, with JUnit XML and Markdown for CI. The output and files of each runner that failed are kept.
- **Finds mistakes before a run.** `validate` checks a workflow against a JSON Schema and lint rules, and points at the line.
- **Deals with real test suites.** Time limits, retries that mark flaky tests, variants of a step, tags, shared steps, and a comparison with earlier runs.
- **Keeps secrets out of files.** Values come from environment variables; secrets are masked in logs, reports and artifacts.

## Installation

Python 3.11 or newer, on Windows, macOS or Linux.

```bash
pip install "test_pioneer[all]"        # API, web, load and file runners
pip install "test_pioneer[web,api]"    # only the ones you use
pip install "test_pioneer[all,gui]"    # GUI automation and screen recording too
```

`pip install test_pioneer` without an extra installs the engine and no runner, which is enough to validate workflows and compare runs. Versions before 1.0 brought the runners of `all` as well; see [Upgrading](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/migration.rst).

## Quick Start

A complete example: a workflow that starts a small web site, tests it with the API runner, then runs an API script and a load test side by side. It needs no browser and no external service.

### 1. Create the Files

```text
my_project/
├── tests/
│   ├── test.yaml          # the workflow
│   ├── api_smoke.json     # API runner script
│   ├── api_pages.json     # API runner script
│   └── load_home.json     # load runner script
└── site/
    └── index.html         # the page the example serves and tests
```

```bash
mkdir tests
mkdir site
echo "<html><body>hello</body></html>" > site/index.html
```

A runner script is a JSON list of actions. Each one here ends by writing its runner's report, so that the single tests appear in the report of the run.

`tests/api_smoke.json`

```json
[
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
]
```

`tests/api_pages.json` asks for a page that does not exist, on purpose, to show what a failure looks like.

```json
[
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/missing.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_generate_json_report", {"json_file_name": "api_pages"}]
]
```

`tests/load_home.json`

```json
[
  ["LD_start_test", {"user_detail_dict": {"user": "fast_http_user"},
                     "user_count": 5, "spawn_rate": 5, "test_time": 3,
                     "tasks": {"get": {"request_url": "http://127.0.0.1:8765/site/index.html"}}}],
  ["LD_generate_json_report", {"json_file_name": "load_home"}]
]
```

`tests/test.yaml`

```yaml
pioneer_log: "test_pioneer.log"
jobs:
  steps:
    - name: start_site
      open_program: "python -m http.server 8765 --bind 127.0.0.1"
      redirect_stdout: "site_out.log"
      redirect_stderr: "site_err.log"

    - name: wait_for_site
      wait_for:
        url: http://127.0.0.1:8765/site/index.html
      timeout: 30

    - name: api_smoke
      run: tests/api_smoke.json
      with: api-runner

    - name: api_and_load
      parallel_run:
        runners: ["api-runner", "load-runner"]
        scripts: ["tests/api_pages.json", "tests/load_home.json"]

    - name: stop_site
      close_program: start_site
      always_run: true
```

Steps run in order. A failed step stops the run, except for steps with `always_run`, so the site is closed in any case. Every path is relative to the directory you start TestPioneer in.

### 2. Check and Run It

```bash
python -m test_pioneer validate tests/test.yaml
python -m test_pioneer run tests/test.yaml
```

```text
Run 20261223T093219Z-8afa51e3 failed: 3 runner execution(s) (2 passed, 1 failed); artifacts: artifacts/20261223T093219Z-8afa51e3; 94 recorded test(s), 1 not passed
  api_and_load failed: Runner api-runner (tests/api_pages.json) failed: exit code 1
Report: report/testpioneer-report.json
Report: report/testpioneer-report.html
```

`validate` executes nothing. `run` exits with status 1 when a run did not pass. This one failed as planned; the number of recorded tests differs from run to run, because every request of the load test is one.

### 3. Read the Report and Fix It

`report/testpioneer-report.html` is the page shown above. It says that `missing.html` was not found, so create it and run again:

```bash
echo "<html><body>found</body></html>" > site/missing.html
python -m test_pioneer run tests/test.yaml
```

| Path | Written | Content |
|------|---------|---------|
| `report/` | Every run, replacing the one before | The report for people (HTML) and for programs (JSON) |
| `artifacts/<run-id>/runners/` | For a runner that did not pass | Its output, its own report, and the files the step names under `artifacts` |
| `artifacts/<run-id>/testpioneer/` | For a run that did not pass | `execution.log`, what TestPioneer did, and `manifest.json`, the result |

Something does not work? See [Troubleshooting](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/troubleshooting.rst). `python -m test_pioneer init` creates a smaller project to start from.

## Writing Workflows

### Top-Level Keys

| Key | Meaning |
|-----|---------|
| `jobs.steps` | The list of steps, run in order. The only required key |
| `env` | Environment variables of every runner and program the workflow starts |
| `timeout` | Seconds the whole workflow may take (no limit by default) |
| `pioneer_log` | File for the log of the steps |
| `recording_path` | Screen recording of the run, path without extension (needs the `gui` extra) |
| `report_path`, `report_formats` | Directory (default `report`) and formats of the report: `json`, `html`, `junit`, `markdown` (default the first two); an empty list writes none |
| `artifacts_path`, `keep_artifacts` | Directory of the artifacts (default `artifacts`) and what is kept: `on_failure` (default), `always` or `never` |

### Step Types

A step has a `name`, used once in the workflow, and one action:

| Action | Its other keys | What it does |
|--------|----------------|--------------|
| `run` | `with` (required), `artifacts` | Runs one script with one runner |
| `run_folder` | `with` (required), `artifacts` | Runs every `*.json` script of a folder, in name order |
| `parallel_run` | `runners` and `scripts` (required), `max_parallel`, `artifacts`, `executor_path` | Runs several scripts at the same time, each with its own runner |
| `open_program` | `redirect_stdout`, `redirect_stderr` | Starts a program |
| `close_program` | | Stops the program that the named step started |
| `wait_for` | `url` (with `status`), `port` (with `host`) or `file` | Waits until it is ready, 60 seconds at most unless `timeout` says otherwise |
| `wait` | | Waits a number of seconds |
| `download_file` | `file_path` (required) | Downloads a file |
| `unzip_zipfile` | `zip_file_path` (required), `extract_path`, `password` | Unpacks a zip archive |
| `open_url` | `url_open_method` | Opens a URL in the default browser |
| `include` | | Takes the steps of another workflow file |

### Step Settings

| Setting | Effect |
|---------|--------|
| `continue_on_error: true` | The steps after this one run although it failed |
| `always_run: true` | This step runs although an earlier one failed or the workflow timed out |
| `retry: 2` | Tries a failed step again, twice at most. One that passes then is marked as flaky |
| `tags: [smoke]` | Lets `run --tags` and `run --skip_tags` select steps. A step without tags always runs |
| `timeout: 120` | Seconds the step may take; a runner that is still running then is stopped |
| `matrix: {BROWSER: [chrome, firefox]}` | Runs the step once for each combination of values |
| `isolated: true` | Runs the runner of a `run` or `run_folder` step as a process of its own |
| `env`, `outputs` | Variables for what the step starts, and values it hands to later steps |

The first four go with every step, the others with those where they make sense: [Step Settings](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-settings.rst).

### Variables, Secrets and Outputs

```yaml
env:
  BASE_URL: "http://127.0.0.1:${{ env.PORT || '8080' }}"
jobs:
  steps:
    - name: login
      run: tests/login.json
      with: api-runner
      outputs:
        token: {file: build/session.json, key: data.token, secret: true}

    - name: load_test
      run: tests/load.json
      with: load-runner
      env:
        API_KEY: ${{ secrets.API_KEY }}
        TOKEN: ${{ steps.login.token }}
```

`${{ env.NAME }}` is the value of an environment variable, `${{ secrets.NAME }}` the same but masked in everything TestPioneer writes, and `${{ steps.STEP.OUTPUT }}` a value from a file that an earlier step wrote. The text after `||` is used when there is no value. A variable without a value and without a default stops the workflow before its first step.

## Command Line

| Command | What it does |
|---------|--------------|
| `python -m test_pioneer run FILE...` | Runs workflows; status 1 when one did not pass |
| `python -m test_pioneer run --dry_run FILE...` | Lists the steps that would run |
| `python -m test_pioneer validate FILE...` | Checks workflows; status 1 on an error, with `--strict` also on a warning |
| `python -m test_pioneer compare REPORT...` | Shows new failures, flaky tests and slower steps since the runs before |
| `python -m test_pioneer init` | Creates a starter project in `.TestPioneer` |
| `python -m test_pioneer schema` | Prints the JSON Schema of the workflow file |
| `python -m test_pioneer -e FILE` | Runs a workflow and always exits with 0, as earlier versions did |

`run` takes `--tags`, `--skip_tags`, `--report_path`, `--report_formats`, `--artifacts_path`, `--keep_artifacts` and `--run_id`. All options: [Command Line](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/command-line.rst).

## Continuous Integration

### GitHub Actions

The action of this repository installs TestPioneer, validates the workflows, runs them and shows a summary on the page of the job:

```yaml
name: tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
      - uses: Jeffrey-Automations/TestPioneer@main    # better: a tag or a commit
        with:
          workflows: tests/*.yaml
          extras: api,load
      - name: Keep the report and the artifacts
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: testpioneer
          path: |
            report/
            artifacts/
```

On another CI system, install the package, call `validate` and `run --report_formats json,html,junit`, and publish `report/testpioneer-junit.xml`. Secrets and a comparison with earlier runs: [Continuous Integration](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/continuous-integration.rst).

### Before Each Commit and in the Editor

A hook for [pre-commit](https://pre-commit.com) checks the workflows:

```yaml
repos:
  - repo: https://github.com/Jeffrey-Automations/TestPioneer
    rev: main                                        # better: a tag or a commit
    hooks:
      - id: testpioneer-validate
        files: ^tests/.*\.yaml$                      # which files are workflows
```

An editor with a YAML language server completes keys and runner names when this is the first line of the workflow. [PyBreeze](https://github.com/Jeffrey-Automations/PyBreeze) is the visual editor of this tool family.

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/schema/testpioneer.schema.json
```

## Python API

```python
from test_pioneer import RunOptions, execute_yaml, lint_yaml

if lint_yaml("tests/test.yaml").ok:
    result = execute_yaml("tests/test.yaml", options=RunOptions(tags=["smoke"]))
    print(result.status.value, result.summary())
```

With `yaml_type="String"` both take YAML text instead of a path. See the [Python API](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst).

## Runners

| Runner | Extra | Project | For |
|--------|-------|---------|-----|
| `api-runner` | `api` | [APITestka](https://github.com/Jeffrey-Automations/APITestka) | Requests to REST APIs, with checks of the answer |
| `web-runner` | `web` | [WebRunner](https://github.com/Jeffrey-Automations/WebRunner) | Web pages in a browser |
| `load-runner` | `load` | [LoadDensity](https://github.com/Jeffrey-Automations/LoadDensity) | Load and stress tests |
| `file-runner` | `file` | [FileAutomation](https://github.com/Jeffrey-Automations/FileAutomation) | Files, archives and cloud storage |
| `gui-runner` | `gui` | [AutoControlGUI](https://github.com/Jeffrey-Automations/AutoControlGUI) | Desktop programs; needs a display |

The actions of a script are described in the project of its runner. How a package adds a runner of its own: [Runners](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst).

## Docker

`Dockerfile_NonGUI` is for API, load and web tests, `Dockerfile_GUI` adds a virtual display, Chrome and GUI automation. Both run as a user without root rights.

```bash
docker build -f Dockerfile_NonGUI -t testpioneer-nongui .
docker run --rm -v "$(pwd):/work" -w /work testpioneer-nongui python3.11 -m test_pioneer run tests/test.yaml
```

## Documentation

| To | Read |
|----|------|
| Start | [Installation](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/installation.rst), [Getting Started](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/getting-started.rst) |
| Write workflows | [The Workflow File](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/yaml-configuration.rst), [Step Types](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst), [Step Settings](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-settings.rst), [Variables, Secrets and Outputs](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst), [Runners](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst) |
| Run and check them | [Command Line](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/command-line.rst), [Validation](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/validation.rst), [Continuous Integration](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/continuous-integration.rst), [Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst) |
| Understand a result | [Reports](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/reports.rst), [Runs and Artifacts](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/artifacts.rst), [Troubleshooting](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/troubleshooting.rst) |
| Look something up | [Python API](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst), [Upgrading](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/migration.rst), [Changelog](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/changelog.rst) |

## Development

```bash
pip install -e ".[all]"
pip install pytest jsonschema
pytest
```

```text
test_pioneer/
├── cli.py              # the command line
├── executor/           # runs the steps of a workflow (execute_yaml)
├── runner/             # the runners and how packages add one
├── schema/             # the keys of a workflow and the JSON Schema
├── validation/         # YAML loader and lint rules
├── variables/          # expressions, env, outputs and masked secrets
├── artifacts/          # run IDs, collected files and what is kept
├── report/             # reads the runners' reports, writes ours, compares runs
├── process/            # programs started by open_program
└── project/            # the starter project
schema/                 # published JSON Schema
action.yml              # GitHub Action
docs/                   # documentation (Sphinx)
test/                   # tests
```

[architecture.md](architecture.md) describes how the parts work together.

## Security

Report vulnerabilities privately. The policy, supported versions and operator notes are in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
