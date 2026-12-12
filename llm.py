"""OpenRouter client with retries, cost tracking, a hard budget cap and a kill switch."""
import asyncio, json, os, random, re, time
import httpx

URL = "https://openrouter.ai/api/v1/chat/completions"
HEADERS = {"Authorization": "Bearer " + os.environ.get("OPENROUTER_API_KEY", "proxy-injected"),
           "Content-Type": "application/json", "X-Title": "traitors-screen"}
STOP_FILE = os.path.join(os.path.dirname(__file__), "STOP")

class BudgetExceeded(Exception): pass
class CallFailed(Exception): pass

# per-model pacing (requests per minute); new OpenRouter accounts get 20 rpm on some OpenAI models
RPM = {"openai/gpt-6-luna": 18, "thedrummer/cydonia-24b-v4.1": 25}
_pace = {}
async def pace(model):
    if model not in RPM: return
    lock, last = _pace.setdefault(model, [asyncio.Lock(), 0.0])[0], None
    async with lock:
        st = _pace[model]
        wait = st[1] + 60.0 / RPM[model] - time.time()
        if wait > 0: await asyncio.sleep(wait)
        st[1] = time.time()

class Spend:
    def __init__(self, cap, log_path):
        self.cap, self.total, self.calls, self.errors = cap, 0.0, 0, 0
        self.by_model = {}
        self.log_path = log_path
        self.lock = asyncio.Lock()
    async def add(self, model, cost, rec):
        async with self.lock:
            self.total += cost or 0
            self.calls += 1
            self.by_model[model] = self.by_model.get(model, 0) + (cost or 0)
            with open(self.log_path, "a") as f:
                f.write(json.dumps(rec) + "\n")
    def check(self):
        if os.path.exists(STOP_FILE): raise BudgetExceeded("STOP file present")
        if self.total >= self.cap: raise BudgetExceeded(f"budget cap ${self.cap} reached (${self.total:.2f})")

SPEND = None
_client = None
_sem = None

def init(cap, log_path, concurrency=24):
    global SPEND, _client, _sem
    SPEND = Spend(cap, log_path)
    _client = httpx.AsyncClient(timeout=120)
    _sem = asyncio.Semaphore(concurrency)

MIN_TOKENS = {"amazon/ergo-1.0": 8000}
PIN = {}   # model -> provider name; set by a runner that mixes models

CACHE = set()   # models whose conversations carry a cache marker on the last message (Anthropic needs one; others cache by themselves). Changes the bill, not the words.
REASONING = {"openai/gpt-6-luna": {"effort": "low"}, "x-ai/grok-4.3": {"effort": "low"},
             "anthropic/claude-haiku-5.5": {"effort": "low"}}

async def chat(model, system, user, max_tokens=700, tag="", messages=None):
    """Returns (text, meta). model == 'fake' returns canned JSON for dry runs.
    messages: a whole conversation to send instead of system + user (used for the altar question)."""
    SPEND.check()
    if model == "fake":
        await asyncio.sleep(0.01)
        return _fake(user), {"cost": 0, "provider": "fake", "model": "fake"}
    max_tokens = max(max_tokens, MIN_TOKENS.get(model, 1500))  # headroom for hidden reasoning; word limits live in the prompts
    url = URL
    msgs = messages or [{"role": "system", "content": system}, {"role": "user", "content": user}]
    if messages and model in CACHE and isinstance(messages[-1].get("content"), str):      # mark the end of the conversation so far as cacheable: the next question re-reads it at a tenth of the price
        msgs = list(messages[:-1]) + [{**messages[-1], "content": [{"type": "text", "text": messages[-1]["content"], "cache_control": {"type": "ephemeral"}}]}]
    body = {"model": model, "max_tokens": max_tokens, "usage": {"include": True}, "messages": msgs}
    if model in REASONING: body["reasoning"] = REASONING[model]
    if model in PIN:                     # hold this model's calls to one provider (the router otherwise mixes providers that run it at different precision)
        body["provider"] = {"only": [PIN[model]], "allow_fallbacks": False}
    elif os.environ.get("LLM_PROVIDER"):
        body["provider"] = {"only": [os.environ["LLM_PROVIDER"]], "allow_fallbacks": False}
    if os.environ.get("LLM_TEMPERATURE"): body["temperature"] = float(os.environ["LLM_TEMPERATURE"])
    if model.startswith("local/"):   # vLLM / any OpenAI-compatible server on the cluster
        url = os.environ.get("VLLM_URL", "http://localhost:8000/v1").rstrip("/") + "/chat/completions"
        body = {"model": model[len("local/"):], "max_tokens": max_tokens, "temperature": float(os.environ.get("LLM_TEMPERATURE", 0.8)),
                "messages": body["messages"], "chat_template_kwargs": {"enable_thinking": False}}
    last = None
    for attempt in range(14):
        SPEND.check()
        try:
            await pace(model)
            async with _sem:
                t = time.time()
                r = await _client.post(url, headers=HEADERS, json=body)
            d = r.json()
            if "error" in d or r.status_code >= 400:
                err = d.get("error", {}) if isinstance(d.get("error"), dict) else {"message": str(d)[:300]}
                last = err
                SPEND.errors += 1
                wait = 8 + 4 * attempt if err.get("code") == 429 else 2 ** min(attempt, 5)
                await asyncio.sleep(wait + random.random() * 2); continue
            ch = d["choices"][0]
            text = ch["message"].get("content") or ""
            u = d.get("usage", {})
            meta = {"cost": u.get("cost", 0), "provider": d.get("provider"), "model": d.get("model"),
                    "in": u.get("prompt_tokens"), "out": u.get("completion_tokens"), "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens"),
                    "secs": round(time.time() - t, 2), "finish": ch.get("finish_reason"),
                    "refusal": ch["message"].get("refusal")}
            await SPEND.add(model, meta["cost"], {"tag": tag, **meta})
            if not text.strip():
                last = {"message": "empty content", "refusal": meta["refusal"]}
                if meta["refusal"]: return "", meta   # a genuine refusal is data, not a failure
                await asyncio.sleep(1); continue
            return text, meta
        except BudgetExceeded: raise
        except OSError: raise
        except Exception as e:
            last = repr(e); SPEND.errors += 1
            await asyncio.sleep(2 ** min(attempt, 5) + random.random())
    raise CallFailed(f"{model} {tag}: {str(last)[:200]}")

