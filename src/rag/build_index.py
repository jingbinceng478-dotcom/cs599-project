import argparse
import json
import re
import shutil
from pathlib import Path

from src import config
from src.rag.embeddings import get_embedding_function


SECTION_NAMES = [
    "适合人群",
    "推荐旅行天数",
    "旅行风格标签",
    "核心推荐",
    "推荐行程节奏",
    "预算建议",
    "交通建议",
    "注意事项",
    "适合的用户问题",
]

CITY_NAMES = ["北京", "上海", "成都", "重庆", "西安", "杭州", "南京", "武汉", "长沙", "厦门", "青岛", "苏州", "广州", "深圳", "天津", "乌镇", "华山"]
TAG_KEYWORDS = ["美食", "拍照", "自然", "历史", "夜景", "低预算", "轻松", "购物", "雨天", "安全", "水乡", "海滨", "朋友", "情侣", "独自"]


def split_text(text: str, chunk_size: int = 420, overlap: int = 60) -> list[str]:
    clean = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    chunks = []
    start = 0
    while start < len(clean):
        end = min(start + chunk_size, len(clean))
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = max(end - overlap, start + 1)
    return chunks


def infer_doc_type(filename: str) -> str:
    try:
        index = int(filename.split("_", 1)[0])
    except ValueError:
        index = 0
    if 1 <= index <= 12:
        return "city"
    if 13 <= index <= 20:
        return "route"
    if 21 <= index <= 28:
        return "theme"
    if 29 <= index <= 32:
        return "rule"
    return "unknown"


def infer_city(filename: str, text: str = "") -> str:
    haystack = filename + "\n" + text[:400]
    for city in CITY_NAMES:
        if city in haystack:
            return city
    return "unknown"


def infer_tags(filename: str, text: str = "") -> list[str]:
    haystack = filename + "\n" + text[:1200]
    tags = [tag for tag in TAG_KEYWORDS if tag in haystack]
    return list(dict.fromkeys(tags))


def split_markdown_sections(text: str) -> list[tuple[str, str]]:
    title_match = re.search(r"^#\s+(.+)$", text, flags=re.M)
    title = title_match.group(1).strip() if title_match else "文档概览"
    sections: list[tuple[str, str]] = []
    pattern = r"^##\s+(.+?)\s*$"
    matches = list(re.finditer(pattern, text, flags=re.M))
    if not matches:
        return [(title, text.strip())]
    preface = text[: matches[0].start()].strip()
    if preface:
        sections.append(("标题与概览", preface))
    for idx, match in enumerate(matches):
        section = match.group(1).strip()
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((section if section in SECTION_NAMES else section, body))
    return sections


def load_documents(knowledge_dir: str | None = None) -> list[dict]:
    base = Path(knowledge_dir or config.TRAVEL_KNOWLEDGE_DIR)
    docs = []
    for path in sorted(base.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        city = infer_city(path.name, text)
        doc_type = infer_doc_type(path.name)
        doc_tags = infer_tags(path.name, text)
        for section_idx, (section, section_text) in enumerate(split_markdown_sections(text)):
            section_tags = list(dict.fromkeys(doc_tags + infer_tags(section, section_text)))
            chunks = split_text(section_text, chunk_size=500, overlap=80)
            for chunk_idx, chunk in enumerate(chunks):
                chunk_id = f"{path.stem}-{section_idx}-{chunk_idx}"
                content = f"# {path.stem}\n## {section}\n{chunk}"
                docs.append(
                    {
                        "id": chunk_id,
                        "content": content,
                        "metadata": {
                            "source": path.name,
                            "section": section,
                            "doc_type": doc_type,
                            "city": city,
                            "tags": json.dumps(section_tags, ensure_ascii=False),
                        },
                    }
                )
    return docs


def build_index(rebuild: bool = True) -> dict:
    docs = load_documents()
    chroma_dir = Path(config.CHROMA_DIR)
    if rebuild and chroma_dir.exists():
        shutil.rmtree(chroma_dir)
    try:
        import chromadb

        client = chromadb.PersistentClient(path=str(chroma_dir))
        collection = client.get_or_create_collection(
            name="travel_knowledge",
            embedding_function=get_embedding_function(),
            metadata={"description": "CS599 WeekendTripAgent knowledge base"},
        )
        if docs:
            collection.upsert(
                ids=[doc["id"] for doc in docs],
                documents=[doc["content"] for doc in docs],
                metadatas=[doc["metadata"] for doc in docs],
            )
        return {
            "built": True,
            "backend": f"chroma_{config.EMBEDDING_PROVIDER}_embedding",
            "chunks": len(docs),
            "path": str(chroma_dir),
        }
    except Exception as exc:
        chroma_dir.mkdir(parents=True, exist_ok=True)
        marker = chroma_dir / "KEYWORD_FALLBACK.txt"
        marker.write_text(f"Chroma index unavailable, keyword fallback active: {exc}", encoding="utf-8")
        return {"built": False, "backend": "keyword_fallback", "chunks": len(docs), "error": str(exc)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build WeekendTripAgent Chroma index.")
    parser.add_argument("--no-rebuild", action="store_true", help="Do not delete existing Chroma dir.")
    args = parser.parse_args()
    result = build_index(rebuild=not args.no_rebuild)
    print(result)


if __name__ == "__main__":
    main()
