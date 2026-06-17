import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = Path(__file__).resolve().parent

# load_dotenv does not override existing OS environment variables by default.
load_dotenv(PROJECT_ROOT / ".env")


def _read_windows_env(name: str) -> str | None:
    """Read Windows env vars even if this terminal was not restarted."""
    if os.name != "nt":
        return None

    try:
        import winreg
    except OSError:
        return None

    locations = [
        (winreg.HKEY_CURRENT_USER, "Environment"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
    ]
    for hive, subkey in locations:
        try:
            with winreg.OpenKey(hive, subkey) as key:
                value, _ = winreg.QueryValueEx(key, name)
                if value:
                    return str(value)
        except OSError:
            continue
    return None


def _get_env(name: str, default: str | None = None) -> str | None:
    return os.getenv(name) or _read_windows_env(name) or default


DEEPSEEK_API_KEY = _get_env("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = _get_env("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = _get_env("DEEPSEEK_MODEL", "deepseek-chat")

_mock_mode_env = (_get_env("MOCK_MODE", "") or "").lower()
if _mock_mode_env == "true":
    MOCK_MODE = True
elif _mock_mode_env == "false":
    MOCK_MODE = False if DEEPSEEK_API_KEY else True
else:
    MOCK_MODE = False if DEEPSEEK_API_KEY else True

CHROMA_DIR = _get_env("CHROMA_DIR", str(SRC_ROOT / "data" / "chroma_db"))
DATABASE_PATH = _get_env("DATABASE_PATH", str(SRC_ROOT / "data" / "app.db"))
TRAVEL_KNOWLEDGE_DIR = str(SRC_ROOT / "data" / "travel_knowledge")
MOCK_DATA_DIR = str(SRC_ROOT / "data" / "mock_data")

# RAG embedding configuration.
# EMBEDDING_PROVIDER=chroma uses Chroma's local embedding function.
# EMBEDDING_PROVIDER=openai uses an OpenAI-compatible embeddings API.
EMBEDDING_PROVIDER = (_get_env("EMBEDDING_PROVIDER", "chroma") or "chroma").lower()
EMBEDDING_MODEL = _get_env("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_BASE_URL = _get_env("EMBEDDING_BASE_URL", DEEPSEEK_BASE_URL)
EMBEDDING_API_KEY = _get_env("EMBEDDING_API_KEY") or DEEPSEEK_API_KEY


def current_mode_message() -> str:
    if MOCK_MODE:
        return "Mock 模式：未检测到 API Key 或 MOCK_MODE=true"
    return "真实 LLM 模式：已检测到 DEEPSEEK_API_KEY"


def embedding_mode_message() -> str:
    if EMBEDDING_PROVIDER == "openai":
        if EMBEDDING_API_KEY:
            return f"Embedding：OpenAI 兼容 API（{EMBEDDING_MODEL}）"
        return "Embedding：OpenAI 兼容 API 未配置 Key，将回退到关键词检索"
    if EMBEDDING_PROVIDER == "chroma":
        return "Embedding：Chroma 本地 embedding"
    return f"Embedding：{EMBEDDING_PROVIDER}"
