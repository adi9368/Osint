import asyncio
import json
import os
import re
import signal
import os
import time
import uuid

import uvicorn
from fastapi import FastAPI, Request, Response, HTTPException, UploadFile, File
import httpx
from fastapi.responses import FileResponse, PlainTextResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

import core
import collectors
import graph
import frontier
import plugins
import brain
import report

BASE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(BASE, "web")
JOBS = {}
FAILED = {}

core.boot()

app = FastAPI(title="SHADOW OSINT", docs_url=None, redoc_url=None)

ERR = []


def log_err(where, ex):
    import traceback
    ERR.append({"where": where, "err": f"{type(ex).__name__}: {ex}"[:300],
                "tb": traceback.format_exc()[-900:], "ts": time.time()})
    del ERR[:-40]


@app.exception_handler(Exception)
async def on_err(req: Request, ex: Exception):
    log_err(str(req.url.path), ex)
    return JSONResponse({"detail": "server error", "build": core.BUILD}, status_code=500)


@app.get("/api/logs")
async def logs(req: Request):
    need(req)
    return {"build": core.BUILD, "ver": core.VER, "errors": ERR[-15:],
            "jobs": [{"id": j["id"], "kind": j["kind"], "status": j["status"],
                      "pct": j["pct"], "note": j.get("note")} for j in JOBS.values()][-10:]}


@app.get("/api/build")
async def build():
    return {"ver": core.VER, "build": core.BUILD}


class Stamp:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)

        async def snd(msg):
            if msg["type"] == "http.response.start":
                drop = (b"x-powered-by", b"server", b"cache-control", b"pragma", b"x-shadow")
                hdrs = [(k, v) for k, v in msg.get("headers", []) if k.lower() not in drop]
                hdrs += [
                    (b"x-powered-by", b"SHADOW VORTEX / @officiall_Blackhat"),
                    (b"x-shadow", b"officiall_Blackhat"),
                    (b"server", b"shadow-osint"),
                    (b"cache-control", b"no-store, no-cache, must-revalidate, max-age=0"),
                    (b"pragma", b"no-cache"),
                    (b"x-accel-buffering", b"no"),
                ]
                msg["headers"] = hdrs
            await send(msg)

        await self.app(scope, receive, snd)


app.add_middleware(Stamp)


@app.on_event("startup")
async def _bg_loop():
    async def loop():
        while True:
            try:
                await frontier.watch_tick(core.cfg())
            except Exception:
                pass
            await asyncio.sleep(900)
    asyncio.create_task(loop())


def authed(req):
    return core.live_sess(req.cookies.get("sid"))


def need(req):
    if not authed(req):
        raise HTTPException(401, "locked")


class State:
    def __init__(self, jid):
        self.jid = jid

    async def note(self, t):
        j = JOBS.get(self.jid)
        if j:
            j["log"].append(t)
            if len(j["log"]) > 60:
                j["log"] = j["log"][-60:]
            j["note"] = t

    async def pct(self, v):
        j = JOBS.get(self.jid)
        if j:
            j["pct"] = max(j["pct"], min(int(v), 99))


SCANNERS = {
    "nuclear": collectors.scan_nuclear,
    "username": collectors.scan_username,
    "email": collectors.scan_email,
    "ip": collectors.scan_ip,
    "domain": collectors.scan_domain,
    "image": collectors.scan_image,
    "darkweb": collectors.scan_darkweb,
    "social": collectors.scan_social,
    "phone": collectors.scan_phone,
    "crypto": collectors.scan_crypto,
    "geo": collectors.scan_geo,
    "leaks": collectors.scan_leaks,
    "web": collectors.scan_web,
    "discord": collectors.scan_discord,
    "whatsapp": collectors.scan_whatsapp,
    "telegram": collectors.scan_telegram,
    "person": collectors.scan_person,
    "deep_dive": collectors.deep_dive,
    "auto_recon": collectors.scan_auto,
    "platform_check": collectors.scan_platform_check,
    "platform": collectors.scan_platform,
    "agent": collectors.scan_agent,
}


async def bounded_run(jid, kind, target, fast=False):
    try:
        await asyncio.wait_for(run_job(jid, kind, target, fast), 240)
    except Exception as ex:
        j = JOBS.get(jid)
        if j and j.get("status") == "run":
            j["status"] = "fail"
            j["pct"] = 100
            j["note"] = f"stopped: {type(ex).__name__}"
            j["error"] = "exceeded time budget"
            try:
                save(jid, kind, target, "fail", {"error": "time budget"})
            except Exception:
                pass


async def run_job(jid, kind, target, fast=False):
    j = JOBS[jid]
    st = State(jid)
    try:
        cfg = core.cfg()
        await st.note(f"booting {kind} sweep on {target}")
        fn = SCANNERS[kind]
        if kind == "username":
            res = await asyncio.wait_for(
                collectors.scan_username(target, cfg, st, fast=fast), 300)
        else:
            res = await asyncio.wait_for(fn(target, cfg, st), 300)
        j["data"]["blocks"] = rank_blocks(res.get("blocks", []))
        try:
            pats = collectors.patterns(j["data"]["blocks"], kind, target)
            if pats:
                j["data"]["blocks"].insert(0, {"t": "patterns", "rows": pats,
                                               "note": "deterministic · no ai"})
        except Exception:
            pass
        j["data"]["summary"] = summarize(j["data"]["blocks"])
        try:
            for b in j["data"]["blocks"]:
                if "profile meta" in (b.get("t") or "").lower():
                    core.save_findings(jid, kind, target, b.get("rows") or [])
                    j["data"]["profile_meta"] = len(b.get("rows") or [])
        except Exception:
            pass
        miss = []
        if not cfg.get("llm_key"):
            miss.append("AI key — agent planning, dossiers, patterns commentary")
        if kind in ("username", "social") and not cfg.get("apify_key"):
            miss.append("Apify — tiktok / instagram posts and comments")
        if kind in ("username", "social") and not cfg.get("yt_key"):
            miss.append("YouTube Data API — videos and top comments")
        if kind in ("email", "phone", "leaks") and not (cfg.get("leakcheck_key") or cfg.get("dehashed_key") or cfg.get("leakosint_key")):
            miss.append("LeakCheck / DeHashed / LeakOSINT — real breach records")
        if kind in ("ip",) and not cfg.get("shodan_key"):
            miss.append("Shodan — ports, services, vulns")
        if kind in ("image",) and not cfg.get("serpapi_key"):
            miss.append("SerpAPI — google lens thumbnail matches")
        if kind in ("phone", "whatsapp") and not cfg.get("numverify_key"):
            miss.append("Numverify — carrier and line type")
        j["data"]["missing"] = miss[:4]
        meta = {k: v for k, v in res.items() if k != "blocks"}
        if meta:
            j["data"]["meta"] = meta
        await st.pct(92)
        rows_total = 0
        for b in j["data"]["blocks"]:
            t = (b.get("t") or "").lower()
            if any(x in t for x in ("blocked", "unreachable", "dorks", "stats", "patterns")):
                continue
            rows_total += len(b.get("rows") or [])
        if rows_total < 8:
            j["data"]["llm"] = det_dossier(kind, target, j["data"]["blocks"])
            j["data"]["pivots"] = []
            j["data"]["pivots_done"] = True
        elif rows_total < 3:
            j["data"]["llm"] = "skipped — nothing solid to write up"
        elif brain.ready(cfg):
            await st.note("llm synthesizing dossier")
            j["data"]["llm_model"] = cfg.get("llm_model") or "?"
            try:
                ds, pv = await asyncio.gather(
                    asyncio.wait_for(brain.dossier(cfg, kind, target, j["data"]["blocks"]), 22),
                    asyncio.wait_for(brain.pivot(cfg, kind, target, j["data"]["blocks"]), 22),
                    return_exceptions=True)
                if isinstance(ds, Exception):
                    raise ds
                j["data"]["llm"] = ds
                j["data"]["pivots"] = [] if isinstance(pv, Exception) else pv
                j["data"]["pivots_done"] = True
            except Exception as ex:
                tag = type(ex).__name__
                j["data"]["llm"] = (det_dossier(kind, target, j["data"]["blocks"]) +
                                    f"\n\n_model unavailable ({tag}) — written locally from the evidence._")
            await st.pct(96)
            if not j["data"].get("pivots_done") and "_model unavailable" not in str(j["data"].get("llm", "")):
                await st.note("llm ranking pivots")
                try:
                    j["data"]["pivots"] = await asyncio.wait_for(
                        brain.pivot(cfg, kind, target, j["data"]["blocks"]), 30)
                except Exception:
                    j["data"]["pivots"] = []
        j["status"] = "done"
        j["pct"] = 100
        j["note"] = "done"
        await st.note("graph ingest")
        try:
            added = graph.ingest(jid, kind, target, j["data"]["blocks"],
                                 j.get("case_id"))
            j["data"]["graph"] = added
        except Exception:
            pass
        await st.note("sweep complete")
        save(jid, kind, target, "done", j["data"])
    except Exception as ex:
        log_err(f"job:{kind}", ex)
        j["status"] = "fail"
        j["error"] = f"{type(ex).__name__}: {str(ex)[:300]}"
        j["pct"] = 100
        try:
            await st.note(f"sweep failed: {type(ex).__name__}: {str(ex)[:100]}")
        except Exception:
            pass
        try:
            save(jid, kind, target, "fail", {"error": j["error"]})
        except Exception:
            pass
    finally:
        if j.get("status") == "run":
            j["status"] = "fail"
            j["note"] = j.get("note") or "aborted"
            j["pct"] = 100


def save(jid, kind, target, status, data):
    c = core.db()
    c.execute("insert or replace into scans(id,kind,target,status,ts,data) values(?,?,?,?,?,?)",
              (jid, kind, target, status, time.time(), json.dumps(data, ensure_ascii=False)))
    c.commit()
    c.close()


@app.get("/api/boot")
async def boot(req: Request):
    return {
        "has_op": core.has_op(),
        "authed": authed(req),
        "cred": core.CRED,
        "shadow": core.SHADOW,
        "handle": core.HANDLE,
        "name": core.get_name() if core.has_op() else "",
        "ver": core.VER,
        "build": core.BUILD,
        "twofa": core.totp_enabled(),
    }


@app.post("/api/setup")
async def setup(req: Request, resp: Response):
    b = await req.json()
    name = (b.get("name") or "").strip()[:40] or "operator"
    core.set_name(name, seed=True)
    core.ensure_user(name, "admin")
    core.ensure_user(name)
    core.audit(name, "login", "")
    tok = core.new_sess()
    resp.set_cookie("sid", tok, httponly=True, samesite="lax", max_age=86400 * 14)
    return {"ok": True, "name": core.get_name(), "role": core.role_of(name)}


@app.post("/api/login")
async def login(req: Request, resp: Response):
    try:
        b = await req.json()
    except Exception:
        b = {}
    name = (b.get("name") or "").strip()[:40]
    if core.has_op() and core.totp_enabled():
        if not core.totp_ok(core.cfg().get("totp_secret"), b.get("code")):
            raise HTTPException(401, "2fa code required or wrong")
    name = b.get("name") or core.get_name()
    if name:
        core.set_name(name)
    core.ensure_user(name)
    core.audit(name, "login", "")
    tok = core.new_sess()
    resp.set_cookie("sid", tok, httponly=True, samesite="lax", max_age=86400 * 14)
    return {"ok": True, "name": core.get_name(), "role": core.role_of(name)}


