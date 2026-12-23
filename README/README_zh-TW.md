# TestPioneer

[![CI](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml/badge.svg)](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![Python](https://img.shields.io/pypi/pyversions/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](../LICENSE)

**語言：[English](../README.md) | 繁體中文 | [简体中文](README_zh-CN.md)**

以 YAML 驅動的自動化測試框架，專為 CI/CD 流程設計，支援 GUI、Web、API 與負載測試，透過可插拔的 Runner 架構運作。

## 功能特色

- **多類型測試** - 透過可插拔 Runner 支援 GUI、Web、API 及負載/壓力測試
- **YAML 設定** - 人類可讀的測試流程，易於維護與版本控制
- **流程驗證** - 執行前先以具版本的 JSON Schema 與 lint 規則檢查流程
- **平行執行** - 使用不同 Runner 同時執行多個測試腳本
- **執行產物** - 每次執行都有一個 ID；失敗的 Runner 其輸出、結束代碼與檔案都會保留
- **單一報告** - 所有 Runner 的結果合併成一份 JSON 與 HTML 報告，並可選擇輸出 JUnit XML 與供 CI 工作頁面顯示的 Markdown 摘要
- **影片錄製** - 內建測試過程錄影功能，方便除錯
- **流程控制** - 可為單一步驟或整個流程設定時限、等待服務就緒，並讓指定步驟在失敗後仍會執行
- **變數與機密** - 由環境變數取值，機密值在日誌、報告與產物中都會被遮蔽
- **重用與挑選** - 引入其他檔案的步驟，並可只執行帶有指定標籤的步驟
- **程序管理** - 啟動/終止外部程式，支援 stdout/stderr 重新導向
- **跨平台** - 支援 Windows、macOS 及 Linux（Python 3.11+）

## 系統需求

- Python 3.11 以上（CI 測試 3.11 到 3.14）
- 安裝 TestPioneer 時會一併安裝各 Runner 套件：`je_web_runner`、`je_api_testka`、`je_load_density` 與 `automation-file`，以及 `psutil` 與 `pyyaml`。從 1.0 版起，單純安裝不再附帶這些套件：請用 extra 指定要用的 Runner，現在就可以這樣寫
- `gui-runner` 與螢幕錄影需要 `gui` extra，會加裝 `je_auto_control`

## 安裝

```bash
pip install test_pioneer
```

在 1.0 版之前，這會附帶上述四個 Runner 套件。先指定要用的 Runner，屆時就不受影響：

```bash
pip install "test_pioneer[all]"        # web、api、load 與 file
pip install "test_pioneer[web,api]"    # 只裝會用到的
pip install "test_pioneer[all,gui]"    # 再加上 GUI 自動化與螢幕錄影
```

## 快速開始

一個完整的範例：流程會啟動一個小網站，用 API Runner 測試它，接著平行執行一支 API 腳本與一個負載測試。只需要 `pip install test_pioneer`，不需要瀏覽器，也不需要任何外部服務。

### 1. 專案結構

```text
my_project/
├── tests/
│   ├── test.yaml          # 流程
│   ├── api_smoke.json     # API Runner 腳本
│   ├── api_pages.json     # API Runner 腳本
│   └── load_home.json     # 負載 Runner 腳本
└── site/
    └── index.html         # 範例所提供並測試的頁面
```

建立這些資料夾與頁面。

```bash
mkdir tests
mkdir site
echo "<html><body>hello</body></html>" > site/index.html
```

### 2. Runner 腳本

Runner 腳本是一份 JSON 動作清單。每一支腳本的最後一個動作都是寫出該 Runner 的報告。

`tests/api_smoke.json`

```json
[
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
]
```

`tests/api_pages.json` 刻意請求一個不存在的頁面，用來示範失敗時的樣子。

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

步驟依序執行。`run` 以一個 Runner 執行一支腳本；`wait_for` 等到網站有回應為止；`parallel_run` 為每支腳本各啟動一個程序，並等待全部結束。步驟失敗會停止執行，但設了 `always_run` 的步驟仍會執行，所以網站一定會被關閉。以相對名稱寫出的報告會放進該次執行的產物目錄，TestPioneer 由此讀取；若 Runner 把檔案寫在別處，請在步驟加上 `artifacts: ["path/to/file"]`。所有路徑都相對於你啟動 TestPioneer 的目錄。

### 4. 驗證

```bash
python -m test_pioneer validate tests/test.yaml
```

```text
Checked 1 file(s): 0 error(s), 0 warning(s)
```

不會執行任何步驟。指令會檢查 YAML 語法、流程 JSON Schema 與 lint 規則，並為每個問題標出行號與欄號，例如：

```text
tests/test.yaml:16:13: error: jobs.steps[2].with: 'api-runer' is not one of: gui-runner, web-runner, api-runner, load-runner, file-runner. Did you mean 'api-runner'? [schema-enum]
```

只要有錯誤，指令就以狀態碼 1 結束。`--strict` 會讓警告也視為失敗，`--format json` 則輸出給工具使用的結構化診斷。`python -m test_pioneer schema` 會印出 JSON Schema，同一份內容也發佈於 [`schema/testpioneer.schema.json`](../schema/testpioneer.schema.json)。

### 5. 在本機執行

```bash
python -m test_pioneer run tests/test.yaml
```

```text
Run 20261008T041404Z-1c9e7a52 failed: 3 runner execution(s) (2 passed, 1 failed); artifacts: artifacts/20261008T041404Z-1c9e7a52; 99 recorded test(s), 1 not passed
Report: report/testpioneer-report.json
Report: report/testpioneer-report.html
```

這次執行失敗，指令以狀態碼 1 結束，因為 `api_pages.json` 記錄了一筆失敗的請求。（記錄的測試數量每次執行都不同：它包含負載測試的每一個請求。）打開 `report/testpioneer-report.html` 就能看到是哪一筆。接著建立那個頁面，再執行一次：

```bash
echo "<html><body>found</body></html>" > site/missing.html
python -m test_pioneer run tests/test.yaml
```

```text
Run 20261008T041429Z-427f5a29 passed: 3 runner execution(s) (3 passed); 99 recorded test(s), 0 not passed
Report: report/testpioneer-report.json
Report: report/testpioneer-report.html
```

`python -m test_pioneer -e tests/test.yaml` 會執行同一個流程並寫出相同的檔案，但一律以狀態碼 0 結束，與先前的版本相同。在 Python 中：

```python
from test_pioneer import execute_yaml

result = execute_yaml("tests/test.yaml")
print(result.status.value, result.summary())
```

### 6. 輸出放在哪裡

| 路徑 | 何時寫出 | 內容 |
|------|----------|------|
| `report/testpioneer-report.html` | 每次執行 | 整次執行的單一頁面：步驟、每次 Runner 執行、它記錄的測試，以及連到其產物的連結 |
| `report/testpioneer-report.json` | 每次執行 | 給程式讀取的同一份結果。`--report_formats json,html,junit` 會另外寫出 `report/testpioneer-junit.xml` |
| `artifacts/<run-id>/runners/<runner>/<nn>-<step>/` | Runner 未通過時 | `stdout.log`、`stderr.log`、Runner 自己的報告，以及放有 `artifacts:` 所列檔案的 `collected/` |
| `artifacts/<run-id>/testpioneer/` | 執行未通過時 | `execution.log`（TestPioneer 做了什麼）與 `manifest.json`（結果） |
| `test_pioneer.log` | 設定了 `pioneer_log` 時 | 步驟日誌 |
| `site_out.log`、`site_err.log` | 設定了 `redirect_stdout` / `redirect_stderr` 時 | `open_program` 所啟動程式的輸出 |

通過的執行不會在 `artifacts/` 下留下任何東西。`--keep_artifacts always`，或在流程中寫 `keep_artifacts: always`，會全部保留；`artifacts_path` 與 `report_path` 可改變這兩個資料夾的位置。

若 `<artifacts_path>/<run-id>/` 已存在，會在錄製或執行步驟前拒絕此次執行。保留先前證據時請使用新的 `--run_id`；兩次同時執行不能取得同一目錄。清理只會移除此執行擁有的目錄。

### 7. 在 CI 中執行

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

流程有誤時，`validate` 在幾秒內就讓工作失敗；測試失敗時，`run` 讓工作失敗；不論結果如何，上傳步驟都會保留報告。

### 8. 在編輯器中開啟流程

[PyBreeze](https://github.com/Jeffrey-Automations/PyBreeze) 是這個工具家族的視覺化編輯器。任何具備 YAML language server 的編輯器，只要流程的第一行是下面這一行，就能依 Schema 補全鍵名與 Runner 名稱：

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/schema/testpioneer.schema.json
```

編輯器也能檢查尚未存檔的內容：`python -m test_pioneer validate --format json -` 會從標準輸入讀取流程，並輸出附有行號與欄號的問題。

建立起始專案：

```bash
python -m test_pioneer init
```

`python -m test_pioneer run tests/*.yaml` 會依序執行多個流程。每個流程有自己的報告資料夾，例如 `report/test/`；其中一個失敗不影響其他流程執行。加上 `--dry_run` 則只列出步驟。

### 9. 疑難排解

| 現象 | 原因與解法 |
|------|------------|
| `validate` 回報 `missing-file` | 腳本路徑相對於你執行指令的目錄。請從專案根目錄執行，或加上 `--base_dir`。 |
| 每個 Runner 都正常結束，執行卻是 `failed` | 有 Runner 在自己的報告中記錄了失敗的測試。HTML 報告會列出它；原始檔在 `artifacts/<run-id>/runners/` 下。 |
| 警告 `artifact pattern ... matched no file written by this runner` | 腳本沒有寫出步驟在 `artifacts:` 所列的檔案：最後一個動作不是 `*_generate_json_report`、路徑不同，或（Web 與 GUI Runner）沒有用 `WR_set_record_enable` / `AC_set_record_enable` 開啟記錄。 |
| 測試失敗了，CI 工作卻沒有失敗 | 工作使用的是 `-e`，它一律以狀態碼 0 結束。請改用 `run`。 |
| 回報某個 Runner 未安裝 | 安裝訊息中指出的 extra，例如 `pip install test_pioneer[gui]`。 |
| `start_site` 失敗，或 API 測試連不上 | `python` 不在 `PATH` 中（在 `open_program` 改用 `python3` 或完整路徑），或 8765 埠已被占用。 |

## 流程參考

### 頂層鍵

| 鍵 | 意義 |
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

### 步驟類型

每個步驟都有 `name` 與一個動作鍵。每個步驟也都能設定 `continue_on_error: true`（失敗時繼續往下執行）與 `always_run: true`（先前的步驟失敗或流程逾時後仍會執行）。`retry: 2` 會重試失敗的步驟，最多兩次；重試後才通過的步驟會標為不穩定（flaky）。執行、下載或等待類的步驟還能用 `matrix: {BROWSER: [chrome, firefox]}` 讓每個值各跑一次，並用 `outputs` 把值交給後面的步驟，寫成 `${{ steps.NAME.OUTPUT }}`。`tags: [smoke]` 為步驟加上標籤，供 `run --tags` 與 `run --skip_tags` 挑選；沒有標籤的步驟一律執行。

| 動作鍵 | 其他鍵 | 作用 |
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

`with` 與 `runners` 填入 [可用 Runner](#可用-runner) 列出的 Runner 名稱。完整規則見 JSON Schema（`python -m test_pioneer schema`）與[步驟類型](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst)文件。

### 變數與機密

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

`${{ env.NAME }}` 會換成環境變數的值；未設定時則用 `||` 後面的文字。`${{ secrets.NAME }}` 的作用相同，並會在日誌、報告與產物中遮蔽該值。變數未設定又沒有預設文字時，流程在第一個步驟之前就會停止。`env` 也會為流程所啟動的 Runner 與程式設定這些變數。詳見[變數與機密](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst)。

## 命令列

| 命令 | 結束代碼 |
|---------|-------------|
| `python -m test_pioneer run FILE... [--dry_run] [--run_id ID] [--artifacts_path DIR] [--keep_artifacts on_failure\|always\|never] [--report_path DIR] [--report_formats json,html,junit,markdown\|none] [--tags TAGS] [--skip_tags TAGS]` | 每次執行都通過為 0，有任何一次未通過為 1。`--dry_run` 只列出步驟 |
| `python -m test_pioneer validate FILE... [--format text\|json] [--strict] [--base_dir DIR] [--no_file_check]` | 1 on an error (or a warning with `--strict`); `-` reads one workflow from standard input |
| `python -m test_pioneer compare REPORT... [--format text\|json\|markdown] [--fail_on_new]` | 比較每個流程最新一次執行與先前的執行：新增的失敗、不穩定的測試、變慢的步驟。加上 `--fail_on_new` 且有新增的失敗時為 1 |
| `python -m test_pioneer schema` | Prints the workflow JSON Schema |
| `python -m test_pioneer init` | 在 `.TestPioneer` 建立範本專案；已存在時為 1 |
| `python -m test_pioneer -e FILE` | Executes the workflow and always exits 0 (the earlier behaviour) |

## Python API

```python
from test_pioneer import RunOptions, execute_yaml, lint_yaml, validate_yaml, get_yaml_schema

problems = lint_yaml("tests/test.yaml")          # schema and lint rules, nothing is executed
if problems.ok:
    result = execute_yaml("tests/test.yaml", options=RunOptions(keep_artifacts="always"))
    print(result.status.value, result.summary())
```

`execute_yaml` 與驗證函式也能以 `yaml_type="String"` 接受 YAML 文字。`create_template_dir()` 會在目前目錄的 `.TestPioneer/` 下建立範例專案。

## Docker

`Dockerfile_NonGUI`（API、負載與網頁測試）與 `Dockerfile_GUI`（加上 Xvfb、Chrome 與 `je_auto_control`）會建置以 Python 3.11 為基礎的 Ubuntu 24.04 映像，並以非 root 使用者 `pioneer` 執行。兩者都有 `selftest` 階段，會執行 `docker_non_gui_test/` 或 `docker_gui_test/` 內附的範例：

```bash
docker build -f Dockerfile_NonGUI -t testpioneer-nongui .
docker build -f Dockerfile_NonGUI --target selftest -t testpioneer-nongui-selftest .
docker run --rm testpioneer-nongui-selftest
```

在映像中執行自己的流程，請見 [Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst)。

## 專案結構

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

## 文件

完整文件在 [`docs/`](https://github.com/Jeffrey-Automations/TestPioneer/tree/main/docs)。

- [快速開始](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/getting-started.rst)
- [YAML 設定](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/yaml-configuration.rst)
- [驗證](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/validation.rst)
- [執行 ID 與產物](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/artifacts.rst)
- [合併報告](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/reports.rst)
- [Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst)
- [步驟類型](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst)
- [變數與機密](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst)
- [Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst)
- [API 參考](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst)

## 可用 Runner

| Runner | 套件 | 說明 |
|--------|------|------|
| `gui-runner` | [AutoControlGUI](https://github.com/Jeffrey-Automations/AutoControlGUI) | 桌面 GUI 自動化 |
| `web-runner` | [WebRunner](https://github.com/Jeffrey-Automations/WebRunner) | 網頁瀏覽器自動化 |
| `api-runner` | [APITestka](https://github.com/Jeffrey-Automations/APITestka) | REST API 測試 |
| `load-runner` | [LoadDensity](https://github.com/Jeffrey-Automations/LoadDensity) | 負載與壓力測試 |
| `file-runner` | [FileAutomation](https://github.com/Jeffrey-Automations/FileAutomation) | 檔案、壓縮檔與雲端儲存操作（`FA_*`） |

已安裝的套件也能加入自己的 Runner，請見 [Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst)。

## 安全性

漏洞請私下回報。政策、支援版本與操作者注意事項見 [SECURITY.md](../SECURITY.md)。

## 授權條款

[MIT](../LICENSE)
