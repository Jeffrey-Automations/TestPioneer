# TestPioneer

[![CI](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml/badge.svg)](https://github.com/Jeffrey-Automations/TestPioneer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![Python](https://img.shields.io/pypi/pyversions/test_pioneer)](https://pypi.org/project/test_pioneer/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](../LICENSE)

**語言：[English](../README.md) | 繁體中文 | [简体中文](README_zh-CN.md)**

TestPioneer 用一個 YAML 檔執行自動化測試：API、網頁、負載、GUI 與檔案腳本可以依序執行，也可以同時執行，連同它們需要的伺服器與檔案一起處理。每次執行都會產生一份報告，並以 CI 能判斷的狀態碼結束。

![一次失敗執行的報告：一句話說明結果、依時間排列的步驟，以及失敗的請求與訊息](https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/docs/images/report.png)

## 功能

- **一個檔案涵蓋所有測試。** 五種 Runner 分別處理 API、網頁、負載、檔案與桌面程式，使用同一組簡單的鍵。已安裝的套件還能加入更多 Runner。
- **負責準備與清理。** 啟動受測伺服器、等到它有回應、下載並解壓縮資料；就算測試失敗，也會關閉伺服器。
- **說明哪裡失敗、為什麼失敗。** 所有 Runner 的報告合併成一份 HTML 與 JSON 報告，另有供 CI 使用的 JUnit XML 與 Markdown。每個失敗的 Runner 都會留下輸出與檔案。
- **執行前先找出錯誤。** `validate` 依 JSON Schema 與 lint 規則檢查流程，並指出是哪一行。
- **應付真實的測試專案。** 時間限制、會標記不穩定測試的重試、同一步驟的多種變化、標籤、共用步驟，以及與先前執行的比較。
- **機密不寫進檔案。** 值取自環境變數；機密在日誌、報告與產物中都會遮蔽。

## 安裝

需要 Python 3.11 以上，支援 Windows、macOS 與 Linux。

```bash
pip install "test_pioneer[all]"        # API、網頁、負載與檔案 Runner
pip install "test_pioneer[web,api]"    # 只安裝用得到的
pip install "test_pioneer[all,gui]"    # 再加上 GUI 自動化與螢幕錄影
```

不加 extra 的 `pip install test_pioneer` 只安裝引擎，不含任何 Runner，足以驗證流程與比較執行結果。1.0 之前的版本會一併安裝 `all` 所含的 Runner，請參閱[升級說明](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/migration.rst)。

## 快速開始

這是一個完整的範例：流程會啟動一個小網站、用 API Runner 測試它，再同時執行一個 API 腳本與一個負載測試。不需要瀏覽器，也不需要外部服務。

### 1. 建立檔案

```text
my_project/
├── tests/
│   ├── test.yaml          # 流程
│   ├── api_smoke.json     # API Runner 腳本
│   ├── api_pages.json     # API Runner 腳本
│   └── load_home.json     # 負載 Runner 腳本
└── site/
    └── index.html         # 範例所提供並測試的網頁
```

```bash
mkdir tests
mkdir site
echo "<html><body>hello</body></html>" > site/index.html
```

Runner 腳本是一個由動作組成的 JSON 清單。這裡的每個腳本最後都會寫出該 Runner 的報告，這樣每一項測試才會出現在整次執行的報告中。

`tests/api_smoke.json`

```json
[
  ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                          "result_check_dict": {"status_code": 200}}],
  ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
]
```

`tests/api_pages.json` 刻意請求一個不存在的網頁，用來示範失敗的樣子。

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

步驟依序執行。步驟失敗時流程就會停止，只有設了 `always_run` 的步驟仍會執行，因此網站一定會被關閉。所有路徑都相對於你啟動 TestPioneer 的目錄。

### 2. 檢查並執行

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

`validate` 不會執行任何東西。`run` 在執行未通過時以狀態碼 1 結束。這一次是刻意失敗的；記錄的測試數量每次都不同，因為負載測試的每個請求都算一項。

### 3. 閱讀報告並修正

`report/testpioneer-report.html` 就是上方圖片中的頁面。它指出找不到 `missing.html`，所以建立這個檔案，再執行一次：

```bash
echo "<html><body>found</body></html>" > site/missing.html
python -m test_pioneer run tests/test.yaml
```

| 路徑 | 何時寫出 | 內容 |
|------|----------|------|
| `report/` | 每次執行，並取代前一次的報告 | 給人看的報告（HTML）與給程式讀取的報告（JSON） |
| `artifacts/<run-id>/runners/` | Runner 未通過時 | 它的輸出、它自己的報告，以及步驟在 `artifacts` 列出的檔案 |
| `artifacts/<run-id>/testpioneer/` | 執行未通過時 | `execution.log`（TestPioneer 做了什麼）與 `manifest.json`（結果） |

遇到問題請見[疑難排解](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/troubleshooting.rst)。`python -m test_pioneer init` 會建立一個更小的專案，供你從那裡開始。

## 撰寫流程

### 頂層鍵

| 鍵 | 意義 |
|----|------|
| `jobs.steps` | 步驟清單，依序執行。唯一必填的鍵 |
| `env` | 流程所啟動的每個 Runner 與程式的環境變數 |
| `timeout` | 整個流程最多可用的秒數（預設不限制） |
| `pioneer_log` | 步驟日誌的檔案 |
| `recording_path` | 整次執行的螢幕錄影，路徑不含副檔名（需要 `gui` extra） |
| `report_path`、`report_formats` | 報告的目錄（預設 `report`）與格式：`json`、`html`、`junit`、`markdown`（預設為前兩種）；空清單表示不寫報告 |
| `artifacts_path`、`keep_artifacts` | 產物的目錄（預設 `artifacts`）與保留方式：`on_failure`（預設，未通過才保留）、`always`（一律保留）或 `never`（不保留） |

### 步驟類型

每個步驟都有一個在流程中不重複的 `name`，以及一個動作：

| 動作 | 所屬的其他鍵 | 作用 |
|------|--------------|------|
| `run` | `with`（必填）、`artifacts` | 用一個 Runner 執行一個腳本 |
| `run_folder` | `with`（必填）、`artifacts` | 依檔名順序執行資料夾中的每個 `*.json` 腳本 |
| `parallel_run` | `runners` 與 `scripts`（必填）、`max_parallel`、`artifacts`、`executor_path` | 同時執行多個腳本，每個腳本有自己的 Runner |
| `open_program` | `redirect_stdout`、`redirect_stderr` | 啟動程式 |
| `close_program` | | 關閉指定步驟所啟動的程式 |
| `wait_for` | `url`（可加 `status`）、`port`（可加 `host`）或 `file` | 等到就緒為止；未設 `timeout` 時最多 60 秒 |
| `wait` | | 等待指定的秒數 |
| `download_file` | `file_path`（必填） | 下載檔案 |
| `unzip_zipfile` | `zip_file_path`（必填）、`extract_path`、`password` | 解壓縮 zip 檔 |
| `open_url` | `url_open_method` | 在預設瀏覽器開啟網址 |
| `include` | | 納入另一個流程檔的步驟 |

### 步驟設定

| 設定 | 效果 |
|------|------|
| `continue_on_error: true` | 這個步驟失敗時，後面的步驟仍會執行 |
| `always_run: true` | 先前的步驟失敗或流程逾時後，這個步驟仍會執行 |
| `retry: 2` | 失敗時重試，最多兩次。重試後才通過的步驟會標記為不穩定（flaky） |
| `tags: [smoke]` | 供 `run --tags` 與 `run --skip_tags` 挑選步驟。沒有標籤的步驟一律執行 |
| `timeout: 120` | 這個步驟最多可用的秒數；時間到了仍在執行的 Runner 會被停止 |
| `matrix: {BROWSER: [chrome, firefox]}` | 每一種值的組合各執行一次 |
| `isolated: true` | 讓 `run` 或 `run_folder` 步驟的 Runner 在獨立的行程中執行 |
| `env`、`outputs` | 給這個步驟所啟動程式的變數，以及交給後面步驟的值 |

前四項適用於所有步驟，其餘只適用於有意義的步驟，詳見[步驟設定](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-settings.rst)。

### 變數、機密與輸出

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

`${{ env.NAME }}` 是環境變數的值；`${{ secrets.NAME }}` 也是，但會在 TestPioneer 寫出的所有內容中遮蔽；`${{ steps.STEP.OUTPUT }}` 則取自先前步驟所寫檔案中的值。沒有值時會使用 `||` 後面的文字。變數沒有值又沒有預設文字時，流程在第一個步驟之前就會停止。

## 命令列

| 命令 | 作用 |
|------|------|
| `python -m test_pioneer run FILE...` | 執行流程；有任何一次未通過時狀態碼為 1 |
| `python -m test_pioneer run --dry_run FILE...` | 只列出會執行的步驟 |
| `python -m test_pioneer validate FILE...` | 檢查流程；有錯誤時狀態碼為 1，加上 `--strict` 則警告也算 |
| `python -m test_pioneer compare REPORT...` | 列出與先前執行相比新增的失敗、不穩定的測試與變慢的步驟 |
| `python -m test_pioneer init` | 在 `.TestPioneer` 建立起始專案 |
| `python -m test_pioneer schema` | 輸出流程檔的 JSON Schema |
| `python -m test_pioneer -e FILE` | 執行流程，並與舊版一樣一律以 0 結束 |

`run` 可加上 `--tags`、`--skip_tags`、`--report_path`、`--report_formats`、`--artifacts_path`、`--keep_artifacts` 與 `--run_id`。所有選項見[命令列](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/command-line.rst)。

## 持續整合

### GitHub Actions

本專案提供的 Action 會安裝 TestPioneer、驗證流程、執行流程，並在工作頁面顯示摘要：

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

在其他 CI 系統中，請安裝套件、執行 `validate` 與 `run --report_formats json,html,junit`，並發布 `report/testpioneer-junit.xml`。機密的用法以及與先前執行的比較，見[持續整合](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/continuous-integration.rst)。

### 提交前與編輯器中的檢查

供 [pre-commit](https://pre-commit.com) 使用的 hook 會檢查流程：

```yaml
repos:
  - repo: https://github.com/Jeffrey-Automations/TestPioneer
    rev: main                                        # better: a tag or a commit
    hooks:
      - id: testpioneer-validate
        files: ^tests/.*\.yaml$                      # which files are workflows
```

流程的第一行若是下面這一行，具備 YAML language server 的編輯器就能補全鍵名與 Runner 名稱。[PyBreeze](https://github.com/Jeffrey-Automations/PyBreeze) 是這個工具家族的視覺化編輯器。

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

加上 `yaml_type="String"` 後，兩者都能直接接受 YAML 文字，而不是路徑。詳見 [Python API](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst)。

## Runner

| Runner | Extra | 專案 | 用途 |
|--------|-------|------|------|
| `api-runner` | `api` | [APITestka](https://github.com/Jeffrey-Automations/APITestka) | 對 REST API 發出請求並檢查回應 |
| `web-runner` | `web` | [WebRunner](https://github.com/Jeffrey-Automations/WebRunner) | 瀏覽器中的網頁 |
| `load-runner` | `load` | [LoadDensity](https://github.com/Jeffrey-Automations/LoadDensity) | 負載與壓力測試 |
| `file-runner` | `file` | [FileAutomation](https://github.com/Jeffrey-Automations/FileAutomation) | 檔案、壓縮檔與雲端儲存 |
| `gui-runner` | `gui` | [AutoControlGUI](https://github.com/Jeffrey-Automations/AutoControlGUI) | 桌面程式；需要顯示器 |

腳本可用的動作記載於各 Runner 自己的專案。套件如何加入自己的 Runner，見 [Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst)。

## Docker

`Dockerfile_NonGUI` 用於 API、負載與網頁測試；`Dockerfile_GUI` 再加上虛擬顯示器、Chrome 與 GUI 自動化。兩者都以沒有 root 權限的使用者執行。

```bash
docker build -f Dockerfile_NonGUI -t testpioneer-nongui .
docker run --rm -v "$(pwd):/work" -w /work testpioneer-nongui python3.11 -m test_pioneer run tests/test.yaml
```

## 文件

| 目的 | 閱讀 |
|------|------|
| 開始使用 | [安裝](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/installation.rst)、[快速開始](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/getting-started.rst) |
| 撰寫流程 | [流程檔](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/yaml-configuration.rst)、[步驟類型](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-types.rst)、[步驟設定](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/step-settings.rst)、[變數、機密與輸出](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/variables.rst)、[Runner](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/runners.rst) |
| 執行與檢查 | [命令列](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/command-line.rst)、[驗證](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/validation.rst)、[持續整合](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/continuous-integration.rst)、[Docker](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/docker.rst) |
| 了解結果 | [報告](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/reports.rst)、[執行與產物](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/artifacts.rst)、[疑難排解](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/troubleshooting.rst) |
| 查詢資料 | [Python API](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/api-reference.rst)、[升級](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/migration.rst)、[變更紀錄](https://github.com/Jeffrey-Automations/TestPioneer/blob/main/docs/changelog.rst) |

文件目前只有英文版。

## 開發

```bash
pip install -e ".[all]"
pip install pytest jsonschema
pytest
```

```text
test_pioneer/
├── cli.py              # 命令列
├── executor/           # 執行流程的步驟（execute_yaml）
├── runner/             # 各個 Runner，以及套件如何加入 Runner
├── schema/             # 流程的鍵與 JSON Schema
├── validation/         # YAML 載入器與 lint 規則
├── variables/          # 運算式、env、輸出與遮蔽的機密
├── artifacts/          # 執行 ID、收集的檔案與保留規則
├── report/             # 讀取 Runner 的報告、寫出合併報告、比較執行
├── process/            # open_program 啟動的程式
└── project/            # 起始專案
schema/                 # 發布的 JSON Schema
action.yml              # GitHub Action
docs/                   # 文件（Sphinx）
test/                   # 測試
```

各部分如何配合運作，見 [architecture.md](../architecture.md)。

## 安全性

漏洞請私下回報。政策、支援的版本與操作者注意事項見 [SECURITY.md](../SECURITY.md)。

## 授權條款

[MIT](../LICENSE)
