# 模組 3：RAG 檢索增強生成

先看模型對公司內部的事怎麼亂答，再用 Qdrant 把文件塞給它（自帶網頁 dashboard，存進去的資料看得到）；接著逐一加上分塊、混合檢索、重排序，最後用題庫量出每一步的效果。
原理（為什麼、名詞、常見坑、多模態 RAG 的取捨）寫在 [`00_concepts.md`](00_concepts.md)，notebook 直接用套件做事。

| notebook | 做什麼 | 需要 |
|---|---|---|
| `00_concepts.md` | 原理紀要：embedding、分塊、BM25／RRF、重排、評估、PDF 解析、MinerU、RAG-Anything 的判斷 | 閱讀 |
| `01_embeddings.ipynb` | bge-m3 向量、cosine、PCA 散點圖、KMeans 分群、相似不等於相關 | Ollama |
| `02_first_rag.ipynb` | 沒有 RAG 時的幻覺 → 自己算向量寫進 Qdrant、在 dashboard 看資料、查詢、組 prompt → payload 過濾擋掉舊版文件 | Ollama、Qdrant 伺服器 |
| `03_chunking.ipynb` | LlamaIndex 的固定長度 vs 依標題切 vs 補上下文，畫長度分布、比命中率 | Ollama、Qdrant、llama-index-core |
| `04_hybrid_rrf.ipynb` | jieba＋rank_bm25 的關鍵字檢索、RRF 合併、LlamaIndex `QueryFusionRetriever` 對答案 | Ollama、Qdrant、rank-bm25、jieba |
| `05_rerank_and_query.ipynb` | cross-encoder 重排、名次變化圖、查詢改寫、HyDE、small-to-big | 下載重排模型約 470MB；GPU 可選 |
| `06_rag_eval.ipynb` | **Lab 3**：Hit@k、MRR、規則版與 LLM 評審的答對率、錯誤歸因，基線 vs 最佳組合 | 同上；約 5～10 分鐘 |
| `07_llamaindex.ipynb` | 用 LlamaIndex 重組整條管線，自訂 BM25 Retriever、重排 postprocessor，對照拼裝版 | Ollama、llama-index |
| `08_pdf_parsing.ipynb` | 選讀：雙欄交錯、表格攤平、區塊偵測；MinerU 與 olmocr 的輸出長什麼樣 | pymupdf（不下載模型） |
| `09_semantic_extraction_nq1d.ipynb` | 選讀：LLM 語意萃取索引卡（Pydantic）、合併 markdown vs NQ1D 多向量入口、句型撞車、三路 RRF 組合技 | Ollama；預設讀 `data/section_cards.jsonl` 快取，全部重跑約 4 分鐘 |
| `10_qdrant_hybrid.ipynb` | 選讀：把 BM25 稀疏向量也存進 Qdrant，伺服器端 prefetch ＋ RRF 混合檢索、payload 索引過濾、依文件分組；對照 `qdrant/bm25` 內建斷詞的數字陷阱 | Ollama、Qdrant 伺服器 |
| `11_multimodal_rag.ipynb` | 選讀：圖裡的數字先寫成文字，放進同一座文字索引；對照「只有內文」會落空 | 看圖要 OpenAI 金鑰（沒有就用事先對過的描述）；embedding 走 `course_utils.embed` |

**驗證環境**（2026-11-19，01–08 全部重跑通過；`09` 於 2026-11-30 執行；`02`～`04` 改成不 import `rag_utils` 後於 2026-12-06 重跑，數字不變）：Python 3.12.13、chromadb 1.5.9、llama-index-core 0.14.26、llama-index-embeddings-ollama 0.11.0、llama-index-llms-openai-like 0.9.0、sentence-transformers 6.3.0、transformers 5.23.0、torch 2.15.0、openai 3.55.1、rank-bm25 0.2.2、jieba 0.42.1、pymupdf 2.1、scikit-learn 1.9.1；Ollama `qwen2.5:3b`、`bge-m3`。

## 準備

```bash
uv sync --group m3
cp .env.example .env
ollama pull qwen2.5:3b && ollama pull bge-m3
docker compose -f infra/compose.yml --profile m3 up -d qdrant   # 02～04 用；dashboard 在 http://localhost:6333/dashboard
uv run jupyter lab modules/module-03-rag
```

`02`～`04` 連 `.env` 的 `QDRANT_URL`（預設 `http://localhost:6333`），collection 名稱是 `m3_lab02`、`m3_lab03_0`～`3`、`m3_lab04`（`10` 用 `m3_hybrid`），重跑時會先刪掉同名的再建。`05` 以後的 `rag_utils` 仍用 Chroma（記憶體模式，不需要伺服器）。

notebook 要從本資料夾開啟（讀的是相對路徑 `data/`；`05` 以後還會 `import rag_utils`）。

## 資料

