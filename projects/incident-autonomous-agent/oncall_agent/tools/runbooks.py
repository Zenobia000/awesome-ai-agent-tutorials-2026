"""Runbook 混合檢索：Dense + BM25，用 RRF 合併；Dense 失敗就只用 BM25。

Dense 向量從哪來取決於模式：
- demo：離線 LSA（TF-IDF + SVD），不需下載模型，只是教學替身。
- live：Ollama 的 bge-m3 embedding。
"""

import os
import re

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from ..config import ROOT


def tokens(text):
    return re.findall(r"[a-z0-9_-]+|[一-鿿]", text.lower())


def offline_embedder(corpus):
    """Fit a tiny latent semantic space on the runbooks themselves."""
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(1, 3))
    svd = TruncatedSVD(n_components=len(corpus) - 1, random_state=42)
    svd.fit(vectorizer.fit_transform(corpus))
    return lambda texts: svd.transform(vectorizer.transform(texts))


def ollama_embedder(texts):
    from openai import OpenAI

    client = OpenAI(
        base_url=os.getenv("LOCAL_BASE_URL") or "http://localhost:11434/v1",
        api_key="ollama",
        timeout=30,
        max_retries=0,
    )
    response = client.embeddings.create(
        model=os.getenv("EMBED_MODEL") or "bge-m3", input=texts
    )
    return [item.embedding for item in response.data]


def rrf(*rankings, k=60):
    """Reciprocal Rank Fusion: score = sum of 1 / (k + rank)."""
    scores = {}
    for ranking in rankings:
        for rank, index in enumerate(ranking, start=1):
            scores[index] = scores.get(index, 0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True), scores


class Runbooks:
    def __init__(self, mode="demo"):
        files = sorted((ROOT / "data/runbooks").glob("*.md"))
        self.docs = [{"source": p.name, "text": p.read_text()} for p in files]
        texts = [d["text"] for d in self.docs]
        self.bm25 = BM25Okapi([tokens(t) for t in texts])
        self.embed = (
            ollama_embedder if mode == "live" else offline_embedder(texts)
        )
        self.doc_vectors = None  # embedded on first search

    def dense_ranking(self, query):
        if self.doc_vectors is None:
            self.doc_vectors = normalize(
                self.embed([d["text"] for d in self.docs])
            )
        similarity = self.doc_vectors @ normalize(self.embed([query]))[0]
        return [int(i) for i in np.argsort(-similarity) if similarity[i] > 0]

    def sparse_ranking(self, query):
        scores = self.bm25.get_scores(tokens(query))
        return [int(i) for i in np.argsort(-scores) if scores[i] > 0]

    def search(self, query, limit=3):
        try:
            dense, method = self.dense_ranking(query), "dense+bm25+rrf"
        except Exception:
            # A dead embedding service degrades retrieval; it never blocks it.
            dense, method = [], "bm25-fallback"
        order, scores = rrf(dense, self.sparse_ranking(query))
        hits = [
            {**self.docs[i], "score": round(scores[i], 4)}
            for i in order[:limit]
        ]
        return {"method": method, "hits": hits}
