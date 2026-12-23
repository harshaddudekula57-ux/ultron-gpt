import httpx
from backend.config import load_config

async def call_llm(messages: list[dict], model: str | None = None, temperature: float = 0.85, override_keys: dict | None = None) -> str:
    cfg = load_config()
    if override_keys:
        if override_keys.get("openrouter_api_key"): cfg["openrouter_api_key"] = override_keys["openrouter_api_key"]
        if override_keys.get("groq_api_key"): cfg["groq_api_key"] = override_keys["groq_api_key"]
    or_key = (cfg.get("openrouter_api_key") or "").strip()
    groq_key = (cfg.get("groq_api_key") or "").strip()
    groq_model = cfg.get("groq_model", "llama-3.3-70b-versatile")
    primary = model or cfg.get("openrouter_model") or "cognitivecomputations/dolphin-mistral-24b-venice-edition"
    fallbacks = cfg.get("fallback_models") or ["cognitivecomputations/dolphin3.0-mistral-24b", "deepseek/deepseek-chat", "openai/gpt-4o-mini"]
    models_to_try = [primary] + [m for m in fallbacks if m != primary]
    errors = []

    if or_key:
        async with httpx.AsyncClient(timeout=120) as client:
            for m in models_to_try:
                try:
                    r = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {or_key}", "Content-Type": "application/json", "HTTP-Referer": "https://ultron-gpt.local", "X-Title": "ULTRON GPT"},
                        json={"model": m, "messages": messages, "temperature": temperature},
                    )
                    data = r.json()
                    if "choices" in data and data["choices"]:
                        content = data["choices"][0]["message"]["content"]
                        if content and content.strip(): return content
                    errors.append(f"{m}: {data}")
                except Exception as e:
                    errors.append(f"{m}: {e}")

    if groq_key:
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                    json={"model": groq_model, "messages": messages, "temperature": temperature},
                )
                data = r.json()
                if "choices" in data and data["choices"]: return data["choices"][0]["message"]["content"]
                errors.append(f"groq: {data}")
        except Exception as e:
            errors.append(f"groq: {e}")

    if not or_key and not groq_key:
        return "ERROR: No API key configured. Click the red 'API KEYS' button in the top bar to enter your OpenRouter or Groq key."
    return "LLM failed. Details: " + " | ".join(errors[:2])

async def test_connection(provider: str, key: str, model: str | None = None) -> dict:
    if not key or not key.strip(): return {"ok": False, "detail": "Key is empty"}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            if provider == "openrouter":
                r = await client.get("https://openrouter.ai/api/v1/models", headers={"Authorization": f"Bearer {key.strip()}"})
                return {"ok": r.status_code == 200, "detail": "OpenRouter key valid" if r.status_code == 200 else f"HTTP {r.status_code}: {r.text[:150]}"}
            elif provider == "groq":
                r = await client.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {key.strip()}"})
                return {"ok": r.status_code == 200, "detail": "Groq key valid" if r.status_code == 200 else f"HTTP {r.status_code}: {r.text[:150]}"}
            return {"ok": False, "detail": "Unknown provider"}
    except Exception as e:
        return {"ok": False, "detail": str(e)}