@app.post("/api/recover/check")
async def rec_check(req: Request):
    b = await req.json()
    if not core.check_recovery(b.get("code") or ""):
        raise HTTPException(401, "wrong recovery code")
    return {"ok": True}


@app.post("/api/recover/reset")
async def rec_reset(req: Request, resp: Response):
    b = await req.json()
    if not core.check_recovery(b.get("code") or ""):
        raise HTTPException(401, "wrong recovery code")
    pw = (b.get("password") or "").strip()
    if len(pw) < 6:
        raise HTTPException(400, "password too short")
    rec = core.set_pw(pw)
    tok = core.new_sess()
    resp.set_cookie("sid", tok, httponly=True, samesite="lax", max_age=86400 * 14)
    return {"ok": True, "recovery": rec}


@app.post("/api/wipe")
async def wipe_all(req: Request, resp: Response):
    try:
        b = await req.json()
    except Exception:
        b = {}
    if (b.get("confirm") or "") != "WIPE":
        raise HTTPException(400, "type WIPE")
    host = req.client.host if req.client else ""
    local = host in ("127.0.0.1", "::1", "localhost")
    pw = (b.get("password") or "").strip()
    ok_pw = False
    if not (ok_pw or local):
        raise HTTPException(403, "wipe only from this machine")
    core.wipe()
    resp.delete_cookie("sid")
    return {"ok": True, "wiped": True}


@app.post("/api/recover/verify")
async def rec_verify(req: Request):
    try:
        b = await req.json()
    except Exception:
        b = {}
    if core.check_recovery(b.get("code") or ""):
        return {"ok": True}
    raise HTTPException(401, "wrong recovery code")


@app.post("/api/logout")
async def logout(req: Request, resp: Response):
    core.kill_sess(req.cookies.get("sid"))
    resp.delete_cookie("sid")
    return {"ok": True}


@app.get("/api/2fa/status")
async def tfa_status(req: Request):
    need(req)
    return {"enabled": core.totp_enabled()}


@app.post("/api/2fa/enable")
async def tfa_enable(req: Request):
    need(req)
    b = await req.json()
    cur = core.cfg()
    if cur.get("totp_secret") and not core.totp_ok(cur["totp_secret"], b.get("code")):
        raise HTTPException(401, "current code wrong")
    secret = core.totp_new()
    core.save_cfg({"totp_secret": secret})
    uri = (f"otpauth://totp/SHADOW%20OSINT:{core.get_name()}?secret={secret}"
           f"&issuer=SHADOW%20OSINT&digits=6&period=30")
    return {"ok": True, "secret": secret, "uri": uri}


@app.post("/api/2fa/disable")
async def tfa_disable(req: Request):
    need(req)
    b = await req.json()
    cur = core.cfg()
    if not core.totp_ok(cur.get("totp_secret"), b.get("code")):
        raise HTTPException(401, "code wrong")
    core.save_cfg({"totp_secret": ""})
    return {"ok": True}


@app.get("/api/settings")
async def get_settings(req: Request):
    need(req)
    return {"values": core.mask(core.cfg()), "schema": core.SCHEMA,
            "presets": core.PRESETS}


@app.post("/api/seed-defaults")
async def seed_defaults(req: Request):
    need(req)
    keys = core.seed_defaults()
    return {"ok": True, "set": keys}


@app.post("/api/settings")
async def set_settings(req: Request):
    need(req)
    b = await req.json()
    core.save_cfg({k: v for k, v in b.items() if v not in ("", None)})
    return {"ok": True, "saved": [k for k in b if k in core.KEYS]}


@app.post("/api/scan")
async def new_scan(req: Request, wait: int = 0):
    need(req)
    b = await req.json()
    kind = b.get("kind", "").strip()
    target = (b.get("target") or "").strip()
    fast = b.get("fast")
    if fast is None:
        fast = (kind == "username")
    if kind not in SCANNERS:
        raise HTTPException(400, "bad kind")
    if not target:
        raise HTTPException(400, "empty target")
    cid = (b.get("id") or "").strip()
    jid = cid if re.fullmatch(r"[a-z0-9_-]{6,32}", (cid or "").lower()) else uuid.uuid4().hex[:12]
    JOBS[jid] = {
        "id": jid, "kind": kind, "target": target, "status": "run",
        "pct": 2, "note": "starting", "log": [], "ts": time.time(), "data": {},
        "case_id": b.get("case_id"),
    }
    if wait:
        try:
            await asyncio.wait_for(run_job(jid, kind, target, bool(fast)), 250)
        except Exception as ex:
            j = JOBS.get(jid) or {}
            j["status"] = "fail"
            j["pct"] = 100
            j["note"] = f"stopped: {type(ex).__name__}"
        return {"id": jid, "status": JOBS[jid]["status"]}
    asyncio.create_task(bounded_run(jid, kind, target, bool(fast)))
    return {"id": jid}


@app.get("/api/scan/{jid}")
async def get_scan(jid: str, req: Request):
    need(req)
    if jid in JOBS:
        j = JOBS[jid]
        return {k: j[k] for k in ("id", "kind", "target", "status", "pct",
                                  "note", "log", "data", "ts") if k in j}
    c = core.db()
    r = c.execute("select * from scans where id=?", (jid,)).fetchone()
    c.close()
    if not r:
        raise HTTPException(404, "no scan")
    return {"id": r["id"], "kind": r["kind"], "target": r["target"],
            "status": r["status"], "pct": 100, "note": "archived",
            "log": [], "data": json.loads(r["data"]), "ts": r["ts"]}


@app.post("/api/scan/{jid}/retry-blocked")
async def retry_blocked(jid: str, req: Request):
    need(req)
    d = await get_scan(jid, req)
    target = d["target"]
    data = d["data"] or {}
    blocks = data.get("blocks") or []
    dead = next((b for b in blocks if "blocked" in (b.get("t") or "").lower()), None)
    if not dead or not dead.get("rows"):
        return {"ok": False, "reason": "nothing blocked"}
    sites = [r.get("site") for r in dead["rows"] if r.get("site")]
    st = collectors.Q if hasattr(collectors, "Q") else Quiet()

    class H:
        handle = target.lstrip("@")
    holder = H()
    st = holder
    try:
        res = await asyncio.wait_for(collectors.recheck_sites(sites, core.cfg(), st), 120)
    except Exception as ex:
        return {"ok": False, "reason": type(ex).__name__}

    yes = [{"site": k, "url": ""} for k, v in res.items() if v == "yes"]
    maybe = [{"site": k, "url": ""} for k, v in res.items() if v == "maybe"]
    still = [{"site": k, "note": v} for k, v in res.items() if v in ("err", "blk")]
    gone = [k for k, v in res.items() if v == "no"]

    for b in blocks:
        t = (b.get("t") or "").lower()
        if "accounts" in t and yes:
            b["rows"] = (b.get("rows") or []) + yes
            b["note"] = f"{len(b['rows'])} confirmed"
        elif "soft" in t and maybe:
            b["rows"] = (b.get("rows") or []) + maybe
            b["note"] = f"{len(b['rows'])} unverified"
    dead["rows"] = still
    dead["note"] = f"{len(still)} still blocked"
    data["retried"] = {"yes": len(yes), "maybe": len(maybe), "still": len(still), "gone": len(gone)}
    data["summary"] = summarize(blocks)
    save(jid, d["kind"], target, "done", data)
    return {"ok": True, **data["retried"]}


@app.get("/api/scans")
async def list_scans(req: Request):
    need(req)
    out = []
    for j in sorted(JOBS.values(), key=lambda x: -x["ts"]):
        out.append({"id": j["id"], "kind": j["kind"], "target": j["target"],
                    "status": j["status"], "ts": j["ts"]})
    c = core.db()
    for r in c.execute("select id,kind,target,status,ts from scans order by ts desc limit 200"):
        if r["id"] not in JOBS:
            out.append({"id": r["id"], "kind": r["kind"], "target": r["target"],
                        "status": r["status"], "ts": r["ts"]})
    c.close()
    out.sort(key=lambda x: -x["ts"])
    return out[:200]


@app.delete("/api/scan/{jid}")
async def del_scan(jid: str, req: Request):
    need(req)
    JOBS.pop(jid, None)
    c = core.db()
    c.execute("delete from scans where id=?", (jid,))
    c.commit()
    c.close()
    return {"ok": True}


@app.get("/api/scan/{jid}/export")
async def export(jid: str, req: Request, fmt: str = "md"):
    need(req)
    d = await get_scan(jid, req)
    scan = {"kind": d["kind"], "target": d["target"], "data": d["data"]}
    if fmt == "json":
        body = report.jdump(scan)
        mt = "application/json"
        name = f"shadow_{jid}.json"
    else:
        body = report.md(scan)
        mt = "text/markdown"
        name = f"shadow_{jid}.md"
    return PlainTextResponse(body, media_type=mt,
                             headers={"content-disposition": f'attachment; filename="{name}"'})


@app.post("/api/report/{jid}")
async def regen(jid: str, req: Request):
    need(req)
    d = await get_scan(jid, req)
    cfg = core.cfg()
    if not brain.ready(cfg):
        raise HTTPException(400, "no llm key")
    text = await brain.dossier(cfg, d["kind"], d["target"], d["data"].get("blocks", []))
    return {"llm": text}


@app.get("/api/stats")
async def stats(req: Request):
    need(req)
    c = core.db()
    rows = c.execute("select kind,status,ts from scans").fetchall()
    c.close()
    now = time.time()
    day = 86400
    days = {}
    by_kind = {}
    total = 0
    today = 0
    week = 0
    for r in rows:
        total += 1
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
        key = time.strftime("%Y-%m-%d", time.localtime(r["ts"]))
        days[key] = days.get(key, 0) + 1
        if now - r["ts"] < day:
            today += 1
        if now - r["ts"] < 7 * day:
            week += 1
    series = []
    for i in range(29, -1, -1):
        k = time.strftime("%Y-%m-%d", time.localtime(now - i * day))
        series.append({"d": k, "n": days.get(k, 0)})
    top = max([x["n"] for x in series] + [1])
    live = sum(1 for j in JOBS.values() if j["status"] == "run")
    findings = 0
    c2 = core.db()
    for r in c2.execute("select data from scans"):
        try:
            d = json.loads(r["data"] or "{}")
            for b in d.get("blocks", []):
                findings += len(b.get("rows") or [])
        except Exception:
            pass
    c2.close()
    c3 = core.cfg()
    api_status = [
        {"name": "llm", "ok": bool(c3.get("llm_key"))},
        {"name": "shodan", "ok": bool(c3.get("shodan_key"))},
        {"name": "apify", "ok": bool(c3.get("apify_key"))},
        {"name": "serpapi", "ok": bool(c3.get("serpapi_key"))},
        {"name": "hibp", "ok": bool(c3.get("hibp_key"))},
        {"name": "leakcheck", "ok": bool(c3.get("leakcheck_key"))},
        {"name": "vt", "ok": bool(c3.get("vt_key"))},
        {"name": "numverify", "ok": bool(c3.get("numverify_key"))},
    ]
    proxies = 1 if (c3.get("proxy_url") or c3.get("tor_proxy")) else 0
    return {"proxies": proxies, "api_status": api_status,
            "total": total, "today": today, "week": week, "by_kind": by_kind,
            "series30": series, "peak": top, "live": live, "findings": findings,
            "archived": len(rows)}


