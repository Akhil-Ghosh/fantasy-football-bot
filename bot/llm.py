"""OpenRouter chat client. Luna = fast/draft, Sol = heavy decisions. Optional web search plugin."""
import json, os, time
from pathlib import Path
import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

FAST = "openai/gpt-5.6-luna"
HEAVY = "openai/gpt-5.6-sol"
REPLY = "google/gemini-4-argon"
URL = "https://openrouter.ai/api/v1/chat/completions"
LOG = ROOT / "logs" / "llm.jsonl"


class StructuredResponseError(RuntimeError):
    """No complete JSON object was returned. Never turn this into a roster decision."""


def parse_json_object(text):
    if not isinstance(text, str) or not text.strip():
        raise StructuredResponseError('Model returned an empty structured response')
    text = text.strip()
    if text.startswith('```'):
        lines = text.splitlines()
        if len(lines) < 3 or lines[-1].strip() != '```':
            raise StructuredResponseError('Model returned an incomplete JSON code block')
        text = '\n'.join(lines[1:-1])
    try:
        value = json.loads(text)
    except json.JSONDecodeError as ex:
        raise StructuredResponseError(f'Model returned incomplete or malformed JSON: {ex.msg}') from ex
    if not isinstance(value, dict):
        raise StructuredResponseError('Model structured response must be a JSON object')
    return value


def chat(messages, model=FAST, web=False, json_mode=False, temperature=0.3, max_tokens=1500, timeout=60, retries=2):
    """Return assistant text. Logs every call to logs/llm.jsonl."""
    body = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if web:
        body["plugins"] = [{"id": "web", "max_results": 5}]
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
               "HTTP-Referer": "https://github.com/ohmyghosh/autobots", "X-Title": "AUTOBOTS fantasy bot"}
    last = None
    for attempt in range(retries + 1):
        t0 = time.time()
        try:
            r = httpx.post(URL, json=body, headers=headers, timeout=timeout)
            r.raise_for_status()
            d = r.json()
            choice = d['choices'][0]
            text = choice['message'].get('content')
            finish = choice.get('finish_reason')
            LOG.parent.mkdir(exist_ok=True)
            with open(LOG, "a") as f:
                f.write(json.dumps({"t": time.time(), "model": model, "ms": int((time.time() - t0) * 1000), "usage": d.get("usage"),
                                    "prompt_tail": messages[-1]["content"][-400:], "response": text[:2000] if isinstance(text,str) else text,
                                    "finish_reason": finish, "max_tokens": body['max_tokens'], "attempt": attempt+1}) + "\n")
            if json_mode:
                if finish == 'length':
                    raise StructuredResponseError('Model JSON output truncated by token limit')
                parse_json_object(text)
            elif not isinstance(text, str) or not text.strip():
                raise RuntimeError('Model returned no response text')
            return text
        except Exception as ex:  # noqa
            last = ex
            if isinstance(ex, StructuredResponseError):
                body['max_tokens'] = min(12000, max(4000, body['max_tokens'] * 2))
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"LLM call failed: {last}")


def chat_json(messages, **kw):
    return parse_json_object(chat(messages, json_mode=True, **kw))


if __name__ == "__main__":
    print(chat([{"role": "user", "content": "Reply with the single word OK."}], max_tokens=5))
    print(chat_json([{"role": "user", "content": "Return JSON {\"ok\": true}"}], max_tokens=20))
