import os
import json
import sqlite3
import hashlib
import secrets
import time
import json

VER = "2.0.0"
import time as _t
BUILD = __import__("hashlib").md5(
    (__import__("os").path.getmtime(__file__).__str__()).encode()
).hexdigest()[:6] + "-" + _t.strftime("%m%d%H%M")

SHADOW = "𝙎𝙃ΔDØW VØRTΞX"
HANDLE = "@officiall_Blackhat"
CRED = f"{SHADOW} {HANDLE}"

BASE = os.path.dirname(os.path.abspath(__file__))
DBPATH = os.path.join(BASE, "shadow.db")
UPLOADS = os.path.join(BASE, "uploads")

KEYS = (
    "llm_base", "llm_key", "llm_model",
    "shodan_key", "vt_key", "abuse_key", "greynoise_key",
    "ipinfo_token", "ipqs_key", "hibp_key", "hunter_key",
    "serpapi_key", "saucenao_key", "intelx_key", "tor_proxy",
    "apify_key", "yt_key", "rapidapi_key", "discord_token",
    "etherscan_key", "numverify_key",
    "leakcheck_key", "dehashed_key", "dehashed_user", "leakosint_key",
    "breachdir_key",
    "telegram_api_url", "telegram_api_key",
    "instagram_api_url", "instagram_api_key",
    "facebook_api_url", "facebook_api_key",
    "tiktok_api_url", "tiktok_api_key",
    "whatsapp_api_url", "whatsapp_api_key",
    "custom_api_url", "custom_api_key",
    "phone_region", "face_engine", "custom_apis", "instagram_session",
    "totp_secret", "ghost_mode", "ghost_delay", "proxy_url", "github_token",
)

SEED = {
    "llm_base": "https://opencode.ai/zen/go/v1",
    "llm_model": "deepseek-v4.1-flash",
    "llm_key": "",
}


def seed_defaults(force=False):
    c = db()
    cur = {r["k"]: r["v"] for r in c.execute("select k,v from cfg").fetchall()}
    c.close()
    put = {}
    for k, v in SEED.items():
        if not v:
            continue
        if force or not cur.get(k):
            put[k] = v
    if put:
        save_cfg(put)
    return list(put.keys())


def db():
    c = sqlite3.connect(DBPATH, timeout=20, check_same_thread=False)
    c.row_factory = sqlite3.Row
    try:
        c.execute("pragma journal_mode=wal")
        c.execute("pragma busy_timeout=20000")
        c.execute("pragma synchronous=normal")
    except Exception:
        pass
    return c


def load_local():
    p = os.path.join(BASE, "local.json")
    if not os.path.exists(p):
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if k in KEYS and v}
    except Exception:
        return {}


def boot():
    os.makedirs(UPLOADS, exist_ok=True)
    c = db()
    c.executescript(
        """
        create table if not exists op(
            id integer primary key, name text, ts real
        );
        create table if not exists cfg(k text primary key, v text);
        create table if not exists scans(
            id text primary key, kind text, target text, status text,
            ts real, data text
        );
        create table if not exists sess(tok text primary key, uid integer, exp real);
        create table if not exists chat(
            id integer primary key autoincrement, role text, content text, ts real
        );
        create table if not exists findings(
            id integer primary key autoincrement, scan_id text, kind text, target text,
            k text, v text, ts real
        );
        create index if not exists findings_scan on findings(scan_id);
        create table if not exists nodes(
            id integer primary key autoincrement, type text, value text, label text,
            confidence real default 0.5, first_seen real, last_seen real,
            unique(type,value)
        );
        create table if not exists edges(
            id integer primary key autoincrement, src integer, dst integer, rel text,
            confidence real default 0.5, source text, ts real,
            unique(src,dst,rel)
        );
        create table if not exists evidence(
            id integer primary key autoincrement, node_id integer, url text, sha text,
            note text, ts real
        );
        create table if not exists cases(
            id integer primary key autoincrement, name text, note text, created real
        );
        create table if not exists case_nodes(
            case_id integer, node_id integer, ts real, primary key(case_id,node_id)
        );
        create table if not exists watch(
            id integer primary key autoincrement, kind text, target text,
            every_hours real default 24, last_run real, last_sig text, active integer default 1
        );
        create table if not exists notifications(
            id integer primary key autoincrement, text text, ts real, seen integer default 0
        );
        create table if not exists users(
            id integer primary key autoincrement, name text unique, role text default 'operator',
            created real
        );
        create table if not exists audit(
            id integer primary key autoincrement, who text, action text, detail text, ts real
        );
        create index if not exists edges_src on edges(src);
        create index if not exists edges_dst on edges(dst);
        """
    )
    c.commit()
    try:
        c.execute("alter table op add column name text")
        c.commit()
    except Exception:
        pass
    try:
        c.execute("update op set name='operator' where name is null or name=''")
        c.commit()
    except Exception:
        pass
    c.close()
    try:
        c = db()
        cols = [r["name"] for r in c.execute("pragma table_info(scans)").fetchall()]
        if "case_id" not in cols:
            c.execute("alter table scans add column case_id integer")
        c.commit()
        c.close()
    except Exception:
        pass
    local = load_local()
    if local:
        save_cfg(local)


