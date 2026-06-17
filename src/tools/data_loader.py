import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=16)
def load_json(base_dir: str, filename: str):
    path = Path(base_dir) / filename
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)

