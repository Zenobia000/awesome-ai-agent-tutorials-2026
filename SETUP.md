# 環境設定：從零到跑出第一個模型回覆

這份文件給第一次接觸 Python 專案的人。照順序做完，你會得到一個能跑整門課所有 notebook 的環境。
只想快速開始、已經熟 uv 的人，看 [README 的快速開始](README.md#快速開始) 就夠了。

## 先看懂全貌：環境由三層組成

跑一本 notebook 需要三樣東西，各管各的，壞了也各修各的：

```
┌──────────────────────────────────────────────────────────┐
│ 1. Python 套件      .venv/            ← uv 管理         │
│    notebook 要 import 的東西（openai、torch、langgraph…） │
├──────────────────────────────────────────────────────────┤
│ 2. 設定與金鑰       .env              ← 你自己填        │
│    要連哪個模型、API 金鑰                                 │
├──────────────────────────────────────────────────────────┤
│ 3. 外部服務         Ollama、Neo4j…    ← Docker 或原生安裝│
│    notebook 用 localhost:<埠號> 連過去                    │
└──────────────────────────────────────────────────────────┘
```

| 層 | 放在哪 | 誰來管 | 壞了怎麼辦 |
|---|---|---|---|
| Python 套件 | repo 根目錄的 `.venv/` | `uv`，依 `pyproject.toml` 和 `uv.lock` | 刪掉 `.venv/` 重跑 `uv sync` |
| 設定與金鑰 | repo 根目錄的 `.env` | 從 `.env.example` 複製後自己填 | 對照 `.env.example` 檢查 |
| 外部服務 | Docker 容器（`infra/compose.yml`）或本機程式 | `docker compose` | 看 [infra/README.md](infra/README.md) |

## 名詞先講清楚

- **虛擬環境（`.venv`）**：專案專屬的 Python 套件資料夾。裝在這裡的東西不會影響你電腦上其他專案，也不會被別的專案影響。**整門課只有一個 `.venv`**。
- **uv**：Python 的套件與環境管理工具。它會自己下載正確版本的 Python、建 `.venv`、裝套件。你不需要先裝 Python。
- **`pyproject.toml`**：列出專案需要哪些套件（「我要什麼」）。
- **`uv.lock`**：鎖定每個套件的確切版本（「實際裝哪一版」）。大家照同一份鎖檔安裝，所以每個人的環境都一模一樣。
- **依賴群組（group）**：`pyproject.toml` 裡的 `m1`～`m8`、`flagship`、`dev`。**group 不是環境，只是一份套件清單**，用來決定那唯一的 `.venv` 裡要裝哪些東西。

## 第 0 步：安裝工具（每台電腦一次）

| 工具 | 用途 | 安裝 | 確認 |
|---|---|---|---|
| uv | 管 Python 和套件 | [官方安裝說明](https://docs.astral.sh/uv/getting-started/installation/) | `uv --version` |
| Ollama | 在本機跑語言模型 | [原生安裝](https://ollama.com/download)，或用第 3 步的 Docker | `ollama --version` |
| Docker（選用） | 跑 Ollama、Neo4j、Postgres 等服務 | Windows／macOS 裝 Docker Desktop；Linux 裝 Docker Engine | `docker compose version` |

不需要另外裝 Python，uv 會處理。**不要用 `sudo pip` 或系統的 pip 裝這門課的套件**，所有套件都交給 uv。

以下指令都在 **repo 根目錄**執行。Windows 用 PowerShell 和 macOS／Linux／WSL 用 Bash 寫法不同的地方，兩種都會列出來。

## 第 1 步：建立環境並安裝套件

硬碟空間夠（約 6GB，主要是 torch），建議**一次全部裝好**，之後就不用再管：

```bash
uv sync --locked --all-groups
```

空間不夠的話，先只裝第一章：

```bash
uv sync --locked --group m1
```

這一步做了什麼：

1. 下載符合 `requires-python = ">=3.11"` 的 Python（如果電腦裡沒有）。
2. 在 repo 根目錄建立 `.venv/`。
3. 完全照 `uv.lock` 的版本安裝套件（`--locked` 保證不會偷偷改版本）。

第一次會花幾分鐘，之後就快了，因為 uv 有快取。

## 第 2 步：建立設定檔 `.env`

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

```bash
# macOS / Linux / WSL (-n: never overwrite an existing .env)
cp -n .env.example .env
```

**預設值什麼都不用改就能跑**：模型會連本機的 Ollama，不需要任何金鑰。

想改用雲端模型（比較快、比較聰明），只要填一個值：

```ini
CLOUD_API_KEY=你的金鑰        # 預設連 DeepSeek；換 OpenAI 要一併改 CLOUD_BASE_URL、CLOUD_MODEL
```

填了金鑰就會優先走雲端，雲端失敗時自動退回本機。其他欄位（`OPENAI_API_KEY`、`LANGFUSE_*`…）都是選填，沒填的 notebook 段落會自動跳過。

`.env` 已經寫在 `.gitignore` 裡，不會被 commit。**金鑰只放這裡，不要寫進 notebook 或程式碼。**

## 第 3 步：啟動 Ollama 並下載模型

下面兩種做法選一種就好。

**A. 原生安裝（最簡單；Mac 只有這樣才吃得到 Apple 晶片加速）**

打開 Ollama 程式，然後執行：

```bash
ollama pull qwen2.5:3b      # chat model, needed from M1
ollama pull bge-m3          # embedding model, needed from M3 (RAG)
```

**B. 用 Docker**

```powershell
cd infra
Copy-Item .env.example .env          # Bash: cp -n .env.example .env
docker compose --profile m1 up -d    # CPU only; with an NVIDIA GPU see "確認有沒有用到 GPU" below
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3
cd ..
```

確認 Ollama 有在跑：

```bash
curl http://localhost:11434/api/version
```

有回傳版本號就是活著。

### 確認有沒有用到 GPU（有獨立顯卡的人做）

沒有獨立顯卡可以跳過，Ollama 會自動用 CPU，`qwen2.5:3b` 在一般筆電上也跑得動，只是比較慢。

Ollama 預設會不會用 GPU，看你的跑法：

| 跑法 | 預設用 GPU 嗎 |
|---|---|
| A. 原生安裝 | **會**。自動偵測 NVIDIA（CUDA）、AMD（ROCm）、Apple 晶片（Metal），沒偵測到才用 CPU |
| B. Docker，只跑 `docker compose --profile m1 up -d` | **不會**。容器預設看不到顯卡 |
| B. Docker，多疊 `compose.gpu.yml` | **會**（NVIDIA 卡；macOS 的 Docker 拿不到 GPU） |

Docker 要用 NVIDIA 顯卡，在 `infra/` 改用這條啟動：

```bash
docker compose -f compose.yml -f compose.gpu.yml --profile m1 up -d
```

**檢查方法**：模型要先被叫過一次、載入記憶體，才看得到它跑在哪裡。

```bash
# 1. Load the model with one question
ollama run qwen2.5:3b "hi"                                   # A. native
docker compose exec ollama ollama run qwen2.5:3b "hi"        # B. Docker (inside infra/)

# 2. See where it runs
ollama ps                                                    # A. native
docker compose exec ollama ollama ps                         # B. Docker (inside infra/)
```

看 `PROCESSOR` 那一欄：

| 顯示 | 意思 | 怎麼辦 |
|---|---|---|
| `100% GPU` | 整個模型都在顯卡上 | 正確，不用做什麼 |
| `100% CPU` | 沒用到顯卡 | Docker 版：改用上面疊 `compose.gpu.yml` 的指令。原生版：更新顯卡驅動後重開 Ollama |
| `30%/70% CPU/GPU` 這類 | 顯存不夠，模型被拆到兩邊 | 換小一點的模型，或量化程度更高的版本 |

也可以在模型回答時另開一個視窗跑 `nvidia-smi`（NVIDIA 卡），看 GPU 使用率有沒有跳上去、清單裡有沒有 `ollama`。

模型大小和顯存怎麼估，見 [看懂模型與顯卡](docs/model-basics/README.md)。

## 第 4 步：驗證，然後開 JupyterLab

先用一行指令確認三層都通了：

```bash
uv run --no-sync python -c "from course_utils.llm import chat; print(chat([{'role': 'user', 'content': '用一句話自我介紹'}]))"
```

印出模型的回覆就代表成功：套件有裝好、`.env` 讀得到、Ollama 連得上。

接著開 JupyterLab：

```bash
uv run --no-sync jupyter lab
```

打開 `modules/module-01-llm-local/04_chat_api.ipynb`，從第一格往下執行。看到模型回覆和串流文字，就完成了。

> `uv run` 的意思是「用 `.venv` 裡的 Python 來執行後面的指令」，所以不需要手動 activate 環境。
> 加 `--no-sync` 是告訴 uv 不要檢查或調整環境，直接執行。不加也可以，但 uv 會先花時間比對鎖檔，並補裝預設群組。

## 啟動與切換環境

uv 沒有「切換環境」的指令，**它是看你目前所在的資料夾，決定用哪個環境**：每個專案各有自己的 `.venv`，你 `cd` 到哪個專案，`uv run` 就用那個專案的 `.venv`。所以切換環境就是切換資料夾。

### 做法一：不 activate，一律用 `uv run`（推薦）

```powershell
cd D:\path\to\awesome-ai-agent-tutorials-2026
uv run --no-sync python -V          # uses this repo's .venv

cd D:\path\to\other-project
uv run python -V                    # uses other-project's .venv
```

不用記自己現在在哪個環境，也不會忘記 deactivate。人在別的資料夾時，可以用 `--project` 指定要用哪個專案的環境：

```powershell
uv run --no-sync --project D:\path\to\awesome-ai-agent-tutorials-2026 python -V
```

### 做法二：傳統的 activate／deactivate

想直接打 `python`、`jupyter`，前面不加 `uv run`，就手動啟用：

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# Prompt turns into (ai-agent-tutorials-2026) PS D:\...>
python -V                           # now the .venv python
jupyter lab
deactivate                          # leave the environment
```

```bash
# macOS / Linux / WSL
source .venv/bin/activate
deactivate
```

要換到另一個專案的環境：先 `deactivate`，再到那個專案裡 activate。

### 確認現在用的是哪個環境

```bash
python -c "import sys; print(sys.prefix)"                     # path should end with .venv
uv run --no-sync python -c "import sys; print(sys.prefix)"
```

### 容易混淆的地方

- **activate 了 A 專案，卻在 B 專案裡跑 `uv run`**：uv 會用 B 的 `.venv`，並印出警告說兩者不一致。要強制用目前 activate 的那個環境，加 `--active`。
- **activate 不會幫你裝套件**：套件還是要靠 `uv sync` 安裝，activate 只是讓 `python` 這個指令指向 `.venv`。
- **想換 Python 版本**：不需要另外開環境，直接 `uv sync --locked --all-groups --python 3.12` 重建 `.venv`。

## 群組怎麼運作（最容易誤會的地方）

### `uv sync` 是「設成」，不是「加裝」

`uv sync` 會把 `.venv` 調整成**剛好等於**這次指令點名的內容，沒點到的套件會被刪掉：

```
uv sync --group m1    → .venv = 基本套件 + m1
uv sync --group m2    → .venv = 基本套件 + m2        (m1 的 torch 等被刪掉)
uv sync --group m3    → .venv = 基本套件 + m3        (m2 被刪掉)
```

所以**分 8 次各跑一組，最後只會剩第 8 組**。要多組並存，必須寫在同一條指令裡：

```bash
uv sync --locked --group m1 --group m3        # keep both
uv sync --locked --all-groups                 # keep everything
```

只想補裝一組、其他什麼都不刪，可以加 `--inexact`：

```bash
uv sync --locked --group m3 --inexact
```

`uv run` 不受這條規則影響：它只會補裝缺的套件，不會刪東西。

### 為什麼八組可以共用一個環境

`uv.lock` 已經把所有群組的版本一起算好，保證全部裝在同一個 `.venv` 裡也不會衝突。唯一的例外處理寫在 `pyproject.toml` 的 `override-dependencies`，原因見 [modules/README.md](modules/README.md#套件版本的一個例外)。

### 哪個模組用哪一組

| 模組 | 群組 | 要另外開的服務 |
|---|---|---|
| M1 本機 LLM | `m1` | Ollama |
| M2 Prompt 與結構化輸出 | `m2` | Ollama |
| M3 RAG | `m3` | Ollama（＋ `bge-m3`）；Chroma 選用 |
| M4 GraphRAG | `m4`，M4-04 還要 `m3` | Ollama、Neo4j（M4-03 起） |
| M5 Agent | `m5`，M5-03 還要 `m3` | Ollama；Postgres 選用 |
| M6 LoRA 微調 | `m6` | 建議 GPU，見 [infra/cloud-gpu.md](infra/cloud-gpu.md) |
| M7 MCP | `m7` | Ollama；n8n 選用 |
| M8 評估 | `m8` | Langfuse／Opik 選用（可用雲端免費版） |
| 旗艦專案 | `flagship` ＋ `dev` | 預設都不用；Postgres 選用 |

服務的開法：`cd infra` 之後執行 `docker compose --profile mN up -d`，會一次開好那一章需要的全部服務。詳見 [infra/README.md](infra/README.md)。

## 兩份 `.env`，別搞混

| 檔案 | 給誰讀 | 內容 |
|---|---|---|
| 根目錄 `.env` | notebook、`course_utils` | 模型端點、API 金鑰、連資料庫的帳密 |
| `infra/.env` | Docker 容器 | 容器的密碼、埠號 |

兩邊的**密碼和埠號要一致**。例如 `infra/.env` 的 `NEO4J_PASSWORD` 設成什麼，根目錄 `.env` 就要填一樣的值，notebook 才連得上。

## 日常操作速查

| 想做的事 | 指令 |
|---|---|
| 開 JupyterLab | `uv run --no-sync jupyter lab` |
| 用環境跑一支 Python 檔 | `uv run --no-sync python 檔名.py` |
| 啟用環境（PowerShell） | `.\.venv\Scripts\Activate.ps1` |
| 啟用環境（Bash） | `source .venv/bin/activate` |
| 離開環境 | `deactivate` |
| 看現在用哪個 Python | `python -c "import sys; print(sys.prefix)"` |
| 看環境裡裝了什麼 | `uv pip list` |
| 加裝某一組、不刪其他 | `uv sync --locked --group mN --inexact` |
| 裝回全部 | `uv sync --locked --all-groups` |
| `git pull` 之後同步新套件 | 重跑你平常用的那條 `uv sync` 指令 |
| 看服務有沒有活著 | `cd infra; docker compose ps` |
| 暫停所有服務（資料保留） | `cd infra; docker compose --profile all stop` |
| 環境壞了，砍掉重來 | 刪掉 `.venv/` 資料夾，重跑 `uv sync --locked --all-groups` |

VS Code 使用者：打開 notebook 後，右上角選 kernel，選 `.venv` 裡的 Python（路徑會包含 `.venv`）。

## 常見問題

**`ModuleNotFoundError: No module named 'xxx'`**
這個模組的群組沒裝，或被之後的 `uv sync` 刪掉了。對照上面的「哪個模組用哪一組」，用 `--inexact` 補裝，或直接 `uv sync --locked --all-groups`。

**`Connection refused`／連不到 `localhost:11434`**
Ollama 沒開。原生安裝的話打開 Ollama 程式；Docker 的話到 `infra/` 跑 `docker compose --profile m1 up -d`。用 `curl http://localhost:11434/api/version` 確認。

**有獨立顯卡，模型回答卻很慢**
多半是沒用到 GPU。照第 3 步「確認有沒有用到 GPU」跑 `ollama ps`，`PROCESSOR` 顯示 `100% CPU` 就是這個問題；Docker 版最常見的原因是啟動時沒疊 `compose.gpu.yml`。

**`model "qwen2.5:3b" not found`**
模型還沒下載。執行 `ollama pull qwen2.5:3b`（Docker 版：`docker compose exec ollama ollama pull qwen2.5:3b`）。

**`uv sync --locked` 報錯說鎖檔需要更新**
有人改了 `pyproject.toml` 但沒更新 `uv.lock`。先 `git pull` 拿最新版本；如果是你自己改的，執行 `uv lock` 之後再 sync。

**雲端 API 回 400**
看 `.env.example` 裡的註解：GPT-5 系列不收 `max_tokens`／`temperature`；DeepSeek 不支援 `json_schema` 結構化輸出。

**PowerShell 執行 `Activate.ps1` 出現「因為這個系統上已停用指令碼執行」**
Windows 預設不讓 PowerShell 跑腳本。執行一次 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`，只影響你自己的帳號。或者不 activate，改用 `uv run`。

**JupyterLab 裡的 kernel 不是 `.venv` 的 Python**
一律用 `uv run --no-sync jupyter lab` 啟動，不要用電腦上另外裝的 jupyter。