- `data/docs/`：虛構電商「海風科技」的 30 份內部技術文件（服務說明、runbook、事故回顧、FAQ、政策），含 2 份已封存的舊版說明。
  文件刻意放了大量錯誤碼、指令、版本號，讓純向量檢索有機會出錯。模組 5 與旗艦專案會沿用這份語料。
  檔名是「類型-服務代號-主題」：

  | 前綴 | 類型 | 例子 |
  |---|---|---|
  | `svc-` | 服務說明（錯誤碼表、限流、設定） | `svc-tidepay.md` |
  | `rb-` | runbook，處理某個錯誤碼的步驟 | `rb-tp-4012-3ds-timeout.md` |
  | `pm-` | 事故回顧，日期即事故編號 | `pm-2026-0607-auth-outage.md` 對應 INC-2026-0607 |
  | `faq-`、`policy-`、`glossary` | 常見問答、政策、名詞表 | `faq-oncall.md` |
  | `archive-` | 已封存的舊版說明，數字和現行版不同 | `archive-svc-breakwater-v2.md` |

  | 服務代號 | 是什麼 | 錯誤碼前綴 |
  |---|---|---|
  | `breakwater` | API 閘道（限流、JWKS 快取） | `BW-` |
  | `tidepay` | 支付閘道 | `TP-` |
  | `lighthouse-auth` | 認證 | `AUTH-` |
  | `anchor-order` | 訂單 | `ORD-` |
  | `harbor-stock` | 庫存 | `STK-` |
  | `current-mq` | 訊息佇列 | |
  | `reef-search` | 商品搜尋 | |
  | `gull-notify` | 通知 | `NTF-` |
  | `sandbar-dw` | 資料倉儲 | |
- `data/section_cards.jsonl`：`09` 用 `qwen2.5:3b` 為 113 個小節萃取的索引卡快取（模型原始輸出，含錯誤，教材刻意保留）。
- `data/qa.jsonl`：38 題評估題庫（`question`、`answer`、`doc_ids`、`type`）。23 題靠關鍵字、15 題靠語意。
- `data/parser_sample/`：*Attention Is All You Need* 第 8 頁 Table 2 的 pymupdf 與 olmocr 解析結果（論文首頁聲明允許學術用途重製表格），供 `08` 對照。
- `rag_utils.py`：`02`～`04` 直接寫在 notebook 裡的步驟（讀文件、切塊、建 Chroma collection、BM25、RRF、評估指標），收成小函式給 `05` 以後用，外加帶重試的 `ask`。`02`～`04` 不 import 它，整條管線在 notebook 裡一步步看得到。

## 注意事項

- **Linux／Windows 用 uv 安裝時，LlamaIndex 的 `SentenceSplitter` 可能報 `PermissionError: refusing multiply-linked file`。** uv 預設用硬連結安裝套件，LlamaIndex 內附的 NLTK 資料會被安全檢查擋下。解法擇一：
  - 安裝時改成複製：`UV_LINK_MODE=copy uv sync --group m3 --reinstall-package llama-index-core`
  - 或打破那個資料夾的硬連結：`d=.venv/lib/python3.*/site-packages/llama_index/core/_static/nltk_cache; cp -r $d $d.tmp && rm -rf $d && mv $d.tmp $d`
  本模組 notebook 用 `MarkdownNodeParser`、`TokenTextSplitter`，不受影響。

- Qdrant 的資料存在 Docker volume，關掉 notebook 也還在；不要另外把資料庫檔放進 repo。`rag_utils` 的 Chroma 一律用 `EphemeralClient`（只在記憶體）。
- LlamaIndex 預設的 `SentenceSplitter` 需要 NLTK 資料；本模組改用 `MarkdownNodeParser` 與 `TokenTextSplitter`，不受影響。
- `qwen2.5:3b` 當生成器與評審都不穩：同一題重跑可能從對變錯，當評審時與規則版的一致率不高。檢索指標（Hit@k、MRR）是確定的，答對率差一兩題不要過度解讀。
- Ollama 被多人同時使用時偶爾逾時，`rag_utils.ask` 會自動重試；notebook 輸出裡的「第 1 次呼叫失敗」訊息就是這個。
- 已存的輸出是一次實際執行的結果，模型回答每次可能不同。

## 對應投影片

「RAG 是什麼」「搭橋：改輸入還是改權重」「RAG 離線與在線兩條鏈路」「向量空間與 metadata 過濾」「固定長度切分的截斷」「依標題切分並保留章節」「語義切分 vs 代理切分」「補背景讓檢索失敗率下降」「BM25 與向量的盲區」「混合檢索與重排」「RRF 怎麼算」「重排漏斗與模型」「雙塔與 Cross-Encoder」「父子片段：小的找、大的回」「文件轉問答：多開搜尋入口」「組合技：語意萃取接 NQ1D」「NQ1D 的陷阱：句型撞車」「萃取與 NQ1D 的實測」「PDF 表格：轉成 Markdown」「多模態 RAG：先把區塊拆出來」「Lab 3 架構」「Lab 3 切分與入庫」「Lab 3 檢索到組裝」「RAG 常見踩坑」「面試：RAG 檢索」

---

<sub>© 2026 桑尼資料科學 版權所有。本教材以 [MIT License](../../LICENSE) 釋出，轉載、改編請保留此聲明。</sub>