def rank_blocks(blocks):
    head = ("patterns", "accounts", "leak", "breach", "profile", "content", "comments", "matches")
    tail = ("dorks", "unreachable", "error", "soft")

    def score(b):
        t = b.get("t", "").lower()
        if any(x in t for x in tail):
            return 90
        for i, x in enumerate(head):
            if x in t:
                return i
        return 40
    return sorted(blocks, key=score)


def summarize(blocks):
    out = []
    for b in blocks:
        t = b.get("t", "").lower()
        rows = b.get("rows") or []
        if "accounts" in t:
            names = ", ".join(str(r.get("site", "")) for r in rows[:7])
            out.append({"k": "confirmed accounts", "v": f"{b.get('note','')}".strip() + (f" — {names}" if names else "")})
        elif "leak" in t and rows and "tor" not in t:
            out.append({"k": b["t"], "v": b.get("note") or f"{len(rows)} hits"})
        elif "breach" in t and rows:
            out.append({"k": "breach records", "v": b.get("note") or f"{len(rows)} hits"})
        elif "content" in t and rows:
            out.append({"k": "content", "v": b.get("note") or f"{len(rows)} items"})
        elif "comments" in t and rows:
            out.append({"k": "comments", "v": b.get("note") or f"{len(rows)} pulled"})
        elif "profile" in t and rows:
            out.append({"k": "profile", "v": b.get("note") or f"{len(rows)} fields"})
        elif any(x in t for x in ("number", "network", "place", "bitcoin", "ethereum", "channel", "crypto")) and rows:
            kv = ", ".join(f"{r.get('k')}={r.get('v')}" for r in rows[:4] if r.get("k"))
            out.append({"k": b["t"], "v": kv or (b.get("note") or f"{len(rows)} fields")})
        elif "matches" in t and rows:
            out.append({"k": b["t"], "v": b.get("note") or f"{len(rows)} matches"})
    return out[:8]


def clean_reply(t):
    if not t:
        return ""
    keep = []
    for line in str(t).split("\n"):
        if "DSML" in line or "\uff5c" in line:
            continue
        line = line.replace("\uff5c", "").strip()
        if line:
            keep.append(line)
    out = "\n".join(keep).strip()
    out = out.replace("tool_calls", "").replace("invoke name=", "")
    return out.strip()


def chat_hist(limit=24):
    c = core.db()
    rows = c.execute("select role,content from chat order by id desc limit ?", (limit,)).fetchall()
    c.close()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def chat_save(role, content):
    c = core.db()
    c.execute("insert into chat(role,content,ts) values(?,?,?)", (role, content, time.time()))
    c.commit()
    c.close()


class Quiet:
    async def note(self, *a):
        pass

    async def pct(self, *a):
        pass


LAST = {}


def quick_summary(scan_id):
    c = core.db()
    r = c.execute("select kind,target,data from scans where id=?", (scan_id,)).fetchone()
    c.close()
    if not r:
        return ""
    d = json.loads(r["data"] or "{}")
    blocks = d.get("blocks", [])
    name = str(r["target"])
    if ":" in name:
        name = name.split(":", 1)[1]
    lines = [f"here's what i actually got on {name}:"]

    def find(key):
        for b in blocks:
            if key in (b.get("t") or "").lower():
                return b
        return None

    acc = find("accounts")
    if acc and acc.get("rows"):
        sites = [str(x.get("site", "")) for x in acc["rows"]]
        lines.append("- confirmed: " + ", ".join(sites[:8]))
        for x in acc["rows"][:3]:
            if x.get("info"):
                lines.append(f"  · {x['site']}: {str(x['info'])[:120]}")
    soft = find("soft matches")
    if soft and soft.get("rows"):
        sites = [str(x.get("site", "")) for x in soft["rows"]]
        lines.append("- unverified (page exists, ownership not proven): " + ", ".join(sites[:6]))
    dead = find("unreachable")
    if dead and dead.get("rows"):
        sites = [str(x.get("site", "")) for x in dead["rows"]]
        lines.append("- blocked by the network: " + ", ".join(sites[:6]))
    reg = find("registered on")
    if reg and reg.get("rows"):
        lines.insert(0, "- registered on: " +
                     ", ".join(str(x.get("site")) for x in reg["rows"][:8]))

    tg = find("telegram")
    if tg and tg.get("rows"):
        det = {r.get("k"): r.get("v") for r in tg["rows"] if r.get("k")}
        if "handle" in det:
            bits = []
            if det.get("name"):
                bits.append("name=" + str(det["name"]))
            if det.get("bio"):
                bits.append("bio=" + str(det["bio"]))
            if det.get("members/subscribers"):
                bits.append("size=" + str(det["members/subscribers"]))
            lines.insert(0, "- telegram: " + det["handle"] + " exists" +
                         (" · " + " · ".join(bits) if bits else " · empty profile"))
        else:
            lines.append("- telegram: " + str(det.get("state") or det.get("v") or "nothing"))

    st = find("stats")
    if st and st.get("rows"):
        d = {r.get("k"): r.get("v") for r in st["rows"] if r.get("k")}
        lines.append(f"- sweep: checked {d.get('checked')}, confirmed {d.get('confirmed')}, "
                     f"unverified {d.get('unverified')}, blocked {d.get('blocked')} "
                     f"({d.get('mode')} mode)")

    pats = find("patterns")
    if pats and pats.get("rows"):
        for x in pats["rows"][:3]:
            lines.append(f"- read: {x.get('signal')} — {x.get('detail')}")
    leak = find("leak")
    if leak and leak.get("rows"):
        lines.append(f"- leaks: {leak.get('note') or str(len(leak['rows'])) + ' rows'}")
    if len(lines) == 1:
        lines.append("- nothing solid came back")

    n_conf = len(acc["rows"]) if acc and acc.get("rows") else 0
    n_soft = len(soft["rows"]) if soft and soft.get("rows") else 0
    if n_conf == 0 and n_soft == 0:
        take = "cold — nothing confirmed at all. either the handle is unused, or the network blocked everything."
    elif n_conf <= 2:
        take = f"thin footprint — {n_conf} confirmed, {n_soft} unverified. that means the name exists, not that you found a person."
    elif n_conf <= 8:
        take = f"moderate footprint — {n_conf} confirmed. worth pulling content on the loudest platform before drawing anything."
    else:
        take = f"broad reuse — {n_conf} confirmed. a handle this common is usually a name collision, not one person."
    lines.append("")
    if n_conf == 0 and len(name) >= 4:
        vs = collectors.handle_variants(name)
        if vs:
            lines.append("spelling suspects worth a shot: " + ", ".join(vs[:4]))
    lines.append("my read: " + take)
    lines.append("next best move: " + ("add an apify key to pull posts/comments and look for a persona, "
                                       "or give me an email/phone to anchor it." if n_conf else
                                       "try a variant spelling of the handle, or the email/phone behind it."))
    return "\n".join(lines)


def det_dossier(kind, target, blocks):
    def grab(name):
        for b in blocks:
            if name in (b.get("t") or "").lower():
                return b
        return None

    lines = [f"# Dossier — {target}", "", "## Summary"]
    reg = grab("registered on")
    conf = grab("accounts")
    soft = grab("soft")
    dead = grab("blocked")
    leak = grab("leak")
    ident = grab("identity")

    bits = []
    if reg and reg.get("rows"):
        bits.append("registered on " + ", ".join(str(r.get("site")) for r in reg["rows"][:8]))
    if conf and conf.get("rows"):
        bits.append("confirmed: " + ", ".join(str(r.get("site")) for r in conf["rows"][:8]))
    if leak and leak.get("rows"):
        bits.append("leak check: " + str(leak.get("note") or "see rows"))
    lines += ["- " + b for b in bits] or ["- nothing confirmed on this pass"]

    if ident and ident.get("rows"):
        kv = {r.get("k"): r.get("v") for r in ident["rows"]}
        lines.append("")
        lines.append("## Identity")
        for k in ("email", "local", "domain", "deliverable", "disposable", "free_provider", "gravatar"):
            if kv.get(k):
                lines.append(f"- {k}: {kv[k]}")

    if reg and reg.get("rows"):
        lines.append("")
        lines.append("## Accounts found")
        for r in reg["rows"][:10]:
            lines.append(f"- {r.get('site')}: {r.get('state')}")

    if soft and soft.get("rows"):
        lines.append("")
        lines.append("## Unverified")
        lines.append("- " + ", ".join(str(r.get("site")) for r in soft["rows"][:10]))

    if dead and dead.get("rows"):
        lines.append("")
        lines.append(f"## Blocked ({len(dead['rows'])})")
        lines.append("- " + ", ".join(str(r.get("site")) for r in dead["rows"][:12]))
        lines.append("- blocked is not absent — retry from another network or with a proxy")

    pats = grab("pattern")
    if pats and pats.get("rows"):
        lines.append("")
        lines.append("## Reads")
        for r in pats["rows"][:5]:
            lines.append(f"- {r.get('signal')}: {r.get('detail')} ({r.get('confidence')})")

    lines.append("")
    lines.append("## Next")
    lines.append("- pull the handle from the registered accounts and sweep it across 520 platforms")
    lines.append("- add a second identifier (phone, alt email) to confirm ownership")
    return "\n".join(lines)


def fallback_take(msg):
    jid = LAST.get("id", "")
    if not jid:
        return ("that run came back empty before it saved anything — the network may have "
                "dropped it. give me the target again, or narrow it to one platform.")
    return quick_summary(jid)


async def do_scan(kind, target, cfg, state=None, fast=False):
    fn = SCANNERS.get(kind)
    if not fn:
        return None, f"unknown module {kind}"
    try:
        if kind == "username":
            res = await asyncio.wait_for(
                collectors.scan_username(target, cfg, state or Quiet(), fast=fast), 300)
        else:
            res = await asyncio.wait_for(fn(target, cfg, state or Quiet()), 300)
    except Exception as ex:
        return None, f"{type(ex).__name__}: {str(ex)[:120]}"
    jid = uuid.uuid4().hex[:12]
    blocks = rank_blocks(res.get("blocks", []))
    try:
        pats = collectors.patterns(blocks, kind, target)
        if pats:
            blocks.insert(0, {"t": "patterns", "rows": pats, "note": "deterministic"})
    except Exception:
        pass
    data = {"blocks": blocks, "summary": summarize(blocks)}
    save(jid, kind, target, "done", data)
    LAST["id"] = jid
    JOBS[jid] = {"id": jid, "kind": kind, "target": target, "status": "done",
                 "pct": 100, "note": "done", "log": [], "ts": time.time(), "data": data}
    head = blocks[:4]
    txt = f"scan {jid} · {kind} · {target}\n" + "\n".join(
        f"[{b['t']}] {b.get('note','')} " +
        "; ".join(", ".join(f"{k}={v}" for k, v in r.items()) for r in b["rows"][:6])
        for b in head)
    return jid, txt[:3500]


