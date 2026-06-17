import json
import math
import re
from pathlib import Path

from src import config
from src.rag.build_index import build_index, infer_city, infer_doc_type, infer_tags, load_documents
from src.rag.embeddings import get_embedding_function


KEYWORD_ALIASES = {
    "武汉": ["武汉", "江城", "武昌", "汉口"],
    "成都": ["成都", "川渝", "美食", "休闲"],
    "上海": ["上海", "江浙沪", "江南", "水乡", "拍照"],
    "雨天": ["雨天", "下雨", "室内", "备选"],
    "独自": ["独自", "一个人", "安全"],
    "预算": ["预算", "低预算", "省钱", "800"],
    "交通": ["交通", "路线", "时间", "三个城市", "太赶"],
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9]+", text)
    chars = list(text)
    expanded = tokens + chars
    for key, aliases in KEYWORD_ALIASES.items():
        if key in text or any(alias in text for alias in aliases):
            expanded.extend(aliases)
    return [token for token in expanded if token.strip()]


def _keyword_score(query: str, content: str, source: str) -> float:
    q_tokens = _tokenize(query)
    haystack = content + source
    if not q_tokens:
        return 0.0
    hits = sum(1 for token in q_tokens if token in haystack)
    title_bonus = sum(2 for token in q_tokens if token in source)
    return min(1.0, (hits + title_bonus) / max(len(q_tokens), 1))


def _parse_tags(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except json.JSONDecodeError:
            return [item for item in re.split(r"[,，、]\s*", value) if item]
    return []


def _source_role(doc_type: str, section: str, tags: list[str], source: str) -> str:
    if "预算" in section or doc_type == "rule" and "预算" in source:
        return "用于预算判断"
    if "交通" in section or "路线" in section or "交通" in source:
        return "用于路线时间估算"
    if "雨天" in source or "雨天" in section:
        return "用于雨天备选"
    if "安全" in source or "安全" in section:
        return "用于安全提醒"
    if doc_type == "route":
        return "用于推荐目的地"
    if doc_type == "theme":
        return "用于匹配旅行偏好"
    if doc_type == "city":
        return "用于生成城市行程"
    return "用于补充旅行规则"


def _result_item(content: str, metadata: dict, score, match_type: str) -> dict:
    source = metadata.get("source", "unknown")
    section = metadata.get("section", "全文")
    doc_type = metadata.get("doc_type") or infer_doc_type(source)
    city = metadata.get("city") or infer_city(source, content)
    tags = _parse_tags(metadata.get("tags")) or infer_tags(source, content)
    return {
        "content": content,
        "source": source,
        "section": section,
        "doc_type": doc_type,
        "city": city,
        "tags": tags,
        "score": round(float(score), 4) if isinstance(score, (int, float)) else score,
        "match_type": match_type,
        "role": _source_role(doc_type, section, tags, source),
    }


def keyword_retrieve(query: str, top_k: int = 3) -> dict:
    scored = []
    for doc in load_documents():
        content = doc["content"]
        metadata = doc["metadata"]
        score = _keyword_score(query, content, metadata.get("source", "unknown"))
        if score > 0:
            scored.append(_result_item(content[:500], metadata, score, "关键词命中"))
    scored.sort(key=lambda x: x["score"], reverse=True)
    results = scored[:top_k]
    return {
        "query": query,
        "results": results,
        "sources": list(dict.fromkeys(item["source"] for item in results)),
        "fallback_used": True,
        "embedding_provider": "keyword_fallback",
    }


def _distance_to_score(distance: float | None) -> float:
    if distance is None:
        return 0.0
    return round(1 / (1 + math.sqrt(max(distance, 0))), 4)


def retrieve_travel_knowledge(query: str, top_k: int = 3) -> dict:
    chroma_dir = Path(config.CHROMA_DIR)
    if not chroma_dir.exists():
        build_index(rebuild=True)
    try:
        import chromadb

        client = chromadb.PersistentClient(path=str(chroma_dir))
        collection = client.get_collection(
            name="travel_knowledge",
            embedding_function=get_embedding_function(),
        )
        raw = collection.query(query_texts=[query], n_results=top_k)
        documents = raw.get("documents", [[]])[0]
        metadatas = raw.get("metadatas", [[]])[0]
        distances = raw.get("distances", [[]])[0]
        results = []
        for content, metadata, distance in zip(documents, metadatas, distances):
            results.append(_result_item(content, metadata or {}, _distance_to_score(distance), "向量相似度"))
        if not results:
            return keyword_retrieve(query, top_k)
        keyword_results = keyword_retrieve(query, top_k).get("results", [])
        merged = []
        seen_sources = set()
        # Hybrid retrieval: keep explicit Chinese keyword matches visible, then fill
        # remaining slots with embedding results. This is more stable for short
        # Chinese classroom queries such as "预算800" or "两天三个城市".
        for item in keyword_results + results:
            source = item["source"]
            if source in seen_sources:
                continue
            merged.append(item)
            seen_sources.add(source)
            if len(merged) >= top_k:
                break
        return {
            "query": query,
            "results": merged,
            "sources": list(dict.fromkeys(item["source"] for item in merged)),
            "fallback_used": False,
            "embedding_provider": config.EMBEDDING_PROVIDER,
        }
    except Exception:
        return keyword_retrieve(query, top_k)
