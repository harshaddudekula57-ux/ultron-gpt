import json, os
from pathlib import Path
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)
CONFIG_FILE = DATA_DIR / "config.json"
HISTORY_FILE = DATA_DIR / "history.json"

DEFAULT_CONFIG = {
    "openrouter_api_key": os.environ.get("OPENROUTER_API_KEY", ""),
    "groq_api_key": os.environ.get("GROQ_API_KEY", ""),
    "openrouter_model": "cognitivecomputations/dolphin-mistral-24b-venice-edition",
    "fallback_models": ["cognitivecomputations/dolphin3.0-mistral-24b", "deepseek/deepseek-chat", "openai/gpt-4o-mini"],
    "groq_model": "llama-3.3-70b-versatile"
}

def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_FILE.is_file():
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict): cfg.update(saved)
        except Exception: pass
    return cfg

def save_config(data: dict) -> dict:
    cfg = load_config()
    for k in ("openrouter_api_key", "groq_api_key", "openrouter_model", "groq_model"):
        if k in data and data[k] is not None: cfg[k] = str(data[k]).strip()
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return cfg

def load_history() -> list:
    if not HISTORY_FILE.is_file(): return []
    try:
        d = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except Exception: return []

def save_history(items: list) -> None:
    HISTORY_FILE.write_text(json.dumps(items[-100:], indent=2, ensure_ascii=False), encoding="utf-8")