async def scan_text(jid, limit=9000):
    if not jid:
        return ""
    c = core.db()
    r = c.execute("select kind,target,data from scans where id=?", (jid,)).fetchone()
    c.close()
    if not r:
        return ""
    d = json.loads(r["data"] or "{}")
    return (f"scan {jid} · {r['kind']} · {r['target']}\n" +
            brain.pack(d.get("blocks", [])))[:limit]


async def run_tool(name, args, cfg, ev=None, fast=False):
    st = Ev(ev) if ev is not None else None
    if name == "scan":
        jid, txt = await do_scan(args.get("kind"), args.get("target", ""), cfg, st, fast)
        return (quick_summary(jid) if jid else txt)
    if name == "deep_dive":
        hh = (args.get("handle") or "").strip().lstrip("@")
        jid, txt = await do_scan("deep_dive", hh, cfg, st)
        return (quick_summary(jid) if jid else txt)
    if name == "social":
        plat = args.get("platform", "")
        h = (args.get("handle") or "").strip().lstrip("@")
        jid, txt = await do_scan("social", f"{plat}:{h}", cfg, st)
        return (quick_summary(jid) if jid else txt)
    if name == "web_search":
        rows = await collectors.web_search(args.get("query", ""), cfg, 10)
        return "\n".join(f"{r['title']} | {r['url']} | {r['snippet']}" for r in rows) or "no results"
    if name == "platform_lookup":
        plat = args.get("platform", "")
        tgt = (args.get("target") or "").strip().lstrip("@")
        rows, _ = await collectors.platform_lookup(plat, tgt, cfg)
        if rows:
            return "\n".join(f"{r.get('field')}={r.get('value')}" for r in rows)
        jid2, txt2 = await do_scan("username", tgt, cfg, st)
        return ("no private api configured for " + plat +
                ", so i ran the public username sweep instead:\n" + txt2)
    if name == "read_scan":
        try:
            return await scan_text(args.get("scan_id", ""))
        except Exception as ex:
            return f"cannot read scan: {str(ex)[:80]}"
    if name == "analyze":
        try:
            txt = await scan_text(args.get("scan_id", ""))
        except Exception as ex:
            return f"cannot read scan: {str(ex)[:80]}"
        ans = await brain.chat(cfg, brain.SYS,
                               f"Findings:\n{txt}\n\nQuestion: {args.get('question','')}\n"
                               "Answer from the findings only. Quote the rows you used.", 0.3)
        return ans or "no answer"
    return "unknown tool"


@app.post("/api/chat")
async def chat(req: Request):
    need(req)
    b = await req.json()
    msg = (b.get("message") or "").strip()
    if b.get("reset"):
        c = core.db()
        c.execute("delete from chat")
        c.commit()
        c.close()
        return {"reply": "cleared.", "trace": []}
    if not msg:
        raise HTTPException(400, "empty")
    cfg = core.cfg()
    if not brain.ready(cfg):
        return {"reply": "no llm configured — settings → AI / LLM → add a key. "
                         "the go gateway preset is already set up, just paste the key.",
                "trace": []}
    hist = chat_hist(10)
    chat_save("user", msg)
    msgs = [{"role": "system", "content": brain.CHAT_SYS}] + hist + [{"role": "user", "content": msg}]
    trace = []
    reply = ""
    try:
        m, err = await asyncio.wait_for(brain.turns(cfg, msgs, brain.TOOLS), 120)
    except Exception as ex:
        m, err = None, f"[llm error] {type(ex).__name__}"
    if err:
        return {"reply": err, "trace": []}
    calls = (m or {}).get("tool_calls") or []
    tool_out = []
    if calls:
        msgs.append(m)
        for tc in calls[:2]:
            fn = tc.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                args = {}
            label = args.get("target") or args.get("query") or args.get("scan_id") or ""
            trace.append(f"{fn.get('name')} {label}".strip())
            try:
                out = await asyncio.wait_for(run_tool(fn.get("name"), args, cfg), 200)
            except Exception as ex:
                out = f"tool failed: {type(ex).__name__}"
            tool_out.append(out[:2000])
            msgs.append({"role": "tool", "tool_call_id": tc.get("id"), "content": out[:1800]})
        compact = [
            {"role": "system", "content": brain.CHAT_SYS},
            {"role": "user", "content":
             f"User asked: {msg}\n\nTool results:\n{chr(10).join(tool_out)[:2600]}\n\n"
             "Answer in plain text: 3-6 short bullets of what actually landed, "
             "then one question that narrows the next step. No tool calls, no markup."},
        ]
        try:
            m2, err2 = await asyncio.wait_for(brain.turns(cfg, compact, None), 90)
        except Exception as ex:
            m2, err2 = None, ""
        if err2 or not ((m2 or {}).get("content") or "").strip():
            reply = quick_summary(LAST.get("id", "")) or err2
        else:
            reply = clean_reply(((m2 or {}).get("content") or ""))
    else:
        reply = clean_reply(((m or {}).get("content") or ""))
    if not reply:
        reply = "done — check the trace."
    chat_save("assistant", reply)
    return {"reply": reply, "trace": trace}


def sse(o):
    return "data: " + json.dumps(o, ensure_ascii=False) + "\n\n"


@app.post("/api/chat/stream")
async def chat_stream(req: Request):
    need(req)
    b = await req.json()
    msg = (b.get("message") or "").strip()
    if not msg:
        raise HTTPException(400, "empty")
    if b.get("reset"):
        c = core.db()
        c.execute("delete from chat")
        c.commit()
        c.close()
        return PlainTextResponse(sse({"t": "reply", "v": "cleared."}),
                                 media_type="text/event-stream")
    cfg = core.cfg()
    if not brain.ready(cfg):
        return PlainTextResponse(
            sse({"t": "reply", "v": "no llm configured — settings → AI / LLM → add a key."}),
            media_type="text/event-stream")

    hist = chat_hist(10)
    chat_save("user", msg)
    route = detect(msg)
    q = asyncio.Queue()

    async def gen():
        yield sse({"t": "start"})
        if not route:
            yield sse({"t": "step", "v": "thinking"})
            msgs = [{"role": "system", "content": brain.CHAT_SYS}] + hist + [
                {"role": "user", "content": msg}]
            try:
                m, err = await asyncio.wait_for(
                    brain.turns(cfg, msgs, None, max_tokens=350), 45)
            except Exception:
                m, err = None, "the model timed out, try again"
            reply = clean_reply(((m or {}).get("content") or "")) or err
            chat_save("assistant", reply)
            yield sse({"t": "reply", "v": reply})
            return

        kind, target = route
        yield sse({"t": "tool", "v": f"{kind} {target}"})
        task = asyncio.create_task(do_scan(kind, target, cfg, Stream(q)))
        while True:
            getter = asyncio.create_task(q.get())
            done, _ = await asyncio.wait({task, getter}, return_when=asyncio.FIRST_COMPLETED)
            if getter in done:
                yield sse(getter.result())
            else:
                getter.cancel()
                break
        jid = LAST.get("id", "")
        yield sse({"t": "step", "v": "reading findings"})
        summary = quick_summary(jid) if jid else "scan returned nothing"
        compact = [
            {"role": "system", "content": brain.CHAT_SYS},
            {"role": "user", "content":
             f"User asked: {msg}\n\nFindings:\n{summary[:2200]}\n\n"
             "Answer in 3-6 short bullets, then one sharp follow-up question. No markup tokens."},
        ]
        try:
            m2, _ = await asyncio.wait_for(
                brain.turns(cfg, compact, None, max_tokens=350), 45)
            reply = clean_reply(((m2 or {}).get("content") or "")) or summary
        except Exception:
            reply = summary
        chat_save("assistant", reply)
        yield sse({"t": "reply", "v": reply})

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


CHATS = {}


class Ev:
    def __init__(self, ev):
        self.ev = ev

    async def note(self, t):
        self.ev.append({"t": "step", "v": t})

    async def pct(self, v):
        self.ev.append({"t": "pct", "v": v})


GREET = {"hi", "hey", "hello", "yo", "sup", "hola", "salam", "hiya", "test", "ping",
         "good morning", "good evening", "gm", "hey there", "hello there"}


def fast_greeting(msg):
    t = re.sub(r"[^a-z ]", "", msg.lower()).strip()
    if t in GREET or (len(t.split()) <= 2 and any(g == t.split()[0] for g in ("hi", "hey", "hello", "yo"))):
        return ("hey — shadow here. what are we digging into?\n"
                "a handle, email, phone, domain, ip, image url or wallet. "
                "one lead is enough, i'll take it from there.")
    if t in ("thanks", "thank you", "ty", "ok", "okay", "cool", "nice"):
        return "anytime. give me the next lead when you're ready."
    if t in ("what can you do", "what do you do", "help", "help me", "commands"):
        return ("i run recon: 404-platform username sweep, email + leak lookup, phone, domain, ip, "
                "reverse image search, dark web, crypto, geolocation.\n"
                "tell me a lead, e.g. `find @officiall_blackhat` or `check 1.1.1.1`.")
    return ""


def tools_for(cfg):
    plats = ("telegram", "instagram", "facebook", "tiktok", "whatsapp", "custom")
    has = any(cfg.get(f"{p}_api_url") for p in plats)
    if has:
        return brain.TOOLS
    return [t for t in brain.TOOLS if t["function"]["name"] != "platform_lookup"]


STOP = {"i", "wanna", "want", "to", "find", "search", "look", "up", "check", "scan",
        "track", "this", "that", "the", "a", "an", "user", "username", "handle",
        "account", "profile", "for", "on", "of", "me", "him", "her", "them", "please",
        "can", "you", "tell", "what", "got", "is", "his", "their", "person", "someone",
        "osint", "investigate", "lookup", "hi", "hello", "hey", "info", "also", "if",
        "possible", "its", "nothing", "just", "raw", "name", "number", "phone"}

ACTION = ("find", "search", "lookup", "look up", "check", "scan", "track", "dig",
          "investigate", "osint", "pull", "see", "run")
PLATS = ("instagram", "insta", "tiktok", "youtube", "twitter", "telegram", "whatsapp", "discord")


def known_facts(msgs):
    plat = None
    last = str(msgs[-1].get("content") or "").lower() if msgs else ""
    if "insta" in last:
        plat = "instagram"
    else:
        for p in PLATS:
            if p in last:
                plat = p
                break
    if not plat:
        blob = " ".join(str(m.get("content") or "") for m in msgs).lower()
        if "insta" in blob:
            plat = "instagram"
        else:
            for p in PLATS:
                if p in blob:
                    plat = p
                    break
    handle = None
    for m in reversed(msgs):
        for w in re.findall(r"@[A-Za-z0-9_.\-]{2,40}", str(m.get("content") or "")):
            handle = w.lstrip("@").strip(".,;:!?")
            break
        if handle:
            break
    if not handle:
        for m in reversed(msgs):
            for w in re.findall(r"[A-Za-z0-9_.\-]{4,40}", str(m.get("content") or "")):
                wl = w.lower()
                if wl in STOP or wl in PLATS or wl.startswith("http") or wl in ("telegram", "instagram"):
                    continue
                if wl.isdigit():
                    continue
                handle = w.strip(".,;:!?")
                break
            if handle:
                break
    return handle, plat


ACK = {"tnx", "thx", "thanks", "thank", "ty", "ok", "okay", "k", "cool", "nice", "great",
       "perfect", "good", "lol", "haha", "gg", "yes", "yeah", "yep", "no", "nope", "sure",
       "bet", "alright", "fine", "wow", "damn"}


