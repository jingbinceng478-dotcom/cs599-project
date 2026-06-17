from pathlib import Path

from src import config
from src.tools.history_tools import list_trip_history, save_trip_plan


def test_save_and_list_history(tmp_path: Path):
    config.DATABASE_PATH = str(tmp_path / "app.db")
    plan = {"title": "测试方案", "departure": "武汉", "destination": "长沙", "days": 2, "budget": 800}
    saved = save_trip_plan("tester", plan)
    history = list_trip_history("tester")
    assert saved["saved"] is True
    assert len(history["history"]) == 1
    assert history["history"][0]["destination"] == "长沙"

