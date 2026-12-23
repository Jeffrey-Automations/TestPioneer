# TestPioneer

[![CI](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml/badge.svg)](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![Python](https://img.shields.io/pypi/pyversions/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](../LICENSE)

**语言：[English](../README.md) | [繁體中文](README_zh-TW.md) | 简体中文**

TestPioneer 用一个 YAML 文件运行自动化测试：API、网页、负载、GUI 与文件脚本可以依次运行，也可以同时运行，连同它们需要的服务器与文件一起处理。每次运行都会生成一份报告，并以 CI 能判断的状态码结束。

![一次失败运行的报告：一句话说明结果、按时间排列的步骤，以及失败的请求与消息](https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/docs/images/report.png)

## 功能

- **一个文件涵盖所有测试。** 五种 Runner 分别处理 API、网页、负载、文件与桌面程序，使用同一组简单的键。已安装的包还能加入更多 Runner。
- **负责准备与清理。** 启动被测服务器、等到它有响应、下载并解压数据；即使测试失败，也会关闭服务器。
- **说明哪里失败、为什么失败。** 所有 Runner 的报告合并成一份 HTML 与 JSON 报告，另有供 CI 使用的 JUnit XML 与 Markdown。每个失败的 Runner 都会留下输出与文件。
- **运行前先找出错误。** `validate` 按 JSON Schema 与 lint 规则检查流程，并指出是哪一行。
- **应对真实的测试项目。** 时间限制、会标记不稳定测试的重试、同一步骤的多种变化、标签、共用步骤，以及与之前运行的比较。
- **机密不写进文件。** 值取自环境变量；机密在日志、报告与产物中都会遮蔽。

## 安装

需要 Python 3.11 或更高版本，支持 Windows、macOS 与 Linux。

```bash
pip install "test_pioneer[all]"        # API、网页、负载与文件 Runner
pip install "test_pioneer[web,api]"    # 只安装用得到的
pip install "test_pioneer[all,gui]"    # 再加上 GUI 自动化与屏幕录像
```

不加 extra 的 `pip install test_pioneer` 只安装引擎，不含任何 Runner，足以验证流程与比较运行结果。1.0 之前的版本会一并安装 `all` 所含的 Runner，请参阅[升级说明](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/migration.rst)。

## 快速开始

这是一个完整的示例：流程会启动一个小网站、用 API Runner 测试它，再同时运行一个 API 脚本与一个负载测试。不需要浏览器，也不需要外部服务。

### 1. 创建文件

```text
my_project/
├── tests/
│   ├── test.yaml          # 流程
│   ├── api_smoke.json     # API Runner 脚本
│   ├── api_pages.json     # API Runner 脚本
│   └── load_home.json     # 负载 Runner 脚本
└── site/
    └── index.html         # 示例所提供并测试的网页
```

```bash
mkdir tests
mkdir site
echo "<html><body>hello</body></html>" > site/index.html
```

Runner 脚本是一个由动作组成的 JSON 列表。这里的每个脚本最后都会写出该 Runner 的报告，这样每一项测试才会出现在整次运行的报告中。

`tests/api_smoke.json`

```json
[
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
]
```

`tests/api_pages.json` 故意请求一个不存在的网页，用来演示失败的样子。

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

步骤依次运行。步骤失败时流程就会停止，只有设置了 `always_run` 的步骤仍会运行，因此网站一定会被关闭。所有路径都相对于你启动 TestPioneer 的目录。

### 2. 检查并运行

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

`validate` 不会运行任何东西。`run` 在运行未通过时以状态码 1 结束。这一次是故意失败的；记录的测试数量每次都不同，因为负载测试的每个请求都算一项。

### 3. 阅读报告并修正

`report/testpioneer-report.html` 就是上方图片中的页面。它指出找不到 `missing.html`，所以创建这个文件，再运行一次：

```bash
echo "<html><body>found</body></html>" > site/missing.html
python -m test_pioneer run tests/test.yaml
```

| 路径 | 何时写出 | 内容 |
|------|----------|------|
| `report/` | 每次运行，并取代前一次的报告 | 给人看的报告（HTML）与给程序读取的报告（JSON） |
| `artifacts/<run-id>/runners/` | Runner 未通过时 | 它的输出、它自己的报告，以及步骤在 `artifacts` 列出的文件 |
| `artifacts/<run-id>/testpioneer/` | 运行未通过时 | `execution.log`（TestPioneer 做了什么）与 `manifest.json`（结果） |

遇到问题请见[疑难解答](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/troubleshooting.rst)。`python -m test_pioneer init` 会创建一个更小的项目，供你从那里开始。

## 编写流程

### 顶层键

| 键 | 含义 |
|----|------|
| `jobs.steps` | 步骤列表，依次运行。唯一必填的键 |
| `env` | 流程所启动的每个 Runner 与程序的环境变量 |
| `timeout` | 整个流程最多可用的秒数（默认不限制） |
| `pioneer_log` | 步骤日志的文件 |
| `recording_path` | 整次运行的屏幕录像，路径不含扩展名（需要 `gui` extra） |
| `report_path`、`report_formats` | 报告的目录（默认 `report`）与格式：`json`、`html`、`junit`、`markdown`（默认为前两种）；空列表表示不写报告 |
| `artifacts_path`、`keep_artifacts` | 产物的目录（默认 `artifacts`）与保留方式：`on_failure`（默认，未通过才保留）、`always`（一律保留）或 `never`（不保留） |

### 步骤类型

每个步骤都有一个在流程中不重复的 `name`，以及一个动作：

| 动作 | 所属的其他键 | 作用 |
|------|--------------|------|
| `run` | `with`（必填）、`artifacts` | 用一个 Runner 运行一个脚本 |
| `run_folder` | `with`（必填）、`artifacts` | 按文件名顺序运行文件夹中的每个 `*.json` 脚本 |
| `parallel_run` | `runners` 与 `scripts`（必填）、`max_parallel`、`artifacts`、`executor_path` | 同时运行多个脚本，每个脚本有自己的 Runner |
| `open_program` | `redirect_stdout`、`redirect_stderr` | 启动程序 |
| `close_program` | | 关闭指定步骤所启动的程序 |
| `wait_for` | `url`（可加 `status`）、`port`（可加 `host`）或 `file` | 等到就绪为止；未设 `timeout` 时最多 60 秒 |
| `wait` | | 等待指定的秒数 |
| `download_file` | `file_path`（必填） | 下载文件 |
| `unzip_zipfile` | `zip_file_path`（必填）、`extract_path`、`password` | 解压 zip 文件 |
| `open_url` | `url_open_method` | 在默认浏览器打开网址 |
| `include` | | 纳入另一个流程文件的步骤 |

### 步骤设置

| 设置 | 效果 |
|------|------|
| `continue_on_error: true` | 这个步骤失败时，后面的步骤仍会运行 |
| `always_run: true` | 之前的步骤失败或流程超时后，这个步骤仍会运行 |
| `retry: 2` | 失败时重试，最多两次。重试后才通过的步骤会标记为不稳定（flaky） |
| `tags: [smoke]` | 供 `run --tags` 与 `run --skip_tags` 挑选步骤。没有标签的步骤一律运行 |
| `timeout: 120` | 这个步骤最多可用的秒数；时间到了仍在运行的 Runner 会被停止 |
| `matrix: {BROWSER: [chrome, firefox]}` | 每一种值的组合各运行一次 |
| `isolated: true` | 让 `run` 或 `run_folder` 步骤的 Runner 在独立的进程中运行 |
| `env`、`outputs` | 给这个步骤所启动程序的变量，以及交给后面步骤的值 |

前四项适用于所有步骤，其余只适用于有意义的步骤，详见[步骤设置](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-settings.rst)。

### 变量、机密与输出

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

`${{ env.NAME }}` 是环境变量的值；`${{ secrets.NAME }}` 也是，但会在 TestPioneer 写出的所有内容中遮蔽；`${{ steps.STEP.OUTPUT }}` 则取自之前步骤所写文件中的值。没有值时会使用 `||` 后面的文字。变量没有值又没有默认文字时，流程在第一个步骤之前就会停止。

## 命令行

| 命令 | 作用 |
|------|------|
| `python -m test_pioneer run FILE...` | 运行流程；有任何一次未通过时状态码为 1 |
| `python -m test_pioneer run --dry_run FILE...` | 只列出会运行的步骤 |
| `python -m test_pioneer validate FILE...` | 检查流程；有错误时状态码为 1，加上 `--strict` 则警告也算 |
| `python -m test_pioneer compare REPORT...` | 列出与之前运行相比新增的失败、不稳定的测试与变慢的步骤 |
| `python -m test_pioneer init` | 在 `.TestPioneer` 创建起始项目 |
| `python -m test_pioneer schema` | 输出流程文件的 JSON Schema |
| `python -m test_pioneer -e FILE` | 运行流程，并与旧版一样一律以 0 结束 |

`run` 可加上 `--tags`、`--skip_tags`、`--report_path`、`--report_formats`、`--artifacts_path`、`--keep_artifacts` 与 `--run_id`。所有选项见[命令行](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/command-line.rst)。

## 持续集成

### GitHub Actions

本项目提供的 Action 会安装 TestPioneer、验证流程、运行流程，并在作业页面显示摘要：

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

在其他 CI 系统中，请安装包、运行 `validate` 与 `run --report_formats json,html,junit`，并发布 `report/testpioneer-junit.xml`。机密的用法以及与之前运行的比较，见[持续集成](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/continuous-integration.rst)。

### 提交前与编辑器中的检查

供 [pre-commit](https://pre-commit.com) 使用的 hook 会检查流程：

```yaml
repos:
  - repo: https://github.com/Jeffrey-Automations/TestPioneer
    rev: main                                        # better: a tag or a commit
    hooks:
      - id: testpioneer-validate
        files: ^tests/.*\.yaml$                      # which files are workflows
```

流程的第一行若是下面这一行，具备 YAML language server 的编辑器就能补全键名与 Runner 名称。[PyBreeze](https://github.com/Jeffrey-Automations/PyBreeze) 是这个工具家族的可视化编辑器。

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

加上 `yaml_type="String"` 后，两者都能直接接受 YAML 文本，而不是路径。详见 [Python API](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst)。

## Runner

| Runner | Extra | 项目 | 用途 |
|--------|-------|------|------|
| `api-runner` | `api` | [APITestka](https://github.com/Jeffrey-Automations/APITestka) | 向 REST API 发出请求并检查响应 |
| `web-runner` | `web` | [WebRunner](https://github.com/Jeffrey-Automations/WebRunner) | 浏览器中的网页 |
| `load-runner` | `load` | [LoadDensity](https://github.com/Jeffrey-Automations/LoadDensity) | 负载与压力测试 |
| `file-runner` | `file` | [FileAutomation](https://github.com/Jeffrey-Automations/FileAutomation) | 文件、压缩包与云存储 |
| `gui-runner` | `gui` | [AutoControlGUI](https://github.com/Jeffrey-Automations/AutoControlGUI) | 桌面程序；需要显示器 |

脚本可用的动作记载于各 Runner 自己的项目。包如何加入自己的 Runner，见 [Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst)。

## Docker

`Dockerfile_NonGUI` 用于 API、负载与网页测试；`Dockerfile_GUI` 再加上虚拟显示器、Chrome 与 GUI 自动化。两者都以没有 root 权限的用户运行。

```bash
docker build -f Dockerfile_NonGUI -t testpioneer-nongui .
docker run --rm -v "$(pwd):/work" -w /work testpioneer-nongui python3.11 -m test_pioneer run tests/test.yaml
```

## 文档

| 目的 | 阅读 |
|------|------|
| 开始使用 | [安装](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/installation.rst)、[快速开始](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/getting-started.rst) |
| 编写流程 | [流程文件](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/yaml-configuration.rst)、[步骤类型](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst)、[步骤设置](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-settings.rst)、[变量、机密与输出](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst)、[Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst) |
| 运行与检查 | [命令行](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/command-line.rst)、[验证](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/validation.rst)、[持续集成](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/continuous-integration.rst)、[Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst) |
| 了解结果 | [报告](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/reports.rst)、[运行与产物](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/artifacts.rst)、[疑难解答](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/troubleshooting.rst) |
| 查询资料 | [Python API](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst)、[升级](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/migration.rst)、[变更记录](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/changelog.rst) |

文档目前只有英文版。

## 开发

```bash
pip install -e ".[all]"
pip install pytest jsonschema
pytest
```

```text
test_pioneer/
├── cli.py              # 命令行
├── executor/           # 运行流程的步骤（execute_yaml）
├── runner/             # 各个 Runner，以及包如何加入 Runner
├── schema/             # 流程的键与 JSON Schema
├── validation/         # YAML 加载器与 lint 规则
├── variables/          # 表达式、env、输出与遮蔽的机密
├── artifacts/          # 运行 ID、收集的文件与保留规则
├── report/             # 读取 Runner 的报告、写出合并报告、比较运行
├── process/            # open_program 启动的程序
└── project/            # 起始项目
schema/                 # 发布的 JSON Schema
action.yml              # GitHub Action
docs/                   # 文档（Sphinx）
test/                   # 测试
```

各部分如何配合运作，见 [architecture.md](../architecture.md)。

## 安全性

漏洞请私下报告。政策、支持的版本与操作者注意事项见 [SECURITY.md](../SECURITY.md)。

## 许可证

[MIT](../LICENSE)