def target_from_msg(msg):
    for w in re.findall(r"[^\s,]+", msg.strip()):
        if "@" in w and "." in w.split("@")[-1]:
            return "email", w.strip(".,;:!?")
    for w in re.findall(r"[^\s,]+", msg.strip()):
        n = re.sub(r"[^\d]", "", w)
        if len(n) >= 7 and (w.startswith("+") or n == w.replace("-", "").replace(" ", "")):
            return "phone", "+" + n if w.startswith("+") else n
        if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", w):
            return "ip", w
        if w.startswith("http://") or w.startswith("https://"):
            return "image", w
    for w in re.findall(r"[^\s,]+", msg.strip()):
        if w.startswith("@") and len(w) > 2:
            return "username", w.lstrip("@").strip(".,;:!?")
    for w in re.findall(r"[^\s,]+", msg.strip()):
        low = w.lower()
        if re.fullmatch(r"[a-z0-9\-]+\.[a-z]{2,}(/\S*)?", low) and low not in ("t.me",):
            return "domain", w.strip(".,;:!?")
    return None


def detect(msg, prior=None):
    t = target_from_msg(msg)
    low = msg.lower()
    plat = None
    for p, keys in (("telegram", ("telegram", " tg ")), ("instagram", ("insta", "instagram")),
                    ("tiktok", ("tiktok",)), ("youtube", ("youtube", " yt ")),
                    ("twitter", ("twitter", "x.com")), ("whatsapp", ("whatsapp",)),
                    ("discord", ("discord",))):
        if any(k in low for k in keys):
            plat = p
            break
    if t:
        kind, target = t
        if kind == "username" and plat:
            if plat == "telegram":
                return ("telegram", target)
            if plat in ("instagram", "tiktok", "youtube", "twitter"):
                return ("social", f"{plat}:{target}")
        return (kind, target)
    if plat:
        h, _ = known_facts((prior or []) + [{"role": "user", "content": msg}])
        if h:
            if plat == "telegram":
                return ("telegram", h)
            if plat in ("instagram", "tiktok", "youtube", "twitter"):
                return ("social", f"{plat}:{h}")
            return ("username", h)
    return None


def forced_calls(msg, prior):
    low = msg.lower().strip()
    clean = re.sub(r"[^a-z0-9 ]", "", low).strip()
    if clean in ACK:
        return None

    plat_in_msg = None
    for x in ("telegram", "instagram", "tiktok", "youtube", "twitter", "whatsapp", "discord"):
            if x in low or (x == "telegram" and re.search(r"\btg\b", low)) or (x == "youtube" and re.search(r"\byt\b", low)):
                plat_in_msg = x
                break

    t = target_from_msg(msg)
    if t:
        kind, target = t
        if kind == "username":
            if plat_in_msg == "telegram":
                return [{"id": "forced", "type": "function",
                         "function": {"name": "scan",
                                      "arguments": json.dumps({"kind": "telegram", "target": target})}}]
            if plat_in_msg in ("instagram", "tiktok", "youtube", "twitter"):
                return [{"id": "forced", "type": "function",
                         "function": {"name": "social",
                                      "arguments": json.dumps({"platform": plat_in_msg, "handle": target})}}]
        return [{"id": "forced", "type": "function",
                 "function": {"name": "scan",
                              "arguments": json.dumps({"kind": kind, "target": target})}}]

    if plat_in_msg:
        handle, _ = known_facts(prior)
        if not handle:
            return None
        if plat_in_msg in ("instagram", "tiktok", "youtube", "twitter"):
            return [{"id": "forced", "type": "function",
                     "function": {"name": "social",
                                  "arguments": json.dumps({"platform": plat_in_msg, "handle": handle})}}]
        k = "telegram" if plat_in_msg == "telegram" else plat_in_msg
        return [{"id": "forced", "type": "function",
                 "function": {"name": "scan",
                              "arguments": json.dumps({"kind": k, "target": handle})}}]
    return None


def session_context():
    try:
        c = core.db()
        rows = c.execute("select id,kind,target,ts from scans order by ts desc limit 3").fetchall()
        c.close()
    except Exception:
        return "no scans yet"
    if not rows:
        return "no scans yet"
    lines = []
    for r in rows:
        lines.append(f"- {r['id']} · {r['kind']} · {r['target']}")
    last = rows[0]["id"]
    sm = quick_summary(last)
    return "recent scans:\n" + "\n".join(lines) + f"\n\nlast scan summary:\n{sm[:900]}"


def payload_platform(args):
    return args.get("platform") or ""


def tool_label(name, args):
    if name == "deep_dive":
        return "deep_dive " + str(args.get("handle") or "").strip()
    if name == "social":
        return f"social {args.get('platform','')} {args.get('handle','')}".strip()
    if name == "scan":
        return f"{args.get('kind','')} {args.get('target','')}".strip()
    if name == "web_search":
        return f"web_search {args.get('query','')}".strip()
    if name == "analyze":
        return "analyze findings"
    if name == "read_scan":
        return "read scan"
    if name == "platform_lookup":
        return f"platform_lookup {args.get('platform','')} {args.get('target','')}".strip()
    return name


async def stream_answer(cfg, messages, events, max_tokens=420):
    buf = ""
    err = ""
    async for kind, val in brain.stream(cfg, messages, None, max_tokens=max_tokens,
                                        timeout=30):
        if kind == "content":
            buf += val
            events.append({"t": "token", "v": val})
        elif kind == "error":
            err = val
            break
    return buf, err


async def no_ai_worker(cid, msg, cfg):
    st = CHATS[cid]
    events = st["events"]
    reply = ""
    try:
        prior = [{"role": h["role"], "content": h["content"]}
                 for h in chat_hist(6) if h.get("content")][:-1]
        t = detect(msg, prior)
        if not t and any(v in msg.lower() for v in
                         ("find", "check", "lookup", "look up", "scan", "search", "track", "dig")):
            hh, _ = known_facts([{"role": "user", "content": msg}])
            if hh:
                t = ("username", hh)
        if not t:
            low = msg.lower()
            plat = next((x for x in ("instagram", "tiktok", "youtube", "twitter", "telegram",
                                     "whatsapp", "discord") if x in low), None)
            if plat:
                handle, _ = known_facts([{"role": "user", "content": msg}])
                if handle:
                    t = ("username", handle)
        if t:
            kind, target = t
            events.append({"t": "tool", "v": f"{kind} {target}"})
            await do_scan(kind, target, cfg, Ev(events))
            reply = quick_summary(LAST.get("id", "")) or "scan finished, nothing to report."
        else:
            reply = ("no ai key on this instance, so i'm running in deterministic mode: "
                     "give me a handle, email, phone, domain, ip or image URL and i'll run it.\n"
                     "with a key i also write the dossier, rank pivots and hold a conversation.")
    except Exception as ex:
        reply = f"tool failed: {type(ex).__name__}"
    chat_save("assistant", reply)
    st["reply"] = reply
    st["done"] = True


async def chat_worker(cid, msg, cfg):
    st = CHATS[cid]
    events = st["events"]
    reply = ""
    try:
        hist = chat_hist(10)
        prior = [{"role": h["role"], "content": h["content"]}
                 for h in hist if h.get("content")][-8:]
        if prior and prior[-1]["role"] == "user" and prior[-1]["content"].strip() == msg.strip():
            prior = prior[:-1]

        msgs = [{"role": "system",
                 "content": brain.CHAT_SYS + "\n\nSESSION CONTEXT:\n" + session_context()}]
        msgs += prior
        msgs.append({"role": "user", "content": msg})

        said = []
        used = []
        deep_done = False
        for rnd in range(3):
            events.append({"t": "step", "v": "thinking" if rnd == 0 else "following through"})
            buf = ""
            calls = []
            err = ""
            async for kind, val in brain.stream(cfg, msgs, tools_for(cfg), max_tokens=900):
                if kind == "content":
                    buf += val
                    events.append({"t": "token", "v": val})
                elif kind == "tools":
                    calls = val
                elif kind == "error":
                    err = val
            if buf.strip():
                said.append(buf)
            if not calls:
                if err and not said:
                    reply = fallback_take(msg)
                break
            msgs.append({"role": "assistant", "content": buf or None, "tool_calls": calls})
            for i, tc in enumerate(calls[:2]):
                fn = tc.get("function") or {}
                name = fn.get("name")
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except Exception:
                    args = {}
                lbl = tool_label(name, args)
                events.append({"t": "tool", "v": lbl})
                try:
                    out = await asyncio.wait_for(
                        run_tool(name, args, cfg, events, "full" not in msg.lower()), 150)
                except Exception as ex:
                    out = f"tool failed: {type(ex).__name__}"
                used.append(lbl)
                msgs.append({"role": "tool",
                             "tool_call_id": tc.get("id") or f"call_{rnd}_{i}",
                             "content": out[:2600]})
                hh = (args.get("handle") or args.get("target") or "")
                if hh and not deep_done and name in ("scan", "social"):
                    try:
                        sid = LAST.get("id", "")
                        conf = 0
                        if sid:
                            c0 = core.db()
                            r0 = c0.execute("select data from scans where id=?", (sid,)).fetchone()
                            c0.close()
                            if r0:
                                dd = json.loads(r0["data"] or "{}")
                                for b in dd.get("blocks", []):
                                    t = (b.get("t") or "").lower()
                                    if t == "accounts" or any(x in t for x in
                                                              ("instagram", "telegram", "tiktok",
                                                               "twitter", "youtube", "whatsapp")):
                                        conf += len(b.get("rows") or [])
                        if conf == 0 and (name == "social" or args.get("kind") in
                                          ("username", "telegram")):
                            deep_done = True
                            events.append({"t": "step", "v": "empty check — going wide"})
                            dj, dtext = await asyncio.wait_for(
                                do_scan("deep_dive", hh, cfg, Ev(events)), 220)
                            msgs.append({"role": "user",
                                         "content": "[deep_dive]\n" + (dtext or "")[:3500]})
                    except Exception:
                        pass
                if (args.get("kind") == "username") and hh and not deep_done:
                    try:
                        conf = 0
                        sid = LAST.get("id", "")
                        if sid:
                            c0 = core.db()
                            r0 = c0.execute("select data from scans where id=?", (sid,)).fetchone()
                            c0.close()
                            if r0:
                                dd = json.loads(r0["data"] or "{}")
                                for b in dd.get("blocks", []):
                                    if (b.get("t") or "").lower() == "accounts":
                                        conf = len(b.get("rows") or [])
                        if conf == 0:
                            deep_done = True
                            events.append({"t": "step", "v": "cold handle — running variants + email hunt"})
                            dj, dtext = await asyncio.wait_for(
                                do_scan("deep_dive", hh, cfg, Ev(events)), 220)
                            msgs.append({"role": "user",
                                         "content": "[deep_dive]\n" + (dtext or "")[:3500]})
                    except Exception:
                        pass
                if (name == "social" or args.get("kind") == "telegram") and hh:
                    hh = str(hh).split(":")[-1].lstrip("@")
                    try:
                        if args.get("kind") == "telegram" and not deep_done:
                            deep_done = True
                            events.append({"t": "step", "v": "deep dive — channels, sweep, emails"})
                            dj, dtext = await asyncio.wait_for(
                                do_scan("deep_dive", hh, cfg, Ev(events)), 210)
                            msgs.append({"role": "user",
                                         "content": "[deep_dive]\n" + (dtext or "")[:3500]})
                        else:
                            events.append({"t": "step", "v": "reading bio for interests"})
                            en = await asyncio.wait_for(
                                collectors.enrich_handle(hh, out, cfg, Ev(events)), 45)
                            for b in en.get("blocks", []):
                                rows = b.get("rows") or []
                                txt = "; ".join(", ".join(f"{k}={v}" for k, v in r.items())
                                                for r in rows[:5])
                                msgs.append({"role": "user",
                                             "content": f"[enrich · {b['t']}] {txt[:500]}"})
                    except Exception:
                        pass
        reply = clean_reply("\n".join(said)) or fallback_take(msg)
    except Exception as ex:
        reply = f"something broke: {type(ex).__name__}: {ex}"
    chat_save("assistant", reply)
    st["reply"] = reply
    st["done"] = True


