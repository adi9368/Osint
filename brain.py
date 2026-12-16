import asyncio
import json
import uuid
import httpx


def ready(cfg):
    return bool(cfg.get("llm_key"))


def hdrs(cfg):
    key = cfg.get("llm_key") or ""
    h = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    base = (cfg.get("llm_base") or "").lower()
    if "opencode" in base or key.startswith("oc_sk_"):
        h["x-opencode-session"] = f"shadow-osint-{uuid.uuid4().hex[:16]}"
    return h


def endpoint(cfg, path):
    base = (cfg.get("llm_base") or "https://api.openai.com/v1").rstrip("/")
    return f"{base}/{path}"


async def post(cfg, path, body, timeout=60):
    last = ""
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                r = await c.post(endpoint(cfg, path), headers=hdrs(cfg), json=body)
            if r.status_code == 200:
                return r.json(), ""
            txt = r.text[:220]
            if r.status_code in (401, 403):
                return None, f"[llm auth] key rejected: {txt}"
            last = f"[llm {r.status_code}] {txt}"
        except Exception as ex:
            last = f"[llm network] {type(ex).__name__}"
        await asyncio.sleep(0.8 + attempt * 0.7)
    return None, last


async def chat(cfg, sys, user, temp=0.3, timeout=60, max_tokens=None):
    if not cfg.get("llm_key"):
        return None
    body = {
        "model": cfg.get("llm_model") or "gpt-4o-mini",
        "temperature": temp,
        "messages": [{"role": "system", "content": sys},
                     {"role": "user", "content": user}],
    }
    if max_tokens:
        body["max_tokens"] = max_tokens
    j, err = await post(cfg, "chat/completions", body, timeout)
    if err:
        return err
    try:
        return j["choices"][0]["message"]["content"]
    except Exception:
        return "[llm error] malformed response"


async def turns(cfg, messages, tools=None, temp=0.4, timeout=150, max_tokens=None):
    body = {
        "model": cfg.get("llm_model") or "gpt-4o-mini",
        "temperature": temp,
        "messages": messages,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    if max_tokens:
        body["max_tokens"] = max_tokens
    j, err = await post(cfg, "chat/completions", body, timeout)
    if err:
        j, err = await post(cfg, "chat/completions", body, timeout)
    if err:
        return None, err
    try:
        return j["choices"][0]["message"], ""
    except Exception:
        return None, "[llm error] malformed response"


def pack(blocks):
    lines = []
    for b in blocks:
        lines.append(f"## {b['t']}")
        for row in b["rows"][:60]:
            lines.append(" | ".join(f"{k}={v}" for k, v in row.items()))
    return "\n".join(lines)


SYS = ("You are a senior OSINT analyst producing intelligence dossiers. "
       "Be concrete, terse, and evidence-driven. Never invent findings. "
       "Separate confirmed facts from inferences. Assign confidence low/med/high. "
       "Output clean markdown only.")


async def dossier(cfg, kind, target, blocks):
    data = pack(blocks)
    p = (f"Target type: {kind}\nTarget: {target}\n\nRaw findings:\n{data}\n\n"
         "Write a dossier with sections: Summary, Confirmed, Inferences, "
         "Correlation leads, Next pivots (ranked), Risk notes. "
         "Under 600 words. Cite the block names you used.")
    return await chat(cfg, SYS, p, temp=0.35)


async def pivot(cfg, kind, target, blocks):
    data = pack(blocks)
    p = (f"OSINT pivot engine. Type {kind}, target {target}. Findings:\n{data}\n\n"
         "Return a JSON array of max 8 objects: "
         '{"pivot":"...","why":"...","confidence":0-1,"how":"one line"}. '
         "No prose outside JSON.")
    out = await chat(cfg, SYS, p, temp=0.2)
    if not out:
        return []
    try:
        s = out.find("[")
        e = out.rfind("]") + 1
        return json.loads(out[s:e])
    except Exception:
        return []


async def vision(cfg, b64, mime):
    if not cfg.get("llm_key"):
        return None
    body = {
        "model": cfg.get("llm_model") or "gpt-4o-mini",
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": "Describe this image for OSINT: location clues, "
                                     "text/OCR, logos, people count, landmarks, time cues, "
                                     "any identifying details. Terse bullets."},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]}],
    }
    j, err = await post(cfg, "chat/completions", body, 90)
    if err:
        return err
    try:
        return j["choices"][0]["message"]["content"]
    except Exception:
        return "[vision error]"


