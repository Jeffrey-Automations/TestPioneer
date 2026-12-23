# TestPioneer

[![CI](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml/badge.svg)](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![Python](https://img.shields.io/pypi/pyversions/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Language: English | [繁體中文](README/README_zh-TW.md) | [简体中文](README/README_zh-CN.md)**

A YAML-driven automation test framework for CI/CD pipelines, supporting GUI, Web, API, and Load testing through pluggable runners.

## Features

- **Multi-type testing** - GUI, Web, API, and Load/Stress testing via pluggable runners
- **YAML configuration** - Human-readable test workflows, easy to maintain and version control
- **Workflow validation** - Check a workflow against a versioned JSON Schema and lint rules before anything runs
- **Parallel execution** - Run multiple test scripts concurrently with different runners
- **Run artifacts** - Every run has an ID; the output, exit code and files of each runner that fails are kept
- **One report** - The results of every runner are merged into a single JSON and HTML report, with optional JUnit XML and a Markdown summary for the CI job page
- **Video recording** - Optional screen recording of a run (`recording_path`, needs the `gui` extra)
- **Flow control** - Time limits for a step or the whole workflow, waiting until a service is ready, and steps that run even after a failure
- **Variables and secrets** - Values from environment variables, with secrets masked in logs, reports and artifacts
- **Reuse and selection** - Include steps from other files, and run only the steps with a given tag
- **Process management** - Launch/terminate external programs with stdout/stderr redirection
- **Cross-platform** - Windows, macOS, and Linux (Python 3.11+)

## Requirements

- Python 3.11 or newer (3.11 to 3.14 are tested in CI)
- The runner packages are installed with TestPioneer: `je_web_runner`, `je_api_testka`, `je_load_density` and `automation-file`, together with `psutil` and `pyyaml`. From version 1.0 on a plain installation will not bring them: name the ones you use as extras, which already works
- `gui-runner` and screen recording need the `gui` extra, which adds `je_auto_control`

## Installation

```bash
pip install test_pioneer
```

Until version 1.0 this brings the four runner packages above. Name what you use, and nothing changes for you then:

```bash
pip install "test_pioneer[all]"        # web, api, load and file
pip install "test_pioneer[web,api]"    # only the ones you use
pip install "test_pioneer[all,gui]"    # GUI automation and screen recording too
```

## Quick Start

One complete example: a workflow that starts a small web site, tests it with the API runner, then runs an API script and a load test in parallel. It needs only `pip install test_pioneer`; no browser and no external service.

### 1. Project Layout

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

Create the folders and the page.

```bash
mkdir tests
mkdir site
echo "<html><body>hello</body></html>" > site/index.html
```

### 2. Runner Scripts

A runner script is a JSON list of actions. Each one ends by writing its runner's report.

`tests/api_smoke.json`

```json
[
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
]
```

`tests/api_pages.json` requests a page that does not exist, on purpose, to show what a failure looks like.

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

### 3. The Workflow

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

Steps run in order. `run` executes one script with one runner; `wait_for` waits until the site answers, and `parallel_run` starts one process per script and waits for all of them. A failed step stops the run, but `always_run` steps still run, so the site is always closed. A report with a relative name goes into the run's artifact directory, where TestPioneer reads it; for a file that a runner writes somewhere else, add `artifacts: ["path/to/file"]` to the step. Every path is relative to the directory you start TestPioneer in.

### 4. Validate

```bash
python -m test_pioneer validate tests/test.yaml
```

```text
Checked 1 file(s): 0 error(s), 0 warning(s)
```

Nothing is executed. The YAML syntax, the workflow JSON Schema and the lint rules are checked, and each problem is reported with its line and column, for example:

```text
tests/test.yaml:16:13: error: jobs.steps[2].with: 'api-runer' is not one of: gui-runner, web-runner, api-runner, load-runner, file-runner. Did you mean 'api-runner'? [schema-enum]
```

The command exits with status 1 on an error. `--strict` also fails on warnings, and `--format json` prints structured diagnostics for tools. `python -m test_pioneer schema` prints the JSON Schema, which is also published as [`schema/testpioneer.schema.json`](schema/testpioneer.schema.json).

### 5. Run Locally

```bash
python -m test_pioneer run tests/test.yaml
```

```text
Run 20261008T041404Z-1c9e7a52 failed: 3 runner execution(s) (2 passed, 1 failed); artifacts: artifacts/20261008T041404Z-1c9e7a52; 99 recorded test(s), 1 not passed
Report: report/testpioneer-report.json
Report: report/testpioneer-report.html
```

The run failed, and the command exited with status 1, because `api_pages.json` recorded a failed request. (The number of recorded tests changes from run to run: it includes every request of the load test.) Open `report/testpioneer-report.html` to see which one. Then create the page and run again:

```bash
echo "<html><body>found</body></html>" > site/missing.html
python -m test_pioneer run tests/test.yaml
```

```text
Run 20261008T041429Z-427f5a29 passed: 3 runner execution(s) (3 passed); 99 recorded test(s), 0 not passed
Report: report/testpioneer-report.json
Report: report/testpioneer-report.html
```

`python -m test_pioneer -e tests/test.yaml` executes the same workflow and writes the same files, but always exits with status 0, as it did in earlier versions. In Python:

```python
from test_pioneer import execute_yaml

result = execute_yaml("tests/test.yaml")
print(result.status.value, result.summary())
```

### 6. Where the Output Goes

| Path | Written | Content |
|------|---------|---------|
| `report/testpioneer-report.html` | Every run | One page for the whole run: steps, each runner execution, the tests it recorded, links to its artifacts |
| `report/testpioneer-report.json` | Every run | The same result for programs. `--report_formats json,html,junit` adds `report/testpioneer-junit.xml` |
| `artifacts/<run-id>/runners/<runner>/<nn>-<step>/` | A runner that did not pass | `stdout.log`, `stderr.log`, the runner's own report, and `collected/` with the files named under `artifacts:` |
| `artifacts/<run-id>/testpioneer/` | A run that did not pass | `execution.log` (what TestPioneer did) and `manifest.json` (the result) |
| `test_pioneer.log` | When `pioneer_log` is set | Step log |
| `site_out.log`, `site_err.log` | When `redirect_stdout` / `redirect_stderr` are set | Output of the program started by `open_program` |

A run that passed leaves nothing under `artifacts/`. `--keep_artifacts always`, or `keep_artifacts: always` in the workflow, keeps everything; `artifacts_path` and `report_path` move the two folders.

An existing `<artifacts_path>/<run-id>/` is refused before recording or executing steps. Choose a new `--run_id` when keeping earlier evidence; two simultaneous runs cannot claim the same directory. Cleanup only removes directories owned by the current execution.

### 7. Run in CI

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
      - run: pip install "test_pioneer[all]"
      - name: Validate the workflow
        run: python -m test_pioneer validate tests/test.yaml
      - name: Run the workflow
        run: python -m test_pioneer run tests/test.yaml --report_formats json,html,junit
      - name: Keep the report and the artifacts
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: testpioneer
          path: |
            report/
            artifacts/
```

`validate` fails the job in seconds when the workflow is wrong, `run` fails it when a test fails, and the upload step keeps the report either way.

### 8. Open the Workflow in an Editor

[PyBreeze](https://github.com/Jeffrey-Automations/PyBreeze) is the visual editor of this tool family. Any editor with a YAML language server completes keys and runner names from the schema when the workflow starts with this line:

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/schema/testpioneer.schema.json
```

An editor can also check text that is not saved yet: `python -m test_pioneer validate --format json -` reads the workflow from standard input and prints its problems with line and column.

A starter project, whose workflow runs as it is, is created in `.TestPioneer` with:

```bash
python -m test_pioneer init
```

`python -m test_pioneer run tests/*.yaml` runs several workflows one after the other. Each has its own report folder, such as `report/test/`, and one that fails does not keep the others from running. With `--dry_run` the steps are only listed.

### 9. Troubleshooting

| What you see | Cause and fix |
|--------------|---------------|
| `validate` reports `missing-file` | Script paths are relative to the directory you run from. Run from the project root, or pass `--base_dir`. |
| The run is `failed` although every runner exited normally | A runner recorded a failed test in its report. The HTML report lists it; the raw file is under `artifacts/<run-id>/runners/`. |
| Warning `artifact pattern ... matched no file written by this runner` | The script did not write the file that the step names under `artifacts:`: its last action is not a `*_generate_json_report`, the path is a different one, or (web and GUI runners) recording was not switched on with `WR_set_record_enable` / `AC_set_record_enable`. |
| A failed test does not fail the CI job | The job uses `-e`, which always exits with status 0. Use `run`. |
| A runner is reported as not installed | Install the extra that the message names, such as `pip install test_pioneer[gui]`. |
| `start_site` fails, or the API tests cannot connect | `python` is not on the `PATH` (use `python3` or a full path in `open_program`), or port 8765 is taken. |

## Workflow Reference

### Top-level keys

| Key | Meaning |
|-----|---------|
| `jobs.steps` | The list of steps, run in order |
| `pioneer_log` | Log file of the steps |
| `recording_path` | Screen recording of the run, path without extension (needs `test_pioneer[gui]`) |
| `artifacts_path` | Directory that receives `<run-id>/` (default `artifacts`) |
| `keep_artifacts` | `on_failure` (default), `always` or `never` |
| `report_path` | Directory of the consolidated report (default `report`) |
| `report_formats` | Any of `json`, `html`, `junit`, `markdown` (default `json`, `html`); an empty list writes no report |
| `timeout` | Seconds the whole workflow may take (no limit by default) |
| `env` | Environment variables of every runner and program the workflow starts |

### Step types

Every step has a `name` and one action key. Every step also takes `continue_on_error: true`, to go on when it fails, and `always_run: true`, to run after an earlier step failed or the workflow timed out. `retry: 2` tries a failed step again, twice at most; one that passes then is marked as flaky. On steps that run, fetch or wait for something, `matrix: {BROWSER: [chrome, firefox]}` runs the step once per value, and `outputs` hands values to later steps as `${{ steps.NAME.OUTPUT }}`. `tags: [smoke]` labels a step for `run --tags` and `run --skip_tags`; a step without tags always runs.

| Action key | Other keys | What it does |
|------------|------------|--------------|
| `include` | `env` | Takes the steps of another workflow file |
| `run` | `with` (required), `artifacts`, `timeout`, `isolated`, `env` | Runs one JSON action file with one runner |
| `run_folder` | `with` (required), `artifacts`, `timeout`, `isolated`, `env` | Runs every `*.json` file of a folder, in name order |
| `parallel_run` | `runners`, `scripts`, `executor_path`, `artifacts`, `max_parallel`; `timeout`, `env` beside it | Starts one process per script, one runner per script, and waits for all of them |
| `open_url` | `url_open_method` (`open`, `open_new`, `open_new_tab`) | Opens a URL in the default browser |
| `download_file` | `file_path` (required) | Downloads a file |
| `wait` | | Waits the given number of seconds |
| `wait_for` | `url` (with `status`), `port` (with `host`) or `file`; `timeout` beside it | Waits until it is ready, 60 seconds at most by default |
| `open_program` | `redirect_stdout`, `redirect_stderr`, `env` | Starts a program or command line |
| `close_program` | | Closes the program started by the named `open_program` step |
| `unzip_zipfile` | `zip_file_path` (required), `password`, `extract_path` | Extracts a zip archive |

`with` and `runners` take the runner names listed under [Available Runners](#available-runners). The full rules are in the JSON Schema (`python -m test_pioneer schema`) and in the [Step Types](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst) documentation.

### Variables and Secrets

```yaml
env:
  BASE_URL: http://127.0.0.1:${{ env.PORT || '8080' }}
jobs:
  steps:
    - name: load_test
      run: tests/load.json
      with: load-runner
      env:
        API_TOKEN: ${{ secrets.API_TOKEN }}
```

`${{ env.NAME }}` is replaced by an environment variable, or by the text after `||` when it is not set. `${{ secrets.NAME }}` does the same and masks the value in logs, reports and artifacts. A variable that is not set and has no default stops the workflow before its first step. `env` also sets the variables for the runners and programs the workflow starts. See [Variables and Secrets](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst).

## Command Line

| Command | Exit status |
|---------|-------------|
| `python -m test_pioneer run FILE... [--dry_run] [--run_id ID] [--artifacts_path DIR] [--keep_artifacts on_failure\|always\|never] [--report_path DIR] [--report_formats json,html,junit,markdown\|none] [--tags TAGS] [--skip_tags TAGS]` | 0 when every run passed, 1 when one did not. `--dry_run` only lists the steps |
| `python -m test_pioneer validate FILE... [--format text\|json] [--strict] [--base_dir DIR] [--no_file_check]` | 1 on an error (or a warning with `--strict`); `-` reads one workflow from standard input |
| `python -m test_pioneer compare REPORT... [--format text\|json\|markdown] [--fail_on_new]` | Compares the newest run of each workflow with the runs before it: new failures, flaky tests, slower steps. 1 with `--fail_on_new` when there is a new failure |
| `python -m test_pioneer schema` | Prints the workflow JSON Schema |
| `python -m test_pioneer init` | Creates a starter project in `.TestPioneer`; 1 when it is there already |
| `python -m test_pioneer -e FILE` | Executes the workflow and always exits 0 (the earlier behaviour) |

## Python API

```python
from test_pioneer import RunOptions, execute_yaml, lint_yaml, validate_yaml, get_yaml_schema

problems = lint_yaml("tests/test.yaml")          # schema and lint rules, nothing is executed
if problems.ok:
    result = execute_yaml("tests/test.yaml", options=RunOptions(keep_artifacts="always"))
    print(result.status.value, result.summary())
```

`execute_yaml` and the validation functions also take YAML text with `yaml_type="String"`. `create_template_dir()` creates a starter project under `.TestPioneer/` in the current directory.

## Docker

`Dockerfile_NonGUI` (API, load and web tests) and `Dockerfile_GUI` (adds Xvfb, Chrome and `je_auto_control`) build an Ubuntu 24.04 image with Python 3.11 that runs as the non-root user `pioneer`. Each has a `selftest` stage that runs the bundled sample in `docker_non_gui_test/` or `docker_gui_test/`:

```bash
docker build -f Dockerfile_NonGUI -t testpioneer-nongui .
docker build -f Dockerfile_NonGUI --target selftest -t testpioneer-nongui-selftest .
docker run --rm testpioneer-nongui-selftest
```

See [Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst) for running your own workflows in the images.

## Project Layout

```text
test_pioneer/
├── cli.py              # python -m test_pioneer: run, validate, schema, -e
├── executor/           # step handlers and the workflow executor (execute_yaml)
├── runner/             # runner registry and adapters (gui/web/api/load/file-runner)
├── schema/             # workflow vocabulary and JSON Schema
├── validation/         # YAML loader and lint rules
├── variables/          # expressions, env and masked secrets
├── artifacts/          # run IDs, artifact collection and keep policy
├── report/             # consolidated JSON, HTML, JUnit and Markdown reports
├── process/            # programs started by open_program
└── project/            # create_template_dir starter project
schema/testpioneer.schema.json   # published workflow schema
docs/                   # Sphinx documentation
test/                   # tests
```

## Documentation

The full documentation is in [`docs/`](https://github.com/Jeffrey-Automations/TestPioneer/tree/main/docs).

- [Getting Started](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/getting-started.rst)
- [YAML Configuration](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/yaml-configuration.rst)
- [Validation](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/validation.rst)
- [Run IDs and Artifacts](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/artifacts.rst)
- [Consolidated Report](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/reports.rst)
- [Runners](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst)
- [Step Types](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst)
- [Variables and Secrets](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst)
- [Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst)
- [API Reference](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst)

## Available Runners

| Runner | Package | Description |
|--------|---------|-------------|
| `gui-runner` | [AutoControlGUI](https://github.com/Jeffrey-Automations/AutoControlGUI) | Desktop GUI automation |
| `web-runner` | [WebRunner](https://github.com/Jeffrey-Automations/WebRunner) | Web browser automation |
| `api-runner` | [APITestka](https://github.com/Jeffrey-Automations/APITestka) | REST API testing |
| `load-runner` | [LoadDensity](https://github.com/Jeffrey-Automations/LoadDensity) | Load & stress testing |
| `file-runner` | [FileAutomation](https://github.com/Jeffrey-Automations/FileAutomation) | File, archive and cloud-storage actions (`FA_*`) |

An installed package can add its own runner; see [Runners](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst).

## Security

Report vulnerabilities privately. The policy, supported versions, and operator notes are in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