GREET = {"hi", "hey", "hello", "yo", "sup", "hola", "salam", "hiya", "test", "ping",
         "good morning", "good evening", "gm", "hey there", "hello there"}


def fast_greeting(msg):
    t = re.sub(r"[^a-z ]", "", msg.lower()).strip()
    if t in GREET or (len(t.split()) <= 2 and any(g == t.split()[0] for g in ("hi", "hey", "hello", "yo"))):
        return ("hey — shadow here. what are we digging into?\n"
                "a handle, email, phone, domain, ip, image url or wallet. "
                "one lead is enough, i'll take it from there.")
    if t in ("thanks", "thank you", "ty", "ok", "okay", "cool", "nice"):
        return "anytime. give me the next lead when you're ready."
    if t in ("what can you do", "what do you do", "help", "help me", "commands"):
        return ("i run recon: 404-platform username sweep, email + leak lookup, phone, domain, ip, "
                "reverse image search, dark web, crypto, geolocation.\n"
                "tell me a lead, e.g. `find @officiall_blackhat` or `check 1.1.1.1`.")
    return ""


def tools_for(cfg):
    plats = ("telegram", "instagram", "facebook", "tiktok", "whatsapp", "custom")
    has = any(cfg.get(f"{p}_api_url") for p in plats)
    if has:
        return brain.TOOLS
    return [t for t in brain.TOOLS if t["function"]["name"] != "platform_lookup"]


STOP = {"i", "wanna", "want", "to", "find", "search", "look", "up", "check", "scan",
        "track", "this", "that", "the", "a", "an", "user", "username", "handle",
        "account", "profile", "for", "on", "of", "me", "him", "her", "them", "please",
        "can", "you", "tell", "what", "got", "is", "his", "their", "person", "someone",
        "osint", "investigate", "lookup", "hi", "hello", "hey", "info", "also", "if",
        "possible", "its", "nothing", "just", "raw", "name", "number", "phone"}

ACTION = ("find", "search", "lookup", "look up", "check", "scan", "track", "dig",
          "investigate", "osint", "pull", "see", "run")
PLATS = ("instagram", "insta", "tiktok", "youtube", "twitter", "telegram", "whatsapp", "discord")


def known_facts(msgs):
    plat = None
    last = str(msgs[-1].get("content") or "").lower() if msgs else ""
    if "insta" in last:
        plat = "instagram"
    else:
        for p in PLATS:
            if p in last:
                plat = p
                break
    if not plat:
        blob = " ".join(str(m.get("content") or "") for m in msgs).lower()
        if "insta" in blob:
            plat = "instagram"
        else:
            for p in PLATS:
                if p in blob:
                    plat = p
                    break
    handle = None
    for m in reversed(msgs):
        for w in re.findall(r"@[A-Za-z0-9_.\-]{2,40}", str(m.get("content") or "")):
            handle = w.lstrip("@").strip(".,;:!?")
            break
        if handle:
            break
    if not handle:
        for m in reversed(msgs):
            for w in re.findall(r"[A-Za-z0-9_.\-]{4,40}", str(m.get("content") or "")):
                wl = w.lower()
                if wl in STOP or wl in PLATS or wl.startswith("http") or wl in ("telegram", "instagram"):
                    continue
                if wl.isdigit():
                    continue
                handle = w.strip(".,;:!?")
                break
            if handle:
                break
    return handle, plat


ACK = {"tnx", "thx", "thanks", "thank", "ty", "ok", "okay", "k", "cool", "nice", "great",
       "perfect", "good", "lol", "haha", "gg", "yes", "yeah", "yep", "no", "nope", "sure",
       "bet", "alright", "fine", "wow", "damn"}


def target_from_msg(msg):
    for w in re.findall(r"[^\s,]+", msg.strip()):
        if "@" in w and "." in w.split("@")[-1]:
            return "email", w.strip(".,;:!?")
    for w in re.findall(r"[^\s,]+", msg.strip()):
        n = re.sub(r"[^\d]", "", w)
        if len(n) >= 7 and (w.startswith("+") or n == w.replace("-", "").replace(" ", "")):
            return "phone", "+" + n if w.startswith("+") else n
        if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", w):
            return "ip", w
        if w.startswith("http://") or w.startswith("https://"):
            return "image", w
    for w in re.findall(r"[^\s,]+", msg.strip()):
        if w.startswith("@") and len(w) > 2:
            return "username", w.lstrip("@").strip(".,;:!?")
    for w in re.findall(r"[^\s,]+", msg.strip()):
        low = w.lower()
        if re.fullmatch(r"[a-z0-9\-]+\.[a-z]{2,}(/\S*)?", low) and low not in ("t.me",):
            return "domain", w.strip(".,;:!?")
    return None


def detect(msg, prior=None):
    t = target_from_msg(msg)
    low = msg.lower()
    plat = None
    for p, keys in (("telegram", ("telegram", " tg ")), ("instagram", ("insta", "instagram")),
                    ("tiktok", ("tiktok",)), ("youtube", ("youtube", " yt ")),
                    ("twitter", ("twitter", "x.com")), ("whatsapp", ("whatsapp",)),
                    ("discord", ("discord",))):
        if any(k in low for k in keys):
            plat = p
            break
    if t:
        kind, target = t
        if kind == "username" and plat:
            if plat == "telegram":
                return ("telegram", target)
            if plat in ("instagram", "tiktok", "youtube", "twitter"):
                return ("social", f"{plat}:{target}")
        return (kind, target)
    if plat:
        h, _ = known_facts((prior or []) + [{"role": "user", "content": msg}])
        if h:
            if plat == "telegram":
                return ("telegram", h)
            if plat in ("instagram", "tiktok", "youtube", "twitter"):
                return ("social", f"{plat}:{h}")
            return ("username", h)
    return None


def forced_calls(msg, prior):
    low = msg.lower().strip()
    clean = re.sub(r"[^a-z0-9 ]", "", low).strip()
    if clean in ACK:
        return None

    plat_in_msg = None
    for x in ("telegram", "instagram", "tiktok", "youtube", "twitter", "whatsapp", "discord"):
            if x in low or (x == "telegram" and re.search(r"\btg\b", low)) or (x == "youtube" and re.search(r"\byt\b", low)):
                plat_in_msg = x
                break

    t = target_from_msg(msg)
    if t:
        kind, target = t
        if kind == "username":
            if plat_in_msg == "telegram":
                return [{"id": "forced", "type": "function",
                         "function": {"name": "scan",
                                      "arguments": json.dumps({"kind": "telegram", "target": target})}}]
            if plat_in_msg in ("instagram", "tiktok", "youtube", "twitter"):
                return [{"id": "forced", "type": "function",
                         "function": {"name": "social",
                                      "arguments": json.dumps({"platform": plat_in_msg, "handle": target})}}]
        return [{"id": "forced", "type": "function",
                 "function": {"name": "scan",
                              "arguments": json.dumps({"kind": kind, "target": target})}}]

    if plat_in_msg:
        handle, _ = known_facts(prior)
        if not handle:
            return None
        if plat_in_msg in ("instagram", "tiktok", "youtube", "twitter"):
            return [{"id": "forced", "type": "function",
                     "function": {"name": "social",
                                  "arguments": json.dumps({"platform": plat_in_msg, "handle": handle})}}]
        k = "telegram" if plat_in_msg == "telegram" else plat_in_msg
        return [{"id": "forced", "type": "function",
                 "function": {"name": "scan",
                              "arguments": json.dumps({"kind": k, "target": handle})}}]
    return None


def session_context():
    try:
        c = core.db()
        rows = c.execute("select id,kind,target,ts from scans order by ts desc limit 3").fetchall()
        c.close()
    except Exception:
        return "no scans yet"
    if not rows:
        return "no scans yet"
    lines = []
    for r in rows:
        lines.append(f"- {r['id']} · {r['kind']} · {r['target']}")
    last = rows[0]["id"]
    sm = quick_summary(last)
    return "recent scans:\n" + "\n".join(lines) + f"\n\nlast scan summary:\n{sm[:900]}"


def payload_platform(args):
    return args.get("platform") or ""


def tool_label(name, args):
    if name == "deep_dive":
        return "deep_dive " + str(args.get("handle") or "").strip()
    if name == "social":
        return f"social {args.get('platform','')} {args.get('handle','')}".strip()
    if name == "scan":
        return f"{args.get('kind','')} {args.get('target','')}".strip()
    if name == "web_search":
        return f"web_search {args.get('query','')}".strip()
    if name == "analyze":
        return "analyze findings"
    if name == "read_scan":
        return "read scan"
    if name == "platform_lookup":
        return f"platform_lookup {args.get('platform','')} {args.get('target','')}".strip()
    return name


async def stream_answer(cfg, messages, events, max_tokens=420):
    buf = ""
    err = ""
    async for kind, val in brain.stream(cfg, messages, None, max_tokens=max_tokens,
                                        timeout=30):
        if kind == "content":
            buf += val
            events.append({"t": "token", "v": val})
        elif kind == "error":
            err = val
            break
    return buf, err


async def no_ai_worker(cid, msg, cfg):
    st = CHATS[cid]
    events = st["events"]
    reply = ""
    try:
        prior = [{"role": h["role"], "content": h["content"]}
                 for h in chat_hist(6) if h.get("content")][:-1]
        t = detect(msg, prior)
        if not t and any(v in msg.lower() for v in
                         ("find", "check", "lookup", "look up", "scan", "search", "track", "dig")):
            hh, _ = known_facts([{"role": "user", "content": msg}])
            if hh:
                t = ("username", hh)
        if not t:
            low = msg.lower()
            plat = next((x for x in ("instagram", "tiktok", "youtube", "twitter", "telegram",
                                     "whatsapp", "discord") if x in low), None)
            if plat:
                handle, _ = known_facts([{"role": "user", "content": msg}])
                if handle:
                    t = ("username", handle)
        if t:
            kind, target = t
            events.append({"t": "tool", "v": f"{kind} {target}"})
            await do_scan(kind, target, cfg, Ev(events))
            reply = quick_summary(LAST.get("id", "")) or "scan finished, nothing to report."
        else:
            reply = ("no ai key on this instance, so i'm running in deterministic mode: "
                     "give me a handle, email, phone, domain, ip or image URL and i'll run it.\n"
                     "with a key i also write the dossier, rank pivots and hold a conversation.")
    except Exception as ex:
        reply = f"tool failed: {type(ex).__name__}"
    chat_save("assistant", reply)
    st["reply"] = reply
    st["done"] = True


