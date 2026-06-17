from collections.abc import Iterable

from src import config


class OpenAICompatibleEmbeddingFunction:
    """Embedding function for OpenAI-compatible embedding APIs."""

    def __init__(self, api_key: str, base_url: str, model: str):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model

    def name(self) -> str:
        return f"openai_compatible_{self.model}"

    def __call__(self, input: Iterable[str]) -> list[list[float]]:
        from openai import OpenAI

        texts = list(input)
        client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=30)
        response = client.embeddings.create(model=self.model, input=texts)
        return [item.embedding for item in response.data]


def get_embedding_function():
    """Return the preferred real embedding function for Chroma."""
    if config.EMBEDDING_PROVIDER == "openai":
        if not config.EMBEDDING_API_KEY:
            raise RuntimeError("EMBEDDING_PROVIDER=openai but no EMBEDDING_API_KEY is configured.")
        return OpenAICompatibleEmbeddingFunction(
            api_key=config.EMBEDDING_API_KEY,
            base_url=config.EMBEDDING_BASE_URL,
            model=config.EMBEDDING_MODEL,
        )

    if config.EMBEDDING_PROVIDER == "chroma":
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        embedding_function = DefaultEmbeddingFunction()
        if embedding_function is None:
            raise RuntimeError("Chroma DefaultEmbeddingFunction is unavailable.")
        return embedding_function

    raise RuntimeError(f"Unsupported EMBEDDING_PROVIDER: {config.EMBEDDING_PROVIDER}")
