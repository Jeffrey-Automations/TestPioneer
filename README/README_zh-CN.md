# TestPioneer

[![CI](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml/badge.svg)](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![Python](https://img.shields.io/pypi/pyversions/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](../LICENSE)

**语言：[English](../README.md) | [繁體中文](README_zh-TW.md) | 简体中文**

以 YAML 驱动的自动化测试框架，专为 CI/CD 流程设计，支持 GUI、Web、API 与负载测试，通过可插拔的 Runner 架构运作。

## 功能特色

- **多类型测试** - 通过可插拔 Runner 支持 GUI、Web、API 及负载/压力测试
- **YAML 配置** - 人类可读的测试流程，易于维护与版本控制
- **流程验证** - 执行前先以带版本的 JSON Schema 与 lint 规则检查流程
- **并行执行** - 使用不同 Runner 同时执行多个测试脚本
- **执行产物** - 每次执行都有一个 ID；失败的 Runner 其输出、退出码与文件都会保留
- **单一报告** - 所有 Runner 的结果合并成一份 JSON 与 HTML 报告，并可选择输出 JUnit XML 与供 CI 任务页面显示的 Markdown 摘要
- **视频录制** - 内置测试过程录像功能，方便调试
- **流程控制** - 可为单个步骤或整个流程设置时限、等待服务就绪，并让指定步骤在失败后仍会执行
- **变量与机密** - 从环境变量取值，机密值在日志、报告与产物中都会被遮蔽
- **重用与挑选** - 引入其他文件的步骤，并可只执行带有指定标签的步骤
- **进程管理** - 启动/终止外部程序，支持 stdout/stderr 重定向
- **跨平台** - 支持 Windows、macOS 及 Linux（Python 3.11+）

## 系统要求

- Python 3.11 及以上（CI 测试 3.11 到 3.14）
- 安装 TestPioneer 时会一并安装各 Runner 包：`je_web_runner`、`je_api_testka`、`je_load_density` 和 `automation-file`，以及 `psutil` 和 `pyyaml`。从 1.0 版起，单纯安装不再附带这些包：请用 extra 指定要用的 Runner，现在就可以这样写
- `gui-runner` 和屏幕录制需要 `gui` extra，会加装 `je_auto_control`

## 安装

```bash
pip install test_pioneer
```

在 1.0 版之前，这会附带上述四个 Runner 包。先指定要用的 Runner，届时就不受影响：

```bash
pip install "test_pioneer[all]"        # web、api、load 和 file
pip install "test_pioneer[web,api]"    # 只装会用到的
pip install "test_pioneer[all,gui]"    # 再加上 GUI 自动化与屏幕录制
```

## 快速开始

一个完整的示例：流程会启动一个小网站，用 API Runner 测试它，接着并行执行一个 API 脚本与一个负载测试。只需要 `pip install test_pioneer`，不需要浏览器，也不需要任何外部服务。

### 1. 项目结构

```text
my_project/
├── tests/
│   ├── test.yaml          # 流程
│   ├── api_smoke.json     # API Runner 脚本
│   ├── api_pages.json     # API Runner 脚本
│   └── load_home.json     # 负载 Runner 脚本
└── site/
    └── index.html         # 示例所提供并测试的页面
```

创建这些文件夹与页面。

```bash
mkdir tests
mkdir site
echo "<html><body>hello</body></html>" > site/index.html
```

### 2. Runner 脚本

Runner 脚本是一份 JSON 动作列表。每个脚本的最后一个动作都是写出该 Runner 的报告。

`tests/api_smoke.json`

```json
[
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
]
```

`tests/api_pages.json` 故意请求一个不存在的页面，用来演示失败时的样子。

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

### 3. 流程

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

步骤按顺序执行。`run` 用一个 Runner 执行一个脚本；`wait_for` 等到网站有响应为止；`parallel_run` 为每个脚本各启动一个进程，并等待全部结束。步骤失败会停止执行，但设了 `always_run` 的步骤仍会执行，所以网站一定会被关闭。以相对名称写出的报告会放进该次执行的产物目录，TestPioneer 由此读取；若 Runner 把文件写在别处，请在步骤加上 `artifacts: ["path/to/file"]`。所有路径都相对于你启动 TestPioneer 的目录。

### 4. 验证

```bash
python -m test_pioneer validate tests/test.yaml
```

```text
Checked 1 file(s): 0 error(s), 0 warning(s)
```

不会执行任何步骤。命令会检查 YAML 语法、流程 JSON Schema 与 lint 规则，并为每个问题标出行号与列号，例如：

```text
tests/test.yaml:16:13: error: jobs.steps[2].with: 'api-runer' is not one of: gui-runner, web-runner, api-runner, load-runner, file-runner. Did you mean 'api-runner'? [schema-enum]
```

只要有错误，命令就以状态码 1 结束。`--strict` 会让警告也视为失败，`--format json` 则输出给工具使用的结构化诊断。`python -m test_pioneer schema` 会打印 JSON Schema，同一份内容也发布于 [`schema/testpioneer.schema.json`](../schema/testpioneer.schema.json)。

### 5. 在本机执行

```bash
python -m test_pioneer run tests/test.yaml
```

```text
Run 20261008T041404Z-1c9e7a52 failed: 3 runner execution(s) (2 passed, 1 failed); artifacts: artifacts/20261008T041404Z-1c9e7a52; 99 recorded test(s), 1 not passed
Report: report/testpioneer-report.json
Report: report/testpioneer-report.html
```

这次执行失败，命令以状态码 1 结束，因为 `api_pages.json` 记录了一条失败的请求。（记录的测试数量每次执行都不同：它包含负载测试的每一个请求。）打开 `report/testpioneer-report.html` 就能看到是哪一条。接着创建那个页面，再执行一次：

```bash
echo "<html><body>found</body></html>" > site/missing.html
python -m test_pioneer run tests/test.yaml
```

```text
Run 20261008T041429Z-427f5a29 passed: 3 runner execution(s) (3 passed); 99 recorded test(s), 0 not passed
Report: report/testpioneer-report.json
Report: report/testpioneer-report.html
```

`python -m test_pioneer -e tests/test.yaml` 会执行同一个流程并写出相同的文件，但始终以状态码 0 结束，与先前的版本相同。在 Python 中：

```python
from test_pioneer import execute_yaml

result = execute_yaml("tests/test.yaml")
print(result.status.value, result.summary())
```

### 6. 输出放在哪里

| 路径 | 何时写出 | 内容 |
|------|----------|------|
| `report/testpioneer-report.html` | 每次执行 | 整次执行的单一页面：步骤、每次 Runner 执行、它记录的测试，以及指向其产物的链接 |
| `report/testpioneer-report.json` | 每次执行 | 给程序读取的同一份结果。`--report_formats json,html,junit` 会另外写出 `report/testpioneer-junit.xml` |
| `artifacts/<run-id>/runners/<runner>/<nn>-<step>/` | Runner 未通过时 | `stdout.log`、`stderr.log`、Runner 自己的报告，以及放有 `artifacts:` 所列文件的 `collected/` |
| `artifacts/<run-id>/testpioneer/` | 执行未通过时 | `execution.log`（TestPioneer 做了什么）与 `manifest.json`（结果） |
| `test_pioneer.log` | 设置了 `pioneer_log` 时 | 步骤日志 |
| `site_out.log`、`site_err.log` | 设置了 `redirect_stdout` / `redirect_stderr` 时 | `open_program` 所启动程序的输出 |

通过的执行不会在 `artifacts/` 下留下任何东西。`--keep_artifacts always`，或在流程中写 `keep_artifacts: always`，会全部保留；`artifacts_path` 与 `report_path` 可改变这两个文件夹的位置。

若 `<artifacts_path>/<run-id>/` 已存在，会在录制或执行步骤前拒绝此次运行。保留先前证据时请使用新的 `--run_id`；两次同时运行不能取得同一目录。清理只会移除此运行拥有的目录。

### 7. 在 CI 中执行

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

流程有误时，`validate` 在几秒内就让任务失败；测试失败时，`run` 让任务失败；不论结果如何，上传步骤都会保留报告。

### 8. 在编辑器中打开流程

[PyBreeze](https://github.com/Jeffrey-Automations/PyBreeze) 是这个工具家族的可视化编辑器。任何带有 YAML language server 的编辑器，只要流程的第一行是下面这一行，就能按 Schema 补全键名与 Runner 名称：

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/schema/testpioneer.schema.json
```

编辑器也能检查尚未保存的内容：`python -m test_pioneer validate --format json -` 会从标准输入读取流程，并输出带有行号与列号的问题。

创建起始项目：

```bash
python -m test_pioneer init
```

`python -m test_pioneer run tests/*.yaml` 会依次执行多个流程。每个流程有自己的报告文件夹，例如 `report/test/`；其中一个失败不影响其他流程执行。加上 `--dry_run` 则只列出步骤。

### 9. 疑难排查

| 现象 | 原因与解法 |
|------|------------|
| `validate` 报告 `missing-file` | 脚本路径相对于你执行命令的目录。请从项目根目录执行，或加上 `--base_dir`。 |
| 每个 Runner 都正常结束，执行却是 `failed` | 有 Runner 在自己的报告中记录了失败的测试。HTML 报告会列出它；原始文件在 `artifacts/<run-id>/runners/` 下。 |
| 警告 `artifact pattern ... matched no file written by this runner` | 脚本没有写出步骤在 `artifacts:` 所列的文件：最后一个动作不是 `*_generate_json_report`、路径不同，或（Web 与 GUI Runner）没有用 `WR_set_record_enable` / `AC_set_record_enable` 开启记录。 |
| 测试失败了，CI 任务却没有失败 | 任务使用的是 `-e`，它始终以状态码 0 结束。请改用 `run`。 |
| 报告某个 Runner 未安装 | 安装消息中指出的 extra，例如 `pip install test_pioneer[gui]`。 |
| `start_site` 失败，或 API 测试连不上 | `python` 不在 `PATH` 中（在 `open_program` 改用 `python3` 或完整路径），或 8765 端口已被占用。 |

## 流程参考

### 顶层键

| 键 | 含义 |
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

### 步骤类型

每个步骤都有 `name` 和一个动作键。每个步骤也都能设置 `continue_on_error: true`（失败时继续往下执行）与 `always_run: true`（先前的步骤失败或流程超时后仍会执行）。`retry: 2` 会重试失败的步骤，最多两次；重试后才通过的步骤会标为不稳定（flaky）。执行、下载或等待类的步骤还能用 `matrix: {BROWSER: [chrome, firefox]}` 让每个值各跑一次，并用 `outputs` 把值交给后面的步骤，写成 `${{ steps.NAME.OUTPUT }}`。`tags: [smoke]` 为步骤加上标签，供 `run --tags` 与 `run --skip_tags` 挑选；没有标签的步骤始终执行。

| 动作键 | 其他键 | 作用 |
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

`with` 和 `runners` 填入 [可用 Runner](#可用-runner) 列出的 Runner 名称。完整规则见 JSON Schema（`python -m test_pioneer schema`）和[步骤类型](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst)文档。

### 变量与机密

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

`${{ env.NAME }}` 会替换为环境变量的值；未设置时则用 `||` 后面的文本。`${{ secrets.NAME }}` 的作用相同，并会在日志、报告与产物中遮蔽该值。变量未设置又没有默认文本时，流程在第一个步骤之前就会停止。`env` 也会为流程所启动的 Runner 与程序设置这些变量。详见[变量与机密](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst)。

## 命令行

| 命令 | 退出码 |
|---------|-------------|
| `python -m test_pioneer run FILE... [--dry_run] [--run_id ID] [--artifacts_path DIR] [--keep_artifacts on_failure\|always\|never] [--report_path DIR] [--report_formats json,html,junit,markdown\|none] [--tags TAGS] [--skip_tags TAGS]` | 每次执行都通过为 0，有任何一次未通过为 1。`--dry_run` 只列出步骤 |
| `python -m test_pioneer validate FILE... [--format text\|json] [--strict] [--base_dir DIR] [--no_file_check]` | 1 on an error (or a warning with `--strict`); `-` reads one workflow from standard input |
| `python -m test_pioneer compare REPORT... [--format text\|json\|markdown] [--fail_on_new]` | 比较每个流程最新一次执行与先前的执行：新增的失败、不稳定的测试、变慢的步骤。加上 `--fail_on_new` 且有新增的失败时为 1 |
| `python -m test_pioneer schema` | Prints the workflow JSON Schema |
| `python -m test_pioneer init` | 在 `.TestPioneer` 创建模板项目；已存在时为 1 |
| `python -m test_pioneer -e FILE` | Executes the workflow and always exits 0 (the earlier behaviour) |

## Python API

```python
from test_pioneer import RunOptions, execute_yaml, lint_yaml, validate_yaml, get_yaml_schema

problems = lint_yaml("tests/test.yaml")          # schema and lint rules, nothing is executed
if problems.ok:
    result = execute_yaml("tests/test.yaml", options=RunOptions(keep_artifacts="always"))
    print(result.status.value, result.summary())
```

`execute_yaml` 和验证函数也能以 `yaml_type="String"` 接受 YAML 文本。`create_template_dir()` 会在当前目录的 `.TestPioneer/` 下创建示例项目。

## Docker

`Dockerfile_NonGUI`（API、负载和网页测试）与 `Dockerfile_GUI`（加上 Xvfb、Chrome 和 `je_auto_control`）会构建基于 Python 3.11 的 Ubuntu 24.04 镜像，并以非 root 用户 `pioneer` 运行。两者都有 `selftest` 阶段，会运行 `docker_non_gui_test/` 或 `docker_gui_test/` 自带的示例：

```bash
docker build -f Dockerfile_NonGUI -t testpioneer-nongui .
docker build -f Dockerfile_NonGUI --target selftest -t testpioneer-nongui-selftest .
docker run --rm testpioneer-nongui-selftest
```

在镜像中运行自己的流程，请见 [Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst)。

## 项目结构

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

## 文档

完整文档在 [`docs/`](https://github.com/Jeffrey-Automations/TestPioneer/tree/main/docs)。

- [快速开始](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/getting-started.rst)
- [YAML 配置](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/yaml-configuration.rst)
- [验证](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/validation.rst)
- [执行 ID 与产物](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/artifacts.rst)
- [合并报告](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/reports.rst)
- [Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst)
- [步骤类型](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst)
- [变量与机密](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst)
- [Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst)
- [API 参考](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst)

## 可用 Runner

| Runner | 包 | 说明 |
|--------|---|------|
| `gui-runner` | [AutoControlGUI](https://github.com/Jeffrey-Automations/AutoControlGUI) | 桌面 GUI 自动化 |
| `web-runner` | [WebRunner](https://github.com/Jeffrey-Automations/WebRunner) | 网页浏览器自动化 |
| `api-runner` | [APITestka](https://github.com/Jeffrey-Automations/APITestka) | REST API 测试 |
| `load-runner` | [LoadDensity](https://github.com/Jeffrey-Automations/LoadDensity) | 负载与压力测试 |
| `file-runner` | [FileAutomation](https://github.com/Jeffrey-Automations/FileAutomation) | 文件、压缩包与云存储操作（`FA_*`） |

已安装的包也能加入自己的 Runner，请见 [Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst)。

## 安全

请私下报告漏洞。政策、支持版本与操作者注意事项见 [SECURITY.md](../SECURITY.md)。

## 许可证

[MIT](../LICENSE)
