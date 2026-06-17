from pathlib import Path

from src import config
from src.agent.graph import run_agent


def test_agent_complete_flow(tmp_path: Path):
    config.MOCK_MODE = True
    config.DATABASE_PATH = str(tmp_path / "agent.db")
    result = run_agent("我从成都出发，想两天去重庆吃美食看夜景，预算1000元，和朋友一起，节奏适中。", "agent_tester")
    assert result["preferences"]["departure"] == "成都"
    assert result["draft_plan"]["destination"] == "重庆"
    assert result["budget_result"]["estimated_total"] > 0
    assert result["route_result"]["fallback_used"] is False
    assert "RAG 来源" in result["final_answer"]
    assert len(result["logs"]) >= 8

