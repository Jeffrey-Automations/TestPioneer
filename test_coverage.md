# 測試覆蓋度：TestPioneer

測量日期：2026-10-28。數字來自這台 Windows 機器上的一次實測，不是估計，也不是只數檔案。

| 項目 | 內容 |
|---|---|
| 直譯器 | 3.11.9 |
| 直譯器說明 | 專案 .venv |
| 工具 | coverage 7.15.0，`coverage run --branch` |
| 測量範圍 | `test_pioneer` |
| 測試路徑 | `test` |
| 命令 | `python -m coverage run --branch --source=test_pioneer -m pytest test` |
| 敘述覆蓋 | 96.4%（2166 / 2247） |
| 分支覆蓋 | 93.15%（544 / 584） |
| 測試結果 | 574 passed, 2 skipped, 1 warning in 26.78s |
| 耗時 | 31.3 秒 |

敘述覆蓋是執行到的敘述數除以全部敘述數。分支覆蓋是執行到的分支數除以全部分支數。兩者分開算，沒有把分支混進敘述百分比。

## 覆蓋較低的檔案

只列這次測量裡敘述覆蓋最低的檔案，最多 12 個。

| 檔案 | 敘述覆蓋 | 已覆蓋 / 敘述 |
|---|---:|---:|
| `test_pioneer/executor/test_recorder/video_recoder.py` | 5.56% | 1 / 18 |
| `test_pioneer/process/execute_process.py` | 83.72% | 36 / 43 |
| `test_pioneer/executor/run/utils.py` | 88.46% | 46 / 52 |
| `test_pioneer/executor/run/runner_process.py` | 92.13% | 82 / 89 |
| `test_pioneer/executor/run/process_manager.py` | 92.31% | 24 / 26 |
| `test_pioneer/project/create_template_structure.py` | 92.59% | 25 / 27 |
| `test_pioneer/artifacts/session.py` | 93.75% | 285 / 304 |
| `test_pioneer/artifacts/capture.py` | 94.05% | 79 / 84 |
| `test_pioneer/executor/pioneer_executor.py` | 94.9% | 93 / 98 |
| `test_pioneer/report/html_report.py` | 97.4% | 75 / 77 |
| `test_pioneer/validation/linter.py` | 97.89% | 186 / 190 |
| `test_pioneer/cli.py` | 98.26% | 113 / 115 |
