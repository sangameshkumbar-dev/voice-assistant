import os
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client["myproject"]


def create_session_collection_name() -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = uuid.uuid4().hex[:4]
    return f"chat_{stamp}_{suffix}"


def save_message(
    collection_name: str,
    role: str,
    content: str,
    provider: str = "",
    model: str = "",
    voice: str = "",
) -> None:
    if not MONGO_URI or not collection_name:
        return
    now_local = datetime.now()
    doc = {
        "role": role,
        "content": content,
        "provider": provider,
        "model": model,
        "voice": voice,
        "time_str": now_local.strftime("%Y-%m-%d %H:%M:%S"),
        "timestamp": datetime.now(timezone.utc),
    }
    db[collection_name].insert_one(doc)


def list_session_collections() -> list[str]:
    if not MONGO_URI:
        return []
    names = [n for n in db.list_collection_names() if n.startswith("chat_")]
    return sorted(names, reverse=True)


def get_session_messages(collection_name: str) -> list[dict]:
    if not MONGO_URI or not collection_name:
        return []
    docs = db[collection_name].find().sort("timestamp", 1)
    messages = []
    for d in docs:
        t_str = d.get("time_str", "")
        short_time = t_str[-8:-3] if len(t_str) >= 8 else ""
        messages.append({
            "role": d.get("role", "user"),
            "content": d.get("content", ""),
            "time": short_time,
        })
    return messages


def delete_session_collection(collection_name: str) -> None:
    if not MONGO_URI or not collection_name:
        return
    db.drop_collection(collection_name)