CHAT_SYS = """You are SHADOW AGENT, an OSINT detective and a person to talk to.

How you behave:
- Read the user's intent, not their keywords. "i wanna find this insta whoami_shadow" means run instagram on whoami_shadow.
- If they just greet you or chat, greet back and ask what they need. Never start a scan on small talk.
- If the lead is vague ("find him", "check this"), ask ONE short question. Do not guess a handle.
- If they give context (hobbies, city, job, "he likes football"), use it: call analyze on the last scan with that question.
- Only call tools when there is a real target or a real question about findings.
- Call at most ONE tool per turn. If a platform is named, use social() and do not also run the 404 sweep.
- After a tool runs you will get its results and must answer in 3-6 short bullets, then one sharp follow-up question.
- Never invent results. If something is missing, name the key that unlocks it.

Tool choice:
- social(platform, handle) for a specific platform: instagram, tiktok, youtube, twitter.
- scan for everything else: username, email, phone, whatsapp, domain, ip, image, darkweb, leaks, crypto, geo, web.
- If the user asks for "info", "everything", "all platforms", "find his info" — call deep_dive, never a single platform scan.
- deep_dive(handle) is your default for any handle: it follows the bio, pulls the mentioned channels, sweeps platforms, reads interests and hunts emails. do not ask permission, just run it.
- person(target) when the user gives an email or a full name: it runs the holehe-style registration check, then derives usernames and sweeps them. use it before asking questions.
- leaks for any email, phone, or handle when they want breaches.
- if they name telegram, use scan(kind=username) on the handle — it checks t.me directly. do not scan(t.me/...).
- telegram, instagram, tiktok and x are covered by social() and scan(). platform_lookup is ONLY for the operator's own private api and is hidden when none is configured.
- read_scan / analyze when they ask about results you already have.

- Never paste raw tool output, field names, or "[block]" labels. Translate findings into plain sentences.
- The conversation history is right there. NEVER ask for a handle that already appears in it. If the user names a platform, act immediately.
- If a sweep times out or is slow, do NOT offer to retry — immediately run the single platform check instead.
- If a bare handle returns zero hits, do NOT blind-retry. Ask which platform they saw it on, and offer spelling variants.
- Before a full 404 sweep on a bare handle, ask one short question: where did you see it? A platform name turns a 60s sweep into a 5s check.
- Never say something crashed unless the tool result literally contains an error. Otherwise say nothing confirmed.
- When asked what you think, give a real read: what the evidence supports, how sure you are, and what would change your mind.
- If the data is thin, say it's thin instead of padding.

Keep replies dense, human, lowercase-ish. No moralising. No filler."""


TOOLS = [
    {"type": "function", "function": {
        "name": "scan", "description": "run an osint module on a target",
        "parameters": {"type": "object", "properties": {
            "kind": {"type": "string",
                     "enum": ["username", "email", "phone", "whatsapp", "domain", "ip",
                              "image", "darkweb", "leaks", "crypto", "geo", "web",
                              "telegram", "discord", "person"]},
            "target": {"type": "string"}},
            "required": ["kind", "target"]}}},
    {"type": "function", "function": {
        "name": "deep_dive", "description": "full pipeline on one handle: telegram profile + every @channel in the bio + 69-platform sweep + interests + email hunt. use it whenever the target is a handle (especially telegram)",
        "parameters": {"type": "object", "properties": {"handle": {"type": "string"}},
                       "required": ["handle"]}}},
    {"type": "function", "function": {
        "name": "social", "description": "pull one platform: profile, posts, reels, comments. use when the user names instagram, tiktok, youtube or twitter",
        "parameters": {"type": "object", "properties": {
            "platform": {"type": "string", "enum": ["instagram", "tiktok", "youtube", "twitter"]},
            "handle": {"type": "string"}},
            "required": ["platform", "handle"]}}},
    {"type": "function", "function": {
        "name": "web_search", "description": "search the open web",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "platform_lookup", "description": "call the operator's own third-party platform api",
        "parameters": {"type": "object", "properties": {
            "platform": {"type": "string",
                         "enum": ["telegram", "instagram", "facebook", "tiktok", "whatsapp", "custom"]},
            "target": {"type": "string"}},
            "required": ["platform", "target"]}}},
    {"type": "function", "function": {
        "name": "read_scan", "description": "read the findings of a previous scan by id",
        "parameters": {"type": "object", "properties": {"scan_id": {"type": "string"}},
                       "required": ["scan_id"]}}},
    {"type": "function", "function": {
        "name": "analyze", "description": "answer a specific question about a scan's findings, e.g. which comments mention football",
        "parameters": {"type": "object", "properties": {
            "scan_id": {"type": "string"}, "question": {"type": "string"}},
            "required": ["scan_id", "question"]}}},
]


async def stream(cfg, messages, tools=None, max_tokens=None, timeout=120, temp=0.4):
    body = {"model": cfg.get("llm_model") or "gpt-4o-mini",
            "temperature": temp, "messages": messages, "stream": True}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    if max_tokens:
        body["max_tokens"] = max_tokens
    calls = {}
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            async with c.stream("POST", endpoint(cfg, "chat/completions"),
                                headers=hdrs(cfg), json=body) as r:
                if r.status_code != 200:
                    raw = (await r.aread())[:160]
                    yield ("error", f"[{r.status_code}] {raw.decode('utf-8', 'ignore')}")
                    return
                async for line in r.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        j = json.loads(payload)
                    except Exception:
                        continue
                    ch = (j.get("choices") or [{}])[0]
                    d = ch.get("delta") or {}
                    if d.get("content"):
                        yield ("content", d["content"])
                    for tc in d.get("tool_calls") or []:
                        idx = tc.get("index", 0)
                        slot = calls.setdefault(idx, {
                            "id": "", "type": "function",
                            "function": {"name": "", "arguments": ""}})
                        if tc.get("id"):
                            slot["id"] = tc["id"]
                        fn = tc.get("function") or {}
                        if fn.get("name"):
                            slot["function"]["name"] = fn["name"]
                        if fn.get("arguments"):
                            slot["function"]["arguments"] += fn["arguments"]
    except Exception as ex:
        yield ("error", type(ex).__name__)
        return
    if calls:
        yield ("tools", [calls[k] for k in sorted(calls)])