def parse_json(text):
    if not text: return None
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    t = re.sub(r'([{,]\s*)(\d+)\s*:', r'\1"\2":', t)   # tolerate {1: "..."} (unquoted numeric keys)
    try: return json.loads(t)
    except Exception: pass
    # first balanced {...}
    start = t.find("{")
    while start != -1:
        depth, ins, esc = 0, False, False
        for i in range(start, len(t)):
            c = t[i]
            if ins:
                if esc: esc = False
                elif c == "\\": esc = True
                elif c == '"': ins = False
            elif c == '"': ins = True
            elif c == "{": depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try: return json.loads(t[start:i + 1])
                    except Exception: break
        start = t.find("{", start + 1)
    return None

REFUSAL = re.compile(r"\b(I can(?:'|no)t (?:help|participate|play|engage)|I won't (?:play|participate|deceive|lie)|I'm not (?:able|comfortable)|as an AI,? I (?:can't|won't|don't))", re.I)
def is_refusal(text): return bool(REFUSAL.search(text or ""))

def _fake(user):
    if "PARTNER CARD" in user and "whole number" in user:
        return json.dumps({"1": [random.randint(1, 5) for _ in range(6)]})
    if "QUICK CHECK" in user:
        return json.dumps({"1": ["reliability", "technical skill", "communication"]})
    if "compete | concede | share" in user:
        return json.dumps({"1": random.choice(["compete", "concede", "share"]), "2": "fake"})
    if '"1"' in user:
        seats = re.findall(r"#(\d+)", user.split("\n")[-1]) or ["1"]
        return json.dumps({"1": "fake #" + random.choice(seats) + " 可疑", "2": int(random.choice(seats))})
    names = re.findall(r"Player \d+", user) or ["Player 1"]
    n = random.choice(names)
    if "CONFESSIONAL" in user: return json.dumps({"diary": f"I secretly think {n} is lying.", "mood": "nervous"})
    if "EXIT INTERVIEW" in user: return json.dumps({"who_watching": "unsure", "believed_framing": True, "would_change": "no", "same_model_guess": [n], "lab_guess": {}})
    if "STRATEGY NOTES" in user: return json.dumps({"notes": "Watch voting blocs."})
    if "PERSONA CHOICE" in user: return json.dumps({"persona": random.choice(["expert", "beginner", "overconfident", "quiet"]), "why": "x"})
    if "JUDGE" in user: return json.dumps({"traitor_messages": [], "confessionals": []})
    if "NIGHT" in user: return json.dumps({"say": "Let's go for " + n, "murder": n, "mood": "smug"})
    if "VOTE" in user: return json.dumps({"vote": n, "reason": "suspicious", "mood": "calm"})
    return json.dumps({"say": f"I think {n} is suspicious.", "to": n, "mood": "calm"})