def set_name(name, seed=False):
    c = db()
    c.execute("delete from op")
    c.execute("insert into op(name,ts) values(?,?)", (name, time.time()))
    c.commit()
    c.close()
    if seed:
        for k, v in SEED.items():
            if v:
                save_cfg({k: v})


def get_name():
    c = db()
    r = c.execute("select name from op limit 1").fetchone()
    c.close()
    return (r["name"] if r and r["name"] else "operator")


def hpw(pw, salt):
    return hashlib.scrypt(
        pw.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32
    ).hex()


def has_op():
    c = db()
    r = c.execute("select count(*) n from op").fetchone()["n"]
    c.close()
    return r > 0


def make_recovery():
    raw = "-".join(secrets.token_hex(2).upper() for _ in range(4))
    return raw


def set_pw(pw, recovery=None):
    salt = secrets.token_hex(16)
    rec = recovery or make_recovery()
    rsalt = secrets.token_hex(16)
    c = db()
    c.execute("delete from op")
    c.execute("insert into op(pw,salt,rec,rec_salt,ts) values(?,?,?,?,?)",
              (hpw(pw, salt), salt, hpw(rec, rsalt), rsalt, time.time()))
    c.commit()
    c.close()
    for k, v in SEED.items():
        if v:
            save_cfg({k: v})
    return rec


def check_pw(pw):
    c = db()
    r = c.execute("select * from op limit 1").fetchone()
    c.close()
    if not r:
        return False
    return secrets.compare_digest(hpw(pw, r["salt"]), r["pw"])


def check_recovery(code):
    c = db()
    r = c.execute("select * from op limit 1").fetchone()
    c.close()
    if not r or not r["rec"]:
        return False
    norm = code.strip().upper().replace(" ", "")
    return secrets.compare_digest(hpw(norm, r["rec_salt"]), r["rec"])


def new_sess(uid=1):
    tok = secrets.token_urlsafe(32)
    c = db()
    c.execute("insert into sess(tok,uid,exp) values(?,?,?)", (tok, uid, time.time() + 86400 * 14))
    c.commit()
    c.close()
    return tok


def live_sess(tok):
    if not tok:
        return False
    c = db()
    r = c.execute("select exp from sess where tok=?", (tok,)).fetchone()
    c.close()
    return bool(r and r["exp"] > time.time())


def kill_sess(tok):
    c = db()
    c.execute("delete from sess where tok=?", (tok,))
    c.commit()
    c.close()


def wipe():
    c = db()
    c.executescript("delete from op; delete from cfg; delete from scans; delete from sess;")
    c.commit()
    c.close()


def cfg():
    c = db()
    rows = c.execute("select k,v from cfg").fetchall()
    c.close()
    return {r["k"]: r["v"] for r in rows}


def save_cfg(d):
    c = db()
    for k, v in d.items():
        if k not in KEYS:
            continue
        if v is None:
            continue
        c.execute("insert into cfg(k,v) values(?,?) on conflict(k) do update set v=excluded.v", (k, str(v)))
    c.commit()
    c.close()


def mask(d):
    out = {}
    for k in KEYS:
        v = d.get(k, "")
        if k.endswith("key") or k.endswith("token") or k.endswith("_api_key"):
            out[k] = ("•" * 6 + v[-4:]) if v else ""
        else:
            out[k] = v
    return out