async def chat_worker(cid, msg, cfg):
    st = CHATS[cid]
    events = st["events"]
    reply = ""
    try:
        quick = fast_greeting(msg)
        if quick:
            events.append({"t": "step", "v": "done"})
            reply = quick
        else:
            events.append({"t": "step", "v": "reading you"})
            sys = brain.CHAT_SYS + "\n\nSESSION CONTEXT:\n" + session_context()
            hist = chat_hist(10)
            prior = [{"role": h["role"], "content": h["content"]}
                     for h in hist if h.get("content")][-8:]
            if prior and prior[-1]["role"] == "user" and prior[-1]["content"].strip() == msg.strip():
                prior = prior[:-1]
            msgs = [{"role": "system", "content": sys}] + prior + [
                {"role": "user", "content": msg}]
            low_msg = msg.lower()
            broad = any(w in low_msg for w in ("info", "everything", "all platform",
                                               "every platform", "full", "dig"))
            calls = None
            if broad:
                hh2, _ = known_facts(prior + [{"role": "user", "content": msg}])
                if hh2:
                    calls = [{"id": "forced", "type": "function",
                              "function": {"name": "deep_dive",
                                           "arguments": json.dumps({"handle": hh2})}}]
            if not calls:
                calls = forced_calls(msg, prior)
            m = None
            err = ""
            if calls:
                events.append({"t": "step", "v": "acting"})
            else:
                try:
                    m, err = await asyncio.wait_for(
                        brain.turns(cfg, msgs, tools_for(cfg), max_tokens=700), 35)
                except Exception:
                    err = "model timeout"
                calls = (m or {}).get("tool_calls") or []

            if not calls and err:
                r = detect(msg, prior)
                if r:
                    k, tg = r
                    if k == "platform":
                        pl, _, hh = tg.partition(":")
                        if not cfg.get(f"{pl}_api_url"):
                            k, tg = "username", hh
                    calls = [{"id": "fallback", "type": "function",
                              "function": {"name": "scan",
                                           "arguments": json.dumps({"kind": k, "target": tg})}}]
                    events.append({"t": "step", "v": "model slow — routing locally"})

            if not calls:
                events.append({"t": "step", "v": "answering"})
                maybe = clean_reply(((m or {}).get("content") or ""))
                if maybe:
                    events.append({"t": "token", "v": maybe})
                    reply = maybe
                else:
                    buf, err2 = await stream_answer(cfg, msgs, events)
                    reply = clean_reply(buf) or fallback_take(msg)
            else:
                tool_out = []
                for tc in calls[:1]:
                    fn = tc.get("function", {}) or {}
                    name = fn.get("name")
                    try:
                        args = json.loads(fn.get("arguments") or "{}")
                    except Exception:
                        args = {}
                    events.append({"t": "tool", "v": tool_label(name, args)})
                    try:
                        out = await asyncio.wait_for(
                            run_tool(name, args, cfg, events, "full" not in msg.lower()), 140)
                    except Exception as ex:
                        out = f"tool failed: {type(ex).__name__}"
                    tool_out.append(f"[{tool_label(name,args)}]\n{out}")
                    tk = (args.get("kind") or "")
                    hh = (args.get("handle") or args.get("target") or "")
                    if (name == "social" or tk == "telegram") and hh:
                        try:
                            hh = str(hh).split(":")[-1].lstrip("@")
                            events.append({"t": "step", "v": "reading bio for interests"})
                            en = await asyncio.wait_for(
                                collectors.enrich_handle(hh, out, cfg, Ev(events)), 45)
                            for b in en.get("blocks", []):
                                rows = b.get("rows") or []
                                txt = "; ".join(
                                    ", ".join(f"{k}={v}" for k, v in r.items()) for r in rows[:5])
                                tool_out.append(f"[{b['t']}] {txt[:400]}")
                        except Exception:
                            pass
                events.append({"t": "step", "v": "writing answer"})
                compact = [
                    {"role": "system", "content": brain.CHAT_SYS},
                    {"role": "user", "content":
                     f"User said: {msg}\n\nTool results:\n" + "\n\n".join(tool_out)[:2600] +
                     "\n\nAnswer in 3-6 short bullets of what actually landed, then one sharp "
                     "follow-up question. Plain text, no tool calls, no markup."},
                ]
                buf, err2 = await stream_answer(cfg, compact, events)
                reply = clean_reply(buf) or fallback_take(msg)
    except Exception as ex:
        reply = f"something broke: {type(ex).__name__}: {ex}"
    chat_save("assistant", reply)
    st["reply"] = reply
    st["done"] = True


@app.post("/api/chat/start")
async def chat_start(req: Request):
    need(req)
    b = await req.json()
    msg = (b.get("message") or "").strip()
    if not msg:
        raise HTTPException(400, "empty")
    cfg = core.cfg()
    if not brain.ready(cfg):
        cid = uuid.uuid4().hex[:12]
        CHATS[cid] = {"events": [], "done": False, "reply": ""}
        chat_save("user", msg)
        asyncio.create_task(no_ai_worker(cid, msg, cfg))
        return {"id": cid}
    if len(CHATS) > 60:
        for k in list(CHATS)[:len(CHATS) - 40]:
            CHATS.pop(k, None)
    cid = uuid.uuid4().hex[:12]
    CHATS[cid] = {"events": [], "done": False, "reply": ""}
    chat_save("user", msg)
    asyncio.create_task(chat_worker(cid, msg, cfg))
    return {"id": cid}


@app.get("/api/chat/poll")
async def chat_poll(req: Request, id: str, since: int = 0):
    need(req)
    st = CHATS.get(id)
    if not st:
        raise HTTPException(404, "no chat")
    ev = st["events"]
    return {"events": ev[since:], "next": len(ev), "done": st["done"], "reply": st["reply"]}


@app.get("/api/doctor")
async def doctor(req: Request):
    need(req)
    out = []
    cfg = core.cfg()

    async def check(name, coro):
        try:
            ok, detail = await asyncio.wait_for(coro, 20)
        except Exception as ex:
            ok, detail = False, type(ex).__name__
        out.append({"name": name, "ok": bool(ok), "detail": str(detail)[:140]})

    async def dns_check():
        v = await collectors.dns("example.com", "A", cfg)
        return (bool(v), ", ".join(v[:2]) if v else "no answer")

    async def tme_check():
        async with collectors.mkcl(cfg, 12) as c:
            r = await c.get("https://t.me/telegram")
        ok = "tgme_page_title" in (r.text or "")
        return (ok, f"http {r.status_code}, {len(r.text or '')} bytes")

    async def web_check():
        rows = await collectors.web_search("shadow osint", cfg, 3)
        return (bool(rows), f"{len(rows)} results")

    async def tor_check():
        addr = collectors.tor_addr(cfg)
        return (bool(addr), addr or "no tor")

    async def llm_check():
        if not brain.ready(cfg):
            return False, "no key"
        j, err = await brain.post(cfg, "models", {}) if hasattr(brain, "post") else (None, "")
        if err:
            m, e = await brain.turns(cfg, [{"role": "user", "content": "ok"}],
                                     None, max_tokens=5)
            return (bool(m), "chat ok" if m else e[:80])
        return True, "models ok"

    async def run_all():
        await asyncio.gather(
            check("dns", dns_check()),
            check("telegram t.me", tme_check()),
            check("web search", web_check()),
            check("tor", tor_check()),
            check("llm", llm_check()),
        )
    await run_all()
    return {"checks": out}


@app.post("/api/upload")
async def upload(req: Request, file: UploadFile = File(...)):
    need(req)
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "empty file")
    gps = collectors.exif_gps(raw)
    jid = uuid.uuid4().hex[:10]
    ext = ((file.filename or "img.jpg").rsplit(".", 1)[-1] or "jpg").lower()[:5]
    if ext not in ("jpg", "jpeg", "png", "gif", "webp", "bmp"):
        ext = "jpg"
    safe = os.path.join(core.UPLOADS, f"{jid}.{ext}")
    with open(safe, "wb") as f:
        f.write(raw)
    return {"id": jid, "path": f"upload:{safe}", "name": file.filename,
            "bytes": len(raw), "gps": gps,
            "sha256": __import__("hashlib").sha256(raw).hexdigest()}


@app.post("/api/geo/from_image")
async def geo_from_image(req: Request):
    need(req)
    b = await req.json()
    src = (b.get("path") or b.get("url") or "").strip()
    if not src:
        raise HTTPException(400, "path required")
    raw = b""
    mime = "image/jpeg"
    try:
        if src.startswith("upload:"):
            with open(src.split(":", 1)[1], "rb") as f:
                raw = f.read()
        elif src.startswith("http"):
            async with collectors.mkcl({}, 25) as c:
                r = await c.get(src)
            raw = r.content
            mime = r.headers.get("content-type", "image/jpeg").split(";")[0]
    except Exception as ex:
        raise HTTPException(400, f"cannot read image: {type(ex).__name__}")

    gps = collectors.exif_gps(raw)
    if gps:
        place = ""
        try:
            async with collectors.mkcl({}, 15) as c:
                r = await c.get("https://nominatim.openstreetmap.org/reverse",
                                params={"lat": gps["lat"], "lon": gps["lon"], "format": "json"},
                                headers={"User-Agent": "shadow-osint"})
            place = (r.json() or {}).get("display_name", "")
        except Exception:
            pass
        return {"source": "exif", "lat": gps["lat"], "lon": gps["lon"],
                "alt": gps.get("alt"), "place": place, "confidence": "exact"}

    cfg = core.cfg()
    if not brain.ready(cfg):
        return {"source": "none", "error": "no exif gps and no ai key to read the image"}
    import base64
    try:
        ans = await brain.chat(cfg,
            "You geolocate photos. Reply with JSON only.",
            "Look at this photo and estimate where it was taken. "
            'Return JSON: {"place":"city, country or landmark","lat":0.0,"lon":0.0,'
            '"confidence":"low|medium|high","why":"one line of visual evidence"}. '
            "If you cannot tell, set place empty and confidence low.\n\n"
            "Image (base64, may be large): " + base64.b64encode(raw).decode()[:200000],
            temp=0.2, timeout=60)
    except Exception as ex:
        return {"source": "none", "error": type(ex).__name__}

    import json as _j
    guess = {}
    try:
        a = ans.find("{")
        z = ans.rfind("}") + 1
        guess = _j.loads(ans[a:z])
    except Exception:
        guess = {}
    lat, lon = guess.get("lat"), guess.get("lon")
    place = guess.get("place") or ""
    if (not lat or not lon) and place:
        try:
            async with collectors.mkcl({}, 15) as c:
                r = await c.get("https://nominatim.openstreetmap.org/search",
                                params={"q": place, "format": "json", "limit": 1},
                                headers={"User-Agent": "shadow-osint"})
            j = r.json()
            if j:
                lat, lon = float(j[0]["lat"]), float(j[0]["lon"])
                place = j[0].get("display_name", place)
        except Exception:
            pass
    return {"source": "vision", "lat": lat, "lon": lon, "place": place,
            "confidence": guess.get("confidence", "low"),
            "why": guess.get("why", ""), "raw": (ans or "")[:300]}


