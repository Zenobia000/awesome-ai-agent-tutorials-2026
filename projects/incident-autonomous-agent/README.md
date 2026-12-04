# 晨光外送 · 值班助理

情境：虛構公司「晨光外送」14:00 起下單一直回 502。值班助理要查日誌、指標、訂單與 runbook，提出修復建議，再由人決定要不要重啟服務。

這個專案只示範一件事：**調查可以交給 agent，寫入只能走一條固定的路。**

```mermaid
flowchart LR
    I[1 調查<br/>唯讀收證據] --> P[2 計畫<br/>程式檢查] -->|提出重啟| A[3 審批<br/>interrupt 等人] -->|核准| E[4 執行<br/>唯一寫入] --> V[5 驗證<br/>重讀指標]
    P -->|健康／不在白名單／目標不符| X1((結束))
    A -->|拒絕| X2((結束，零寫入))
    E -->|服務已恢復| X3((取消))
    D{{誰寫診斷？<br/>demo：規則<br/>live：Deep Agents 經 MCP}} -.-> I
```

**所有重啟都作用在 SQLite 模擬服務上，不會呼叫 Docker、shell 或真實服務。**

## 為什麼要做這個

晨光外送是一家虛構的外送平台。某天下午兩點，午餐尖峰剛過，顧客下單開始一直失敗。
值班工程師被告警叫醒，得同時打開監控、翻系統紀錄、查訂單、找操作手冊，再自己拼出原因：
訂單資料庫連線池用光了，要不要重啟？重啟會不會動到付款？這些判斷全壓在一個人身上。

值班助理把分工切成兩半。**查證據交給系統**：監控、紀錄、訂單、手冊與服務關係一次收齊，
整理成一份看得懂的判斷。**動手一定等人**：重啟這種會影響線上的操作，只能走一條寫死的流程，
停下來等值班工程師核准，執行後再重新量測確認；付款、訂單核心服務一律交給人處理。

## 先跑起來

