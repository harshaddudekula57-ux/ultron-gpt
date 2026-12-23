import json
from datetime import datetime
from pathlib import Path
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MEMORY_FILE = DATA_DIR / "memory.json"
DATA_DIR.mkdir(exist_ok=True)

def _load():
    if not MEMORY_FILE.is_file(): return {"topics": [], "history": []}
    try: return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except Exception: return {"topics": [], "history": []}

def _save(data):
    MEMORY_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def record_interaction(question: str, reply: str):
    data = _load()
    data["history"].append({"time": datetime.now().isoformat(timespec="seconds"), "q": question[:300], "a": reply[:500]})
    data["history"] = data["history"][-100:]
    topic = question.strip()[:80]; found = False
    for t in data["topics"]:
        if t["text"] == topic:
            t["count"] += 1; t["last"] = datetime.now().isoformat(timespec="seconds"); found = True; break
    if not found and topic: data["topics"].append({"text": topic, "count": 1, "last": datetime.now().isoformat(timespec="seconds")})
    data["topics"] = data["topics"][-200:]
    _save(data)

def get_memory_context() -> str:
    data = _load()
    if not data["topics"]: return ""
    return "\n".join(["User previously studied:"] + [f"- {t['text']} (x{t['count']})" for t in data["topics"][-20:]])

def get_topics() -> list:
    return _load().get("topics", [])
