# Qdrant：向量資料庫（M3）

Qdrant 存向量和 payload（metadata），用「意思相近」找文件片段。M3 的 `02`～`04` 用它存稠密向量，`10` 再把 BM25 稀疏向量也放進去，讓伺服器端做混合檢索（prefetch ＋ RRF）。
它自帶網頁 dashboard，存進去的點、向量和 payload 都看得到。

| 模式 | 怎麼連 | 什麼時候用 |
|---|---|---|
| 伺服器（本課） | `QdrantClient(url="http://localhost:6333")` | 上課用這個：dashboard 看得到資料，多個程式可以共用 |
| 內嵌 | `QdrantClient(path="./qdrant_db")` 或 `QdrantClient(":memory:")` | 沒有 Docker 時的退路。沒有 dashboard，也不支援伺服器端的 `qdrant/bm25` |

## 啟動

```bash
cd infra
docker compose up -d qdrant
```

資料存在 Docker volume `aiagent_qdrant`（容器內 `/qdrant/storage`），關掉容器不會遺失。

notebook 從 repo 根目錄 `.env` 的 `QDRANT_URL` 讀網址，預設 `http://localhost:6333`。

## 確認活著

```bash
docker compose ps qdrant          # STATUS 要是 Up (healthy)
curl http://localhost:6333        # 回傳 {"title":"qdrant - vector search engine","version":"1.20.3",...}
```

瀏覽器打開 `http://localhost:6333/dashboard`，Collections 頁可以點進每個 collection 看點和向量。

用 Python 寫入再讀回：

```python
from qdrant_client import QdrantClient, models

client = QdrantClient(url="http://localhost:6333")
client.create_collection("smoke", vectors_config=models.VectorParams(size=3, distance=models.Distance.COSINE))
client.upsert("smoke", [models.PointStruct(id=1, vector=[0.1, 0.2, 0.3], payload={"text": "魯夫是草帽海賊團船長"})])
print(client.count("smoke").count)   # 1
client.delete_collection("smoke")
```

## 版本要對齊

伺服器映像（`QDRANT_TAG`，預設 v1.20.3）和 Python 套件 `qdrant-client`（1.20.x）的 minor 版本要一致。差太多時，客戶端會印出版本不相容的警告，新功能（例如 `RrfQuery` 的 `k`）也可能不存在。
查 Python 端版本：`uv run python -c "import importlib.metadata as m; print(m.version('qdrant-client'))"`。

## 關掉、清掉

```bash
docker compose stop qdrant        # 暫停
docker compose rm -sf qdrant      # 移除容器，資料保留
docker volume rm aiagent_qdrant   # 刪資料（要先移除容器）
```

只想刪掉某個 collection：在 dashboard 刪，或 `client.delete_collection("名稱")`。

## 常見問題

| 症狀 | 修法 |
|---|---|
| 6333 埠被佔用（例如別的專案也開了 Qdrant） | 改 `infra/.env` 的 `QDRANT_PORT`（例如 6335），根目錄 `.env` 的 `QDRANT_URL` 一起改成 `http://localhost:6335` |
| `docker compose up -d qdrant` 回報 `required variable NEO4J_PASSWORD is missing` | compose 會先檢查整個檔案的變數。先照 [README](../README.md) 第 1 步建好 `infra/.env`，填上 `NEO4J_PASSWORD`、`POSTGRES_PASSWORD` |
| 寫入時 `Wrong input: Vector dimension error` | collection 建立時的 `size` 跟 embedding 模型不同（bge-m3 是 1024，text-embedding-3-small 是 1536）。換模型就刪掉 collection 重建 |
| `qdrant/bm25` 查中文都沒結果 | 預設斷詞器不切中文，要給 `options={"tokenizer": "multilingual"}`。它會丟掉純數字片段，錯誤碼多的語料改用自己斷詞的稀疏向量（見 M3-10 Step 9） |