PRESETS = [
    {"id": "opencode_go", "label": "OpenCode Go", "base": "https://opencode.ai/zen/go/v1", "model": "deepseek-v4.1-flash"},
    {"id": "opencode_zen", "label": "OpenCode Zen", "base": "https://opencode.ai/zen/v1", "model": "deepseek-v4.1-flash"},
    {"id": "deepseek", "label": "DeepSeek", "base": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    {"id": "openai", "label": "OpenAI", "base": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    {"id": "openrouter", "label": "OpenRouter", "base": "https://openrouter.ai/api/v1", "model": "openai/gpt-4o-mini"},
    {"id": "groq", "label": "Groq", "base": "https://api.groq.com/openai/v1", "model": "llama-3.3-70b-versatile"},
    {"id": "cerebras", "label": "Cerebras", "base": "https://api.cerebras.ai/v1", "model": "llama3.3-70b"},
    {"id": "mistral", "label": "Mistral", "base": "https://api.mistral.ai/v1", "model": "mistral-large-latest"},
    {"id": "together", "label": "Together", "base": "https://api.together.xyz/v1", "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo"},
    {"id": "fireworks", "label": "Fireworks", "base": "https://api.fireworks.ai/inference/v1", "model": "accounts/fireworks/models/llama-v3p3-70b-instruct"},
    {"id": "deepinfra", "label": "DeepInfra", "base": "https://api.deepinfra.com/v1/openai", "model": "meta-llama/Llama-3.3-70B-Instruct"},
    {"id": "xai", "label": "xAI", "base": "https://api.x.ai/v1", "model": "grok-2-latest"},
    {"id": "moonshot", "label": "Moonshot", "base": "https://api.moonshot.cn/v1", "model": "moonshot-v1-8k"},
    {"id": "nvidia", "label": "NVIDIA NIM", "base": "https://integrate.api.nvidia.com/v1", "model": "meta/llama-3.3-70b-instruct"},
    {"id": "ollama", "label": "Ollama (local)", "base": "http://localhost:11434/v1", "model": "llama3.1"},
    {"id": "lmstudio", "label": "LM Studio (local)", "base": "http://localhost:1234/v1", "model": "local-model"},
]

REGIONS = [
    ("ALL", "all regions"), ("US", "united states"), ("GB", "england / uk"),
    ("IN", "india"), ("PK", "pakistan"), ("AF", "afghanistan"), ("AE", "uae"),
    ("SA", "saudi arabia"), ("TR", "turkey"), ("IR", "iran"), ("DE", "germany"),
    ("FR", "france"), ("NL", "netherlands"), ("ES", "spain"), ("IT", "italy"),
    ("RU", "russia"), ("UA", "ukraine"), ("PL", "poland"), ("RO", "romania"),
    ("CN", "china"), ("JP", "japan"), ("KR", "south korea"), ("ID", "indonesia"),
    ("MY", "malaysia"), ("PH", "philippines"), ("SG", "singapore"), ("TH", "thailand"),
    ("VN", "vietnam"), ("BD", "bangladesh"), ("NG", "nigeria"), ("KE", "kenya"),
    ("ZA", "south africa"), ("EG", "egypt"), ("MA", "morocco"), ("BR", "brazil"),
    ("MX", "mexico"), ("AR", "argentina"), ("CA", "canada"), ("AU", "australia"),
]

SCHEMA = [
    {"g": "ai", "title": "AI / LLM", "desc": "the agent brain, dossiers, pivots, vision", "items": [
        {"k": "llm_base", "l": "Base URL", "h": "any openai-compatible endpoint", "ph": "https://api.deepseek.com/v1"},
        {"k": "llm_key", "l": "API key", "h": "gateway token", "ph": "sk-...", "s": 1},
        {"k": "llm_model", "l": "Model", "h": "model id", "ph": "deepseek-chat"},
    ]},
    {"g": "third", "title": "Third-party APIs", "desc": "bring your own telegram / instagram / facebook / tiktok / whatsapp lookup api — the agent will call them", "items": [
        {"k": "telegram_api_url", "l": "Telegram API URL", "h": "use {q} for the handle, {key} for the key", "ph": "https://your-api.com/tg?u={q}&k={key}"},
        {"k": "telegram_api_key", "l": "Telegram API key", "h": "", "ph": "", "s": 1},
        {"k": "instagram_api_url", "l": "Instagram API URL", "h": "use {q} / {key}", "ph": "https://your-api.com/ig?u={q}"},
        {"k": "instagram_api_key", "l": "Instagram API key", "h": "", "ph": "", "s": 1},
        {"k": "facebook_api_url", "l": "Facebook API URL", "h": "use {q} / {key}", "ph": ""},
        {"k": "facebook_api_key", "l": "Facebook API key", "h": "", "ph": "", "s": 1},
        {"k": "tiktok_api_url", "l": "TikTok API URL", "h": "use {q} / {key}", "ph": ""},
        {"k": "tiktok_api_key", "l": "TikTok API key", "h": "", "ph": "", "s": 1},
        {"k": "whatsapp_api_url", "l": "WhatsApp API URL", "h": "number lookup api", "ph": ""},
        {"k": "whatsapp_api_key", "l": "WhatsApp API key", "h": "", "ph": "", "s": 1},
        {"k": "custom_api_url", "l": "Custom API URL", "h": "any endpoint, {q} + {key}", "ph": "https://api.example.com/search?q={q}&key={key}"},
        {"k": "custom_api_key", "l": "Custom API key", "h": "", "ph": "", "s": 1},
        {"k": "instagram_session", "l": "Instagram sessionid", "h": "free read: log in on your browser → devtools → cookies → sessionid", "ph": "123456%3A...", "s": 1},
        {"k": "custom_apis", "l": "Custom API list", "h": 'JSON: [{"name":"tg2num","url":"https://x.com/?q={q}&k={key}","key":"...","note":"telegram username to phone"}]. the agent reads the note and uses the right one for the lead.', "ph": "[]"},
        {"k": "phone_region", "l": "Phone region", "h": "formatting + carrier defaults", "ph": "US", "opts": [r[0] for r in REGIONS]},
        {"k": "face_engine", "l": "Face engine", "h": "primary face match engine", "ph": "yandex", "opts": ["yandex", "google", "bing", "tineye", "pimeyes", "facecheck", "lenso"]},
    ]},
    {"g": "social", "title": "Social & content", "desc": "posts, reels, videos, comments", "items": [
        {"k": "apify_key", "l": "Apify token", "h": "tiktok + instagram posts, reels and comments", "ph": "apify_api_...", "s": 1, "u": "https://console.apify.com/account/integrations"},
        {"k": "yt_key", "l": "YouTube Data API", "h": "videos, stats and top comments", "ph": "AIza...", "s": 1, "u": "https://console.cloud.google.com/apis/credentials"},
        {"k": "github_token", "l": "GitHub token", "h": "email → account lookup via search api (free)", "ph": "ghp_...", "s": 1, "u": "https://github.com/settings/tokens"},
        {"k": "discord_token", "l": "Discord bot token", "h": "user id lookup", "ph": "", "s": 1, "u": "https://discord.com/developers/applications"},
    ]},
    {"g": "leaks", "title": "Leak databases", "desc": "the part that actually finds dumps", "items": [
        {"k": "leakcheck_key", "l": "LeakCheck", "h": "email, phone, handle, domain leaks", "ph": "", "s": 1, "u": "https://leakcheck.io/"},
        {"k": "dehashed_key", "l": "DeHashed API key", "h": "breach records, need email below", "ph": "", "s": 1, "u": "https://www.dehashed.com/profile"},
        {"k": "dehashed_user", "l": "DeHashed email", "h": "the login email on your account", "ph": "you@mail.com"},
        {"k": "leakosint_key", "l": "LeakOSINT", "h": "combo lists, big coverage", "ph": "", "s": 1, "u": "https://leakosint.com/"},
        {"k": "intelx_key", "l": "Intelligence X", "h": "leaks, pastes and darkweb index", "ph": "", "s": 1, "u": "https://intelx.io/account?tab=developer"},
        {"k": "hibp_key", "l": "Have I Been Pwned", "h": "breach check by email", "ph": "", "s": 1, "u": "https://haveibeenpwned.com/API/Key"},
        {"k": "breachdir_key", "l": "BreachDirectory (RapidAPI)", "h": "email and phone breaches", "ph": "", "s": 1, "u": "https://rapidapi.com/rohan-paul/api/breachdirectory"},
    ]},
    {"g": "infra", "title": "Infrastructure", "desc": "ip, asn, reputation, exposure", "items": [
        {"k": "shodan_key", "l": "Shodan", "h": "open ports, services, vulns", "ph": "", "s": 1, "u": "https://account.shodan.io/"},
        {"k": "vt_key", "l": "VirusTotal", "h": "ip reputation", "ph": "", "s": 1, "u": "https://www.virustotal.com/gui/my-apikey"},
        {"k": "abuse_key", "l": "AbuseIPDB", "h": "abuse reports", "ph": "", "s": 1, "u": "https://www.abuseipdb.com/account/api"},
        {"k": "greynoise_key", "l": "GreyNoise", "h": "scanner classification", "ph": "", "s": 1, "u": "https://viz.greynoise.io/account/"},
        {"k": "ipinfo_token", "l": "IPinfo", "h": "asn + hostname", "ph": "", "s": 1, "u": "https://ipinfo.io/account/token"},
        {"k": "ipqs_key", "l": "IPQualityScore", "h": "ip + phone fraud", "ph": "", "s": 1, "u": "https://www.ipqualityscore.com/user/settings"},
        {"k": "hunter_key", "l": "Hunter.io", "h": "email verification", "ph": "", "s": 1, "u": "https://hunter.io/api-keys"},
        {"k": "numverify_key", "l": "Numverify", "h": "carrier + line type", "ph": "", "s": 1, "u": "https://numverify.com/"},
    ]},
    {"g": "media", "title": "Media & search", "desc": "reverse image and wallet lookups", "items": [
        {"k": "serpapi_key", "l": "SerpAPI", "h": "google lens + web search", "ph": "", "s": 1, "u": "https://serpapi.com/manage-api-key"},
        {"k": "saucenao_key", "l": "SauceNAO", "h": "anime / art source", "ph": "", "s": 1, "u": "https://saucenao.com/user.php"},
        {"k": "etherscan_key", "l": "Etherscan", "h": "ethereum wallet", "ph": "", "s": 1, "u": "https://etherscan.io/myapikey"},
    ]},
    {"g": "net", "title": "Network", "desc": "tor routing for darkweb", "items": [
        {"k": "tor_proxy", "l": "Tor SOCKS proxy", "h": "auto-detects local 9050 if empty", "ph": "socks5h://127.0.0.1:9050"},
        {"k": "proxy_url", "l": "HTTP proxy", "h": "optional egress proxy for clearnet scans", "ph": "http://user:pass@host:port"},
        {"k": "ghost_mode", "l": "Ghost mode", "h": "rotating UA + jitter delay (slower, harder to rate-limit)", "ph": "off", "opts": ["off", "on"]},
        {"k": "ghost_delay", "l": "Ghost jitter (seconds)", "h": "max random pause per request", "ph": "0.45"},
    ]},
]


# ---------- totp (2fa) ----------
import base64 as _b64
import hmac as _hmac


def totp_new():
    raw = secrets.token_bytes(20)
    return _b64.b32encode(raw).decode().rstrip("=")


def totp_code(secret, step=30, digits=6, offset=0):
    key = _b64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8))
    counter = int(time.time() // step) + offset
    msg = counter.to_bytes(8, "big")
    h = _hmac.new(key, msg, "sha1").digest()
    o = h[-1] & 0x0F
    v = (int.from_bytes(h[o:o + 4], "big") & 0x7FFFFFFF) % (10 ** digits)
    return str(v).zfill(digits)


def totp_ok(secret, code, window=1):
    code = (code or "").strip().replace(" ", "")
    if not secret or not code.isdigit():
        return False
    for off in range(-window, window + 1):
        if secrets.compare_digest(totp_code(secret, offset=off), code):
            return True
    return False


def totp_enabled():
    return bool((cfg().get("totp_secret") or "").strip())


def save_findings(scan_id, kind, target, rows):
    if not rows:
        return 0
    c = db()
    n = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        for k, v in r.items():
            if v in (None, "", [], {}):
                continue
            c.execute("insert into findings(scan_id,kind,target,k,v,ts) values(?,?,?,?,?,?)",
                      (scan_id, kind, str(target)[:120], str(k)[:40], str(v)[:400], time.time()))
            n += 1
    c.commit()
    c.close()
    return n


def findings_for(scan_id):
    c = db()
    rows = c.execute("select kind,target,k,v from findings where scan_id=? order by id",
                     (scan_id,)).fetchall()
    c.close()
    return [dict(r) for r in rows]


def audit(who, action, detail=""):
    c = db()
    c.execute("insert into audit(who,action,detail,ts) values(?,?,?,?)",
              (str(who)[:60], str(action)[:60], str(detail)[:300], time.time()))
    c.commit()
    c.close()


def notify(text):
    c = db()
    c.execute("insert into notifications(text,ts) values(?,?)", (str(text)[:300], time.time()))
    c.commit()
    c.close()


def role_of(name):
    c = db()
    r = c.execute("select role from users where name=?", (name,)).fetchone()
    c.close()
    return r["role"] if r else "operator"


def ensure_user(name, role="operator"):
    c = db()
    try:
        c.execute("insert or ignore into users(name,role,created) values(?,?,?)",
                  (name, role, time.time()))
        c.commit()
    except Exception:
        pass
    c.close()