在倉庫根目錄執行，需要 Python 3.11+ 與 [uv](https://docs.astral.sh/uv/)：

```bash
uv sync --locked --group flagship --group dev
export PYTHONPATH="$PWD/projects/incident-autonomous-agent"
uv run --no-sync python -m oncall_agent serve
```

開啟 <http://127.0.0.1:8000>，按「開始調查」。頁面上方的五站流程會一站一站亮起，停在「審批」等你；填寫審批者後核准，就會看到執行與驗證的前後對照。改按「拒絕」，可以確認沒有任何寫入。預設不需要模型、Docker 或金鑰。

只想在終端機看一次完整流程：

```bash
uv run --no-sync python -m oncall_agent demo
```

Windows PowerShell 設定路徑：`$env:PYTHONPATH="$PWD/projects/incident-autonomous-agent"`。

## 照這個順序讀程式

```
incident-autonomous-agent/
├── oncall_agent/
│   ├── flow/                ← 1. 固定流程，一步一個檔
│   │   ├── graph.py         ←    先讀這個：5 個節點與每一關的出口
│   │   ├── state.py         ←    狀態（會進 checkpoint）與依賴（不會）
│   │   ├── investigate.py
│   │   ├── plan.py
│   │   ├── approve.py
│   │   ├── execute.py
│   │   └── verify.py
│   ├── diagnosers/          ← 2. 唯一可替換的部分：誰來寫診斷
│   │   ├── rules.py         ←    demo：幾行固定規則
│   │   ├── agent.py         ←    live：Deep Agents + skills + 子 agent
│   │   └── mcp_tools.py     ←    MCP 工具 → function calling 工具
│   ├── tools/               ← 3. 5 個唯讀工具的唯一定義
│   │   ├── __init__.py      ←    ReadTools：指標、日誌、訂單 SQL、手冊、依賴
│   │   ├── runbooks.py      ←    Dense + BM25 + RRF，Dense 失敗降級 BM25
│   │   └── topology.py      ←    networkx 依賴圖：沿依賴找根因候選
│   ├── world.py             ← 4. 模擬的線上世界；唯一的寫入 restart()
│   ├── schemas.py           ←    所有邊界的 Pydantic 形狀
│   ├── config.py            ←    從環境變數讀設定
│   ├── runtime.py           ←    組裝零件、管理 checkpoint
│   └── api.py               ←    HTTP + SSE
├── mcp_server.py            ← 把 tools/ 包成 stdio MCP server
├── skills/                  ← live 模式 agent 的 3 個 skills
├── data/                    ← runbooks 與服務依賴
├── web/index.html           ← 測試 UI
├── eval/                    ← 免模型回歸評估：6 個固定情境 + 4 筆檢索
└── tests/
```

## 每一關擋住什麼

| 關卡 | 擋住的事 | 程式 |
|---|---|---|
| 工具全部唯讀 | agent 被 prompt injection 也拿不到寫入工具 | `tools/`、`mcp_server.py` |
| 計畫由程式檢查 | 模型建議重啟別的服務（`blocked`）；不在白名單的服務（`manual_review`）；服務已健康（`resolved`） | `flow/plan.py` |
| `interrupt()` 審批 | 沒有人點頭就不會往下走；`approved` 必須是真正的布林值 | `flow/approve.py` |
| 審批綁定 `action_id` | 拿錯事件的核准、重複核准都會被拒絕（HTTP 409） | `runtime.py` |
| 冪等收據 | checkpoint 恢復時 execute 重跑，也不會重啟第二次 | `world.py` |
| 執行前再確認 | 舊的核准不會去重啟已經恢復的服務 | `world.py` |
| 驗證三條件 | `healthy`、`p95_ms < 1000`、`error_rate < 0.05` 全成立才算修好；讀不到指標算失敗 | `flow/verify.py` |
| `recursion_limit` | 每次 graph 呼叫都明確設定，擋住死循環 | `runtime.py`、`diagnosers/agent.py` |

## 兩種模式：只差「誰寫診斷」

| | `demo`（預設） | `live` |
|---|---|---|
| 診斷者 | `RuleDiagnoser`：不健康且在白名單就建議重啟 | `AgentDiagnoser`：本機 LLM 透過 Deep Agents 調查 |
| 工具 | 流程直接呼叫 `ReadTools` | 同一組工具，經 MCP server 提供給 agent |
| 證據 | 讀流程收好的 5 種證據 | **拿不到**流程的證據，只拿到問題，要自己經 MCP 查 |
| Dense 向量 | 離線 LSA（只是免下載的教學替身） | Ollama `bge-m3` |
| 計畫 → 審批 → 執行 → 驗證 | 同一張圖 | 同一張圖，模型無法繞過 |

live 模式中兩種協定各管一件事：**MCP** 決定工具從哪來（agent 連上 `mcp_server.py`，用 `list_tools` 拿到工具與 schema）；**function calling** 決定模型這一步要呼叫哪個工具。`diagnosers/mcp_tools.py` 是兩者之間的橋。

流程仍然會先收一份固定證據，用在畫面顯示和驗證時的「修復前」數字，但這份證據不給 agent：證據都已經給好的話，模型會直接下結論，一個工具都不叫，學生就看不到 agent 調查。agent 實際呼叫了哪些 MCP 工具，會記在 timeline 的 `tool_calls`，測試 UI 的紀錄欄也會列出來。代價是要多來回幾次模型，live 模式一次調查大約 30 秒。

## Live：接上真的模型

模型端點跟課程其他地方用同一條規則（`course_utils.primary_endpoint()`）：根目錄 `.env` 填了 `CLOUD_API_KEY` 就走雲端 API，沒填就走本機 Ollama。

- **沒有 GPU：用 API。** 在 `.env` 填 `CLOUD_API_KEY`，例如 OpenAI 用 `CLOUD_BASE_URL=https://api.openai.com/v1`、`CLOUD_MODEL=gpt-4.1-mini`。
- **本機：用 Ollama。** `ollama pull qwen2.5:3b` 與 `ollama pull bge-m3`，不填 `CLOUD_API_KEY`。

再設定 `ONCALL_MODE=live`，執行同一個 `serve` 指令。`ONCALL_MODEL` 可以覆寫模型名稱；模型必須支援工具呼叫。embedding 依課程慣例只走本機，只用 API 時 runbook 檢索會降級成 BM25（結果會標示 `bm25-fallback`）。不管模型說什麼，寫入都要經過審批。

## PostgreSQL：關掉程式後繼續審批

`InMemorySaver` 在程序結束後就清空。要示範「停在審批 → 關掉程式 → 重開後接著核准」，改用 PostgreSQL：

```bash
docker compose --env-file .env -f projects/incident-autonomous-agent/docker-compose.yml up -d --wait postgres
```

`.env` 設定 `ONCALL_CHECKPOINT=postgres` 與 `ONCALL_DATABASE_URL=postgresql://agent:<URL-encoded-password>@127.0.0.1:55432/agent`。重啟服務後，在頁面的「恢復待審事件」貼上事件 ID，就能讀回 checkpoint 繼續審批。模擬服務的狀態存在 `ONCALL_DATA_DIR`（預設 `.oncall-data/`），兩次啟動要用同一個目錄。

## API

| 方法與路徑 | 用途 |
|---|---|
| `POST /api/incidents/stream` | `{"service": "order-db-proxy", "question": "下單 502"}`，SSE 依序送出 `incident`、每個節點完成的 `step`、最後的 `state`；失敗送 `failure` |
| `POST /api/incidents` | 同上，不串流，直接回傳最後狀態 |
| `GET /api/incidents/{id}` | 讀取 checkpoint：證據、診斷、待審操作 |
| `POST /api/incidents/{id}/decision` | `{"action_id": "事件 ID", "approved": true, "reviewer": "姓名"}` |
| `GET /health` | 模式與 checkpoint 類型 |

伺服器只綁 `127.0.0.1`，沒有登入機制；`reviewer` 只是示範用的標籤，不是身分驗證。

## 測試與評估

```bash
uv run --no-sync pytest -q projects/incident-autonomous-agent/tests
uv run --no-sync python projects/incident-autonomous-agent/eval/evaluate_incident_agent.py
```

一般測試涵蓋每一道關卡、真正的 stdio MCP 往返、HTTP/SSE 與 checkpoint 恢復。設定 `ONCALL_TEST_POSTGRES`（指向**隔離的測試資料庫**）會加跑 PostgreSQL 恢復測試；設定 `ONCALL_TEST_LIVE=1` 會用真正的 Ollama 模型跑一次。評估報告記錄 6 個固定情境與 4 筆檢索，是教學回歸資料，不代表線上事故的成功率。

## 刻意不做的事

單一程序、單一 worker，事件用程序內的鎖依序處理；沒有 SSO、RBAC、真實監控或變更系統。接上真實寫入前，執行端必須有授權檢查與冪等機制。所有故障資料與訂單都是合成的。
