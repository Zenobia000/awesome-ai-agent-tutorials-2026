# 事故主控台改版 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `static/index.html` 改成 incident.io 風格的事故主控台，用值班工程師的語言呈現，並在 README 補情境說明。

**Architecture:** 單一 HTML 檔（內嵌 CSS/JS，無外部資源），只呼叫既有 API：`GET /health`、`POST /api/incidents/stream`、`GET /api/incidents/{id}`、`POST /api/incidents/{id}/decision`。事故清單存在頁面記憶體。

**Tech Stack:** HTML/CSS/vanilla JS、FastAPI TestClient（pytest）、Playwright（瀏覽器實跑）。

**Spec:** `projects/incident-autonomous-agent/docs/specs/2026-12-03-console-ui-design.md`

## Global Constraints

- 不改 `oncall_agent/` 任何檔案與 API 契約。
- 單一 HTML、無外部 CDN、無建置流程。
- 主要畫面不得出現：status 代碼、`p95`、`error_rate`、`Token`、`JSON`（只允許在「技術細節」「設定」摺疊區內）。
- 用語依 spec 用語表逐字使用。
- 存取碼只存在記憶體；情境卡關閉狀態存 `localStorage` 鍵 `oncall.introDismissed`。

## Review Focus

- 串流中途失敗（SSE `failure`）：畫面顯示「調查沒有完成，系統沒有做任何修改」，按鈕恢復可用。
- 存取碼錯誤（401）：顯示「存取碼不正確」，並打開設定抽屜。
- 審批時沒填決定者：不送出，焦點回到姓名欄。
- 找回不存在的事故編號（404）：顯示「找不到這個事故編號」。
- 重複按核准（409）：顯示後端訊息，不讓畫面卡住。

以上由 Task 2 的瀏覽器腳本逐一觸發（401、404 可用 TestClient 確認後端回應碼，畫面文字用 Playwright 檢查）。

---

### Task 1: 首頁契約測試

**Files:**
- Modify: `projects/incident-autonomous-agent/tests/test_api.py`

- [ ] **Step 1: 新增測試 `test_console_page_speaks_user_language`**

```python
def test_console_page_speaks_user_language(client):
    html = client.get("/").text
    assert "事故中心" in html
    for status in ["awaiting_approval", "verified", "denied", "resolved",
                   "manual_review", "blocked", "execution_failed",
                   "verification_failed"]:
        assert status in html          # every backend status has a label
    for phrase in ["等你決定", "已恢復正常", "請找負責人"]:
        assert phrase in html
    assert "cdn." not in html and "https://" not in html  # offline
```

（沿用檔案內既有的 client fixture／建立方式。）

- [ ] **Step 2: 執行確認失敗**：`uv run --no-sync pytest -q projects/incident-autonomous-agent/tests/test_api.py` → 新測試 FAIL（找不到「事故中心」）。

### Task 2: 重寫主控台

**Files:**
- Modify: `projects/incident-autonomous-agent/static/index.html`（整檔重寫）

**Interfaces（JS 內部）：**
- `SERVICES: Record<service, {name, note}>` 白話服務名
- `STATUS: Record<status, {text, tone}>` 用語表
- `STEPS = ['report','investigate','plan','approve','execute','verify']` 對應進度條「回報、調查、判斷、等你決定、修復、確認」
- `render(state)`、`renderTimeline(state)`、`api(path, options)`（統一處理 401/404/409/其他）

- [ ] **Step 1:** 依 spec 版面實作：頂欄（模式標示來自 `/health`、設定抽屜）、左欄（事故清單、回報新事故對話框、找回事故）、詳情（標題＋嚴重度、進度條、助理的判斷、審批卡、影響範圍、相關服務、時間軸、參考手冊、系統紀錄原文、技術細節）、首訪情境卡、720px 以下單欄。
- [ ] **Step 2:** `uv run --no-sync pytest -q projects/incident-autonomous-agent/tests` → 全部 PASS。
- [ ] **Step 3:** 啟動 `python -m oncall_agent serve`（demo＋memory），Playwright 跑：核准→「已恢復正常」；新事故拒絕→「沒有重啟」；付款服務→「請找負責人」；用編號找回；Review Focus 五項；桌機 1440 與手機 390 截圖。

### Task 3: README 情境說明

**Files:**
- Modify: `projects/incident-autonomous-agent/README.md`（標題下方插入「為什麼要做這個」段落，嵌入 `docs/diagrams/architecture.svg`、`docs/diagrams/incident-flow.svg`）

- [ ] **Step 1:** 撰寫三段：情境（晨光外送 14:00 下單失敗）、值班工程師的痛點、本系統的分工（查證據交給助理，動手前一定等人）。台灣慣用語。
- [ ] **Step 2:** 確認連結路徑存在：`ls projects/incident-autonomous-agent/docs/diagrams/*.svg`。
