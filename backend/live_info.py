import asyncio
from datetime import datetime
try: from duckduckgo_search import DDGS
except Exception: DDGS = None

async def search_live(query: str, max_results: int = 3) -> str:
    if DDGS is None: return ""
    try:
        def _run():
            res = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    res.append(f"- {r.get('title','')}: {r.get('body','')} ({r.get('href','')})")
            return "\n".join(res)
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _run)
    except Exception as e:
        return f"(Live search unavailable: {e})"

def current_date_str() -> str:
    return datetime.now().strftime("%A, %B %d, %Y")
