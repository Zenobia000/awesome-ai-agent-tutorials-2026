# 模組 1：LLM 底層與本地環境

原理寫在 `00_concepts.md`。檔名順序就是上課順序：01 到 06 走 API，07、08 才下載地端小模型。

**建議閱讀順序**

1. `01_tokens.ipynb`：一句話怎麼變成 token、怎麼估錢
2. `02_chat_api.ipynb`：用 API 對話
3. `03_dual_track.ipynb`：雲端失敗就退回本機
4. `04_multimodal_api.ipynb`：圖片、語音
5. `05_providers.ipynb`：換供應商
6. `06_litellm_and_cost.ipynb`：統一介面和費用
7. `07_huggingface.ipynb`：這時才認識 Hugging Face、下載 0.5B
8. `08_next_token.ipynb`：打開這個小模型，看它怎麼猜下一個 token

地端 demo 以 4GB 顯存為準（GTX 1050 Ti、GTX 1060 6GB）。沒有 GTX 1060 Ti。2GB 的 1050、3GB 的 1060，或沒有獨顯，Lab 1-07、Lab 1-08 改用 CPU 或 Colab 的 T4。API 那幾本不需要這張顯卡：有金鑰走雲端，沒有就用 Ollama 的量化 3B。

| notebook／檔案 | 做什麼 | 需要 |
|---|---|---|
| `00_concepts.md`（先讀） | 原理紀要：token 與 BPE、下一個 token 預測與 softmax、溫度／top-p、attention 與 Q/K/V、O(N²) context 成本、為什麼記不住對話、幻覺、Hugging Face 生態系、API 怎麼計費 | — |
| `01_tokens.ipynb` | 用 tiktoken 與 Qwen tokenizer 看切分、印出 BPE 合併規則、中英文 token 數比較、數 token 估費用。對話格式留到 07 再攤開。02 只送 `messages` | 下載 Qwen tokenizer（數 MB） |
| `02_chat_api.ipynb` | Chat API：`messages`、system、溫度、記不住對話與越聊越貴、`finish_reason`、串流、Responses API。只打雲端。攤平留到 07 | `CLOUD_API_KEY` |
| `03_dual_track.ipynb` | Lab 1：雲端優先、失敗自動退回本地的客戶端，成品是 `course_utils/llm.py` | Ollama；雲端金鑰選填 |
| `04_multimodal_api.ipynb` | 圖片放進 messages、圖片 token、把圖餵給模型、生成圖片、文字轉語音、雲端轉錄；財報 PDF（Step 13～16）：執行時下載凱基的台積電報告，pymupdf 只讀得到文字層；整份 PDF 放進 `content` 會讀錯密集表格，改送單頁高解析度圖、用 Pydantic 擷取，再用四季加總對全年對帳。本機 Whisper（Step 9、10）是選讀 | `OPENAI_API_KEY` 選填；Step 13 下載約 2MB 的 PDF（不進 git）；選讀才下載 whisper-tiny 約 150MB |
| `05_providers.ipynb` | 換 base_url 連 Ollama／OpenRouter／DeepSeek／OpenAI，Ollama 原生 API，Anthropic 格式對照與延遲圖 | Ollama；各家金鑰選填 |
| `06_litellm_and_cost.ipynb` | LiteLLM `completion()` 一個函式打四家、統一回應與錯誤型別、`Router` fallback；查價目表、手算費用對帳 `completion_cost()`、推理 token 與 `reasoning_effort` 的費用差、中英文／輸入輸出／長對話的費用圖、預算追蹤器、LiteLLM Proxy 是什麼 | Ollama；各家金鑰選填（有 OpenAI 金鑰時最多 8 次 `gpt-5.4-nano` 雲端呼叫，花費不到 0.01 美元） |
| `07_huggingface.ipynb` | Hugging Face 入門：Hub 查模型與 model card、gated 與 `HF_TOKEN`、只下載 `config.json` 比四種尺寸、本機快取與大小圖、tokenizer／model／`pipeline` 對話、參數分布圖、`safetensors`、`datasets` 的 `map` 與切分、`peft`／`accelerate` 的位置、HF vs Ollama | 網路；下載約 1GB（與 08 共用快取）、ag_news 約 20MB |
| `08_next_token.ipynb` | 打開 Qwen2.5-0.5B 看 logits 與 top-k 機率；`generate()` 調溫度、top-p；畫真實模型的 attention 熱圖；看幻覺 | 下載約 1GB；GPU 可選 |

**驗證環境**（2026-11-19 全部重跑通過；`04` 的 Step 13～16 於 2026-12-06 用 `gpt-5.4-nano` 執行：整份 PDF 讀錯，單頁高解析度＋`reasoning_effort="low"` 三欄全對、對帳一致）：Python 3.12.13、openai 3.55.1、tiktoken 0.14.0、huggingface_hub 2.4.0、transformers 5.23.0、datasets 5.2.0、safetensors 0.8.0、peft 0.21.3、accelerate 1.16.0、torch 2.15.0、litellm 1.110.1、requests 2.34.2；Ollama 0.40.16（qwen2.5:3b）。

## 準備

Ollama 安裝見 [infra/services/ollama.md](../../infra/services/ollama.md)；沒有 GPU 見 [infra/cloud-gpu.md](../../infra/cloud-gpu.md)。

```bash
uv sync --group m1
cp .env.example .env
ollama pull qwen2.5:3b
uv run jupyter lab modules/module-01-llm-local
```

notebook 從本資料夾開啟（`01_tokens` 讀的是相對路徑 `data/one_piece.txt`）。

雲端金鑰都是選填，放在 `.env`：`OPENAI_API_KEY`（02、04、05、06）、`OPENROUTER_API_KEY`、`DEEPSEEK_API_KEY`、`ANTHROPIC_API_KEY`（05、06）。沒填的步驟會印出說明並略過，notebook 照樣能跑完。

雲端模型（2026-12）：文字一律用 `gpt-5.4-nano`（推理模型，不收 `max_tokens`、要寫 `max_completion_tokens`；`temperature` 只在 `reasoning_effort="none"` 時可調），每本只在一個變數定義。`04` 的轉錄用 `gpt-transcribe`；生圖用 `gpt-image-2.6-flare`；文字轉語音走 Realtime 的 `gpt-realtime-2.1-mini`。
`04` 用到的圖片和語音已存在 `data/`：`gen_ship.jpg` 是動畫裡千陽號的截圖（刪掉會改用 `gpt-image-2.6-flare` 生成），`luffy_line.mp3` 是動畫第 1033 集魯夫的日語原聲，Step 9–11 拿它做語音轉文字。文字轉語音是另一段：Step 8 用 Realtime 把稿子合成 `data/tts_line.wav`，語調和快慢都在同一格；檔案在就不會重打 API。
Hugging Face 的下載預設存在 `~/.cache/huggingface`，磁碟不夠就在 `.env` 設 `HF_HOME` 指到大磁碟；`hf cache ls` 看各模型佔多少空間（`07` 有示範）。

## 已存的輸出

notebook 裡保留了一次執行結果，方便先讀再跑。模型回答每次可能不同；
`qwen2.5:3b` 對海賊王的知識很弱、常答錯，這正好是模組 3 RAG 要解決的問題。

---

<sub>© 2026 桑尼資料科學 版權所有。本教材以 [MIT License](../../LICENSE) 釋出，轉載、改編請保留此聲明。</sub>
