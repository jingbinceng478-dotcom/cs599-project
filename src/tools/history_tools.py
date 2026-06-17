from src.db.database import list_plan_records, save_plan_record


def save_trip_plan(user_id: str, plan: dict) -> dict:
    plan_id = save_plan_record(user_id, plan)
    return {"saved": True, "plan_id": plan_id}


def list_trip_history(user_id: str) -> dict:
    return {"user_id": user_id, "history": list_plan_records(user_id)}