@app.get("/api/geo/search")
async def geo_search(req: Request, q: str):
    need(req)
    try:
        async with collectors.mkcl({}, 15) as c:
            r = await c.get("https://nominatim.openstreetmap.org/search",
                            params={"q": q, "format": "json", "limit": 1},
                            headers={"User-Agent": "shadow-osint"})
        j = r.json()
        if not j:
            return {"error": "not found"}
        return {"name": j[0].get("display_name"), "lat": j[0].get("lat"), "lon": j[0].get("lon")}
    except Exception as ex:
        return {"error": str(ex)[:100]}


@app.get("/api/geo/reverse")
async def geo_rev(req: Request, lat: float, lon: float):
    need(req)
    try:
        async with collectors.mkcl({}, 15) as c:
            r = await c.get("https://nominatim.openstreetmap.org/reverse",
                            params={"lat": lat, "lon": lon, "format": "json"},
                            headers={"User-Agent": "shadow-osint"})
        j = r.json()
        if not j or not j.get("display_name"):
            return {"error": "no place found for these coordinates"}
        return {"place": j.get("display_name"), "address": j.get("address")}
    except Exception as ex:
        return {"error": f"geocoder blocked: {type(ex).__name__}"}


@app.get("/api/image/engine")
async def img_engine(req: Request, engine: str, url: str):
    need(req)
    cfg = core.cfg()
    try:
        out = await asyncio.wait_for(
            collectors.image_engine(engine, url, cfg, Quiet()), 90)
    except Exception as ex:
        return {"engine": engine, "error": f"{type(ex).__name__}", "rows": [], "images": []}
    rows, res, imgs, err = (list(out) + ["", ""])[:4] if len(out) == 4 else (out[0], out[1], out[2], "")
    manual = out[4] if len(out) > 4 else ""
    return {"engine": engine, "url": res, "rows": (rows or [])[:25],
            "images": (imgs or [])[:24], "error": err or "", "open": manual}


@app.post("/api/auto-recon")
async def auto_recon(req: Request):
    need(req)
    b = await req.json()
    tgt = (b.get("target") or "").strip()
    if not tgt:
        raise HTTPException(400, "target required")
    jid = uuid.uuid4().hex[:12]
    JOBS[jid] = {"id": jid, "kind": "auto_recon", "target": tgt, "status": "run",
                 "pct": 2, "note": "chain starting", "log": [], "ts": time.time(), "data": {}}
    try:
        await asyncio.wait_for(run_job(jid, "auto_recon", tgt, False), 280)
    except Exception as ex:
        JOBS[jid]["status"] = "fail"
        JOBS[jid]["pct"] = 100
        JOBS[jid]["note"] = type(ex).__name__
    return {"id": jid, "status": JOBS[jid]["status"]}


@app.get("/api/report/pdf")
async def report_pdf(req: Request, scan: str):
    need(req)
    d = await get_scan(scan, req)
    cfg = core.cfg()
    path = os.path.join(core.BASE, f"shadow_{scan}.pdf")
    try:
        from report import pdf_dossier
        pdf_dossier(path, d, cfg)
    except Exception as ex:
        raise HTTPException(500, f"pdf failed: {type(ex).__name__}: {ex}")
    return FileResponse(path, media_type="application/pdf",
                        filename=f"shadow_{scan}.pdf")


@app.get("/api/graph")
async def graph_view(req: Request, q: str = "", node: int = 0):
    need(req)
    if node:
        return {"node": graph.get_node(node), "neighbors": graph.neighbors(node),
                "evidence": graph.node_evidence(node)}
    if q:
        return {"nodes": graph.find_nodes(q), "stats": graph.stats()}
    return {**graph.graph_json(), "stats": graph.stats()}


@app.post("/api/graph/expand")
async def graph_expand(req: Request):
    need(req)
    b = await req.json()
    seed = (b.get("seed") or "").strip()
    if not seed:
        raise HTTPException(400, "seed required")
    budget = int(b.get("budget") or 6)
    jid = uuid.uuid4().hex[:12]
    JOBS[jid] = {"id": jid, "kind": "pivot", "target": seed, "status": "run",
                 "pct": 2, "note": "seeding graph", "log": [], "ts": time.time(), "data": {}}

    async def run_pivot():
        st = State(jid)
        cfg = core.cfg()
        try:
            out = await frontier.expand(seed, cfg, st, budget=min(max(budget, 1), 12))
            JOBS[jid]["data"] = out
            JOBS[jid]["status"] = "done"
            JOBS[jid]["pct"] = 100
            JOBS[jid]["note"] = f"{out['nodes_seen']} nodes walked"
        except Exception as ex:
            JOBS[jid]["status"] = "fail"
            JOBS[jid]["note"] = type(ex).__name__
            JOBS[jid]["pct"] = 100
    asyncio.create_task(run_pivot())
    return {"id": jid}


@app.get("/api/cases")
async def cases_list(req: Request):
    need(req)
    c = core.db()
    rows = c.execute("select cs.*, (select count(*) from case_nodes where case_id=cs.id) n "
                     "from cases cs order by created desc").fetchall()
    c.close()
    return [dict(r) for r in rows]


@app.post("/api/cases")
async def case_new(req: Request):
    need(req)
    b = await req.json()
    name = (b.get("name") or "").strip()[:80] or "untitled case"
    c = core.db()
    cur = c.execute("insert into cases(name,note,created) values(?,?,?)",
                    (name, (b.get("note") or "")[:300], time.time()))
    cid = cur.lastrowid
    c.commit()
    c.close()
    core.audit(core.get_name(), "case.create", name)
    return {"id": cid, "name": name}


@app.get("/api/cases/{cid}")
async def case_get(cid: int, req: Request):
    need(req)
    c = core.db()
    cs = c.execute("select * from cases where id=?", (cid,)).fetchone()
    if not cs:
        c.close()
        raise HTTPException(404, "no case")
    nodes = c.execute("select n.id,n.type,n.value,n.confidence from nodes n "
                      "join case_nodes cn on cn.node_id=n.id where cn.case_id=? "
                      "order by n.confidence desc limit 300", (cid,)).fetchall()
    scans = c.execute("select id,kind,target,status,ts from scans where case_id=? "
                      "order by ts desc limit 100", (cid,)).fetchall()
    c.close()
    return {"case": dict(cs), "nodes": [dict(r) for r in nodes],
            "scans": [dict(r) for r in scans]}


@app.delete("/api/cases/{cid}")
async def case_del(cid: int, req: Request):
    need(req)
    c = core.db()
    c.execute("delete from cases where id=?", (cid,))
    c.execute("delete from case_nodes where case_id=?", (cid,))
    c.commit()
    c.close()
    return {"ok": True}


@app.get("/api/watch")
async def watch_list(req: Request):
    need(req)
    c = core.db()
    rows = c.execute("select * from watch order by id desc").fetchall()
    c.close()
    return [dict(r) for r in rows]


@app.post("/api/watch")
async def watch_add(req: Request):
    need(req)
    b = await req.json()
    kind = (b.get("kind") or "username").strip()
    target = (b.get("target") or "").strip()
    if not target:
        raise HTTPException(400, "target required")
    hours = float(b.get("every_hours") or 24)
    c = core.db()
    c.execute("insert into watch(kind,target,every_hours,active) values(?,?,?,1)",
              (kind, target, hours))
    c.commit()
    c.close()
    return {"ok": True}


@app.delete("/api/watch/{wid}")
async def watch_del(wid: int, req: Request):
    need(req)
    c = core.db()
    c.execute("delete from watch where id=?", (wid,))
    c.commit()
    c.close()
    return {"ok": True}


@app.post("/api/watch/tick")
async def watch_tick_now(req: Request):
    need(req)
    fired = await frontier.watch_tick(core.cfg())
    return {"fired": fired}


@app.get("/api/notifications")
async def notif(req: Request):
    need(req)
    c = core.db()
    rows = c.execute("select * from notifications order by id desc limit 30").fetchall()
    c.close()
    return [dict(r) for r in rows]


@app.get("/api/plugins")
async def plugin_list(req: Request):
    need(req)
    return plugins.describe()


@app.post("/api/plugin/run")
async def plugin_run(req: Request):
    need(req)
    b = await req.json()
    pid = (b.get("id") or "").strip()
    target = (b.get("target") or "").strip()
    jid = uuid.uuid4().hex[:12]
    JOBS[jid] = {"id": jid, "kind": "plugin:" + pid, "target": target, "status": "run",
                 "pct": 5, "note": "running plugin", "log": [], "ts": time.time(), "data": {}}
    res = await plugins.run(pid, target, core.cfg(), State(jid))
    JOBS[jid]["data"] = {"blocks": res.get("blocks", []), "summary": summarize(res.get("blocks", []))}
    try:
        graph.ingest(jid, "plugin", target, res.get("blocks", []))
    except Exception:
        pass
    JOBS[jid]["status"] = "done"
    JOBS[jid]["pct"] = 100
    JOBS[jid]["note"] = "plugin done"
    save(jid, "plugin:" + pid, target, "done", JOBS[jid]["data"])
    return {"id": jid}


@app.get("/api/users")
async def users_list(req: Request):
    need(req)
    c = core.db()
    rows = c.execute("select name,role,created from users order by id").fetchall()
    c.close()
    return [dict(r) for r in rows]


@app.get("/api/audit")
async def audit_list(req: Request):
    need(req)
    c = core.db()
    rows = c.execute("select who,action,detail,ts from audit order by id desc limit 100").fetchall()
    c.close()
    return [dict(r) for r in rows]


@app.post("/api/proxies/test")
async def proxies_test(req: Request):
    need(req)
    cfg = core.cfg()
    out = []
    px = (cfg.get("proxy_url") or "").strip()
    if px:
        try:
            async with httpx.AsyncClient(timeout=12, proxy=px) as c:
                r = await c.get("https://api.ipify.org?format=json")
            out.append({"proxy": px, "ok": r.status_code == 200, "exit": collectors.jget(r).get("ip", "")})
        except Exception as ex:
            out.append({"proxy": px, "ok": False, "exit": type(ex).__name__})
    if collectors.tor_addr(cfg):
        try:
            async with collectors.torcl(cfg, 20) as c:
                r = await c.get("https://check.torproject.org/api/ip")
            out.append({"proxy": "tor", "ok": True, "exit": collectors.jget(r).get("IP", "")})
        except Exception as ex:
            out.append({"proxy": "tor", "ok": False, "exit": type(ex).__name__})
    return {"proxies": out}


@app.get("/api/health")
async def health():
    return {"ok": True, "shadow": core.SHADOW, "jobs": len(JOBS)}


@app.get("/")
async def index():
    return FileResponse(os.path.join(WEB, "index.html"))


app.mount("/static", StaticFiles(directory=WEB), name="static")


def _shutdown(sig, frame):
    try:
        print("\n  shutting down shadow osint", flush=True)
    except Exception:
        pass
    os._exit(0)


signal.signal(signal.SIGINT, _shutdown)
signal.signal(signal.SIGTERM, _shutdown)


if __name__ == "__main__":
    print(f"\n  {core.SHADOW}  {core.HANDLE}")
    print("  shadow osint live on http://127.0.0.1:1337\n")
    uvicorn.run(app, host="0.0.0.0", port=1337, log_level="warning",
                timeout_graceful_shutdown=2)
