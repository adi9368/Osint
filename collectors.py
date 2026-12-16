import asyncio
import base64
import hashlib
import json
import random
import re
import socket
import struct
import urllib.parse

import httpx

import brain
from data import P as _P, SOFT, DORKS

P = list({p[0]: p for p in _P}.values())

FAST = {
    "github", "gitlab", "reddit", "hackernews", "medium", "telegram", "instagram",
    "tiktok", "twitter", "youtube", "facebook", "twitch", "pinterest", "snapchat",
    "discord", "roblox", "steam", "soundcloud", "spotify", "linktr", "keybase",
    "gravatar", "aboutme", "behance", "dribbble", "deviantart", "flickr", "imgur",
    "npm", "pypi", "dockerhub", "kaggle", "huggingface", "replit", "codepen",
    "leetcode", "hackerrank", "chess", "lichess", "duolingo", "goodreads",
    "letterboxd", "trakt", "myanimelist", "anilist", "mastodon", "bluesky",
    "threads", "tumblr", "wordpress", "blogspot", "substack", "patreon", "kofi",
    "gumroad", "etsy", "ebay", "fiverr", "paypal", "venmo", "cashapp", "pastebin",
    "producthunt", "wikipedia", "stackoverflow", "gitbook", "notion", "vk", "weibo",
}

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edg/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
]


def ghost(cfg):
    return str(cfg.get("ghost_mode") or "off").lower() == "on"


def pick_ua(cfg):
    return random.choice(UA_POOL) if ghost(cfg) else UA


async def ghost_pause(cfg):
    if not ghost(cfg):
        return
    try:
        hi = float(cfg.get("ghost_delay") or 0.45)
    except Exception:
        hi = 0.45
    await asyncio.sleep(random.uniform(0.12, max(0.15, min(hi, 2.0))))

DISPO = ("mailinator", "guerrillamail", "10minutemail", "tempmail", "throwaway",
         "yopmail", "sharklasers", "trashmail", "getnada", "dispostable")
FREE = ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "aol.com",
        "proton.me", "protonmail.com", "icloud.com", "gmx.com", "yandex.com",
        "mail.ru", "zoho.com", "live.com", "me.com")
ROLE = ("admin", "info", "support", "sales", "contact", "root", "postmaster",
        "webmaster", "billing", "office", "hello", "team", "noreply", "no-reply")

NF = ("page not found", "user not found", "profile not found", "no such user",
      "doesn't exist", "does not exist", "couldn't find", "could not find",
      "this account doesn't", "account not found", "nothing here", "no user",
      "404 not found", "content unavailable", "profile unavailable",
      "this page isn't available", "this page is unavailable", "not found",
      "nobody on reddit", "page unavailable", "user does not exist")

HARD = {
    "github", "gitlab", "bitbucket", "codeberg", "sourceforge", "reddit",
    "hackernews", "lobsters", "devto", "hashnode", "medium", "wordpress",
    "blogspot", "wix", "weebly", "aboutme", "gravatar", "keybase", "linktr",
    "twitch", "youtube", "vimeo", "dailymotion", "soundcloud", "mixcloud",
    "bandcamp", "lastfm", "audiomack", "reverbnation", "spotify", "deezer",
    "flickr", "500px", "unsplash", "deviantart", "artstation", "behance",
    "dribbble", "furaffinity", "newgrounds", "giphy", "tenor", "goodreads",
    "letterboxd", "trakt", "myanimelist", "anilist", "animeplanet",
    "mangadex", "backloggd", "steam", "roblox", "minecraft", "chess",
    "lichess", "duolingo", "kaggle", "huggingface", "npm", "pypi",
    "rubygems", "crates", "dockerhub", "codepen", "jsfiddle", "replit",
    "glitch", "codesandbox", "stackblitz", "leetcode", "hackerrank",
    "codeforces", "topcoder", "hackerearth", "exercism", "codewars",
    "freecodecamp", "codecademy", "scratch", "khanacademy", "itchio",
    "pastebin", "producthunt", "indiehackers", "wikipedia", "wikihow",
    "openstreetmap", "stackoverflow", "habr",
}

AHMIA_ONION = "http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion/"
DDG_ONION = "https://duckduckgogg42xjoc72x3sjasowoarfbgcmvfimaftt6twagswzczad.onion/html/"
TORCH_ONION = "http://xmh57jrknzkhv6y3ls3ubitzfqnkrwxhopf5aygthi7d6rplyvk3noyd.onion/cgi-bin/omega/omega"


def mkcl(cfg, t=12, ua=None):
    px = (cfg.get("proxy_url") or "").strip()
    kw = dict(timeout=t, follow_redirects=True,
              headers={"User-Agent": ua or pick_ua(cfg), "Accept": "*/*",
                       "Accept-Language": "en-US,en;q=0.9"})
    if px:
        try:
            kw["proxy"] = px
        except Exception:
            pass
    return httpx.AsyncClient(**kw)


def tor_addr(cfg):
    p = (cfg.get("tor_proxy") or "").strip()
    if p:
        return p
    try:
        s = socket.create_connection(("127.0.0.1", 9050), 0.8)
        s.close()
        return "socks5h://127.0.0.1:9050"
    except Exception:
        pass
    try:
        s = socket.create_connection(("127.0.0.1", 9150), 0.8)
        s.close()
        return "socks5h://127.0.0.1:9150"
    except Exception:
        return ""


def torcl(cfg, t=45):
    addr = tor_addr(cfg)
    if not addr:
        return None
    return httpx.AsyncClient(
        proxy=addr, timeout=t, follow_redirects=True,
        headers={"User-Agent": UA, "Accept": "*/*"})


def jget(r):
    try:
        return r.json()
    except Exception:
        return {}


def html_unescape(x):
    import html as _h
    return _h.unescape(x)


def strip(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x or "")).strip()


def rows_of(d):
    out = []
    for k, v in d.items():
        if v is None or v == "" or v == [] or v == {}:
            continue
        if isinstance(v, list):
            if all(not isinstance(x, (dict, list)) for x in v):
                v = ", ".join(str(x) for x in v)
            else:
                v = json.dumps(v, ensure_ascii=False)
        elif isinstance(v, dict):
            v = json.dumps(v, ensure_ascii=False)
        out.append({"k": str(k), "v": str(v)})
    return out


def block(t, rows, note=""):
    return {"t": t, "rows": rows, "note": note}


def dorks(kind, val):
    return [x.format(u=val, e=val, ip=val, d=val) for x in DORKS.get(kind, [])]


# ---------- dns ----------

DOC = {"A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "PTR": 12, "MX": 15, "TXT": 16, "AAAA": 28}


def _enc(name):
    b = b""
    for part in name.rstrip(".").split("."):
        if part:
            b += bytes([len(part)]) + part.encode("latin-1")
    return b + b"\x00"


def _skip(d, o):
    while o < len(d):
        l = d[o]
        if l == 0:
            return o + 1
        if l & 0xC0 == 0xC0:
            return o + 2
        o += 1 + l
    return o


def _name(d, o, hops=0):
    parts = []
    while hops < 24 and o < len(d):
        hops += 1
        l = d[o]
        if l == 0:
            break
        if l & 0xC0 == 0xC0:
            if o + 1 >= len(d):
                break
            parts.append(_name(d, ((l & 0x3F) << 8) | d[o + 1], hops))
            break
        parts.append(d[o + 1:o + 1 + l].decode("latin-1", "replace"))
        o += 1 + l
    return ".".join([x for x in parts if x])


def _u16(d, o):
    return struct.unpack(">H", d[o:o + 2])[0]


def _wire(qname, qtype):
    tid = random.randint(0, 65535)
    msg = struct.pack(">HHHHHH", tid, 0x0100, 1, 0, 0, 0) + _enc(qname)
    return tid, msg + struct.pack(">HH", qtype, 1)


def _parse(d, tid):
    if len(d) < 12 or _u16(d, 0) != tid:
        return []
    an = _u16(d, 6)
    o = _skip(d, 12) + 4
    out = []
    for _ in range(an):
        if o >= len(d):
            break
        o = _skip(d, o)
        if o + 10 > len(d):
            break
        typ, cls, ttl, rdlen = struct.unpack(">HHIH", d[o:o + 10])
        base = o + 10
        rd = d[base:base + rdlen]
        o = base + rdlen
        try:
            if typ == 1 and len(rd) == 4:
                out.append(socket.inet_ntoa(rd))
            elif typ == 28 and len(rd) == 16:
                out.append(socket.inet_ntop(socket.AF_INET6, rd))
            elif typ in (2, 5, 12):
                out.append(_name(d, base).rstrip("."))
            elif typ == 15:
                out.append(f"{_u16(rd, 0)} {_name(d, base + 2).rstrip('.')}")
            elif typ == 16:
                txt, i = [], 0
                while i < len(rd):
                    ln = rd[i]
                    txt.append(rd[i + 1:i + 1 + ln].decode("latin-1", "replace"))
                    i += 1 + ln
                out.append("".join(txt))
            elif typ == 6:
                out.append(_name(d, base).rstrip("."))
        except Exception:
            continue
    return out


def _dns_raw(name, typ):
    tid, msg = _wire(name, DOC.get(typ, 1))
    for srv in ("8.8.8.8", "1.1.1.1", "9.9.9.9"):
        s = None
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(3.5)
            s.sendto(msg, (srv, 53))
            data, _ = s.recvfrom(8192)
            got = _parse(data, tid)
            if got:
                return got
        except Exception:
            continue
        finally:
            if s:
                s.close()
    return []


async def dns(name, typ, cfg):
    vals = await asyncio.to_thread(_dns_raw, name, typ)
    if vals:
        return vals
    if typ in ("A", "AAAA"):
        try:
            fam = socket.AF_INET if typ == "A" else socket.AF_INET6
            info = await asyncio.to_thread(socket.getaddrinfo, name, None, fam)
            return sorted({x[4][0] for x in info})
        except Exception:
            pass
    return []


# ---------- username ----------

async def sp_telegram(cl, u):
    r = await cl.get(f"https://t.me/{u}")
    b = r.text
    if "tgme_page_title" in b:
        m = re.search(r'<meta property="og:title" content="([^"]*)"', b)
        d = re.search(r'<meta property="og:description" content="([^"]*)"', b)
        return True, {"name": strip(m.group(1)) if m else u,
                      "bio": strip(d.group(1))[:120] if d else ""}
    return False, {}


async def sp_tiktok(cl, u):
    try:
        r = await cl.get("https://www.tiktok.com/oembed", params={"url": f"https://www.tiktok.com/@{u}"})
        if r.status_code == 200:
            j = jget(r)
            if j.get("author_name"):
                return True, {"name": j.get("author_name"),
                              "avatar": j.get("thumbnail_url", "")}
        if r.status_code in (400, 404):
            return False, {}
    except Exception:
        pass
    r = await cl.get(f"https://www.tiktok.com/@{u}")
    if '"uniqueId":"%s"' % u in r.text and "couldn't find this account" not in r.text.lower():
        return True, {}
    if "couldn't find this account" in r.text.lower() or r.status_code == 404:
        return False, {}
    ok, info = await sp_tiktok_mirror(cl, u)
    if ok is True:
        return True, info
    if ok is False:
        return False, {}
    return None, {}


async def sp_instagram(cl, u):
    try:
        r = await cl.get("https://i.instagram.com/api/v1/users/web_profile_info/",
                         params={"username": u},
                         headers={"x-ig-app-id": "936619743392459"})
        if r.status_code == 200:
            us = (jget(r).get("data") or {}).get("user") or {}
            if us.get("username"):
                return True, {"name": us.get("full_name"),
                              "followers": (us.get("edge_followed_by") or {}).get("count"),
                              "posts": (us.get("edge_owner_to_timeline_media") or {}).get("count"),
                              "bio": (us.get("biography") or "")[:120],
                              "private": us.get("is_private")}
    except Exception:
        pass
    r = await cl.get(f"https://www.instagram.com/{u}/")
    low = r.text.lower()
    if "sorry, this page isn't available" in low:
        return False, {}
    ok, info = await sp_instagram_mirror(cl, u)
    if ok is True:
        return True, info
    if ok is False:
        return False, {}
    return None, {}


async def sp_github(cl, u):
    r = await cl.get(f"https://api.github.com/users/{u}")
    if r.status_code == 200:
        j = jget(r)
        return True, {"name": j.get("name"), "company": j.get("company"),
                      "repos": j.get("public_repos"), "followers": j.get("followers"),
                      "created": (j.get("created_at") or "")[:10],
                      "bio": (j.get("bio") or "")[:100]}
    if r.status_code == 404:
        return False, {}
    return None, {}


async def sp_reddit(cl, u):
    r = await cl.get(f"https://www.reddit.com/user/{u}/about.json",
                     headers={"User-Agent": "shadow-osint/1.0"})
    j = jget(r)
    if r.status_code == 200 and j.get("data"):
        d = j["data"]
        if d.get("name"):
            return True, {"karma": d.get("total_karma"),
                          "created": d.get("created_utc")}
    if r.status_code == 404:
        return False, {}
    return None, {}


async def sp_roblox(cl, u):
    r = await cl.post("https://users.roblox.com/v1/usernames/users",
                      json={"usernames": [u], "excludeBannedUsers": False})
    j = jget(r)
    if j.get("data"):
        d = j["data"][0]
        return True, {"id": d.get("id"), "display": d.get("displayName"),
                      "verified": d.get("hasVerifiedBadge")}
    return False, {}


async def sp_chess(cl, u):
    r = await cl.get(f"https://api.chess.com/pub/player/{u}")
    if r.status_code == 200:
        j = jget(r)
        return True, {"name": j.get("name"), "title": j.get("title"),
                      "followers": j.get("followers")}
    return False, {}


async def sp_lichess(cl, u):
    r = await cl.get(f"https://lichess.org/api/user/{u}")
    if r.status_code == 200:
        j = jget(r)
        return True, {"name": j.get("username"), "title": j.get("title"),
                      "games": (j.get("count") or {}).get("all")}
    return False, {}


async def sp_minecraft(cl, u):
    r = await cl.get(f"https://api.mojang.com/users/profiles/minecraft/{u}")
    if r.status_code == 200 and r.text.strip():
        quiz = jget(r)
        return True, {"uuid": quiz.get("id"), "name": quiz.get("name")}
    return False, {}


async def sp_youtube(cl, u):
    r = await cl.get(f"https://www.youtube.com/@{u}")
    if r.status_code == 200 and '"channelId"' in r.text:
        return True, {}
    if r.status_code == 404:
        return False, {}
    return None, {}


async def sp_twitter(cl, u):
    r = await cl.get(f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{u}")
    if r.status_code == 200 and f'"screen_name":"{u}"' in r.text:
        return True, {}
    if r.status_code == 404:
        return False, {}
    return None, {}


async def sp_mastodon(cl, u):
    r = await cl.get("https://mastodon.social/api/v1/accounts/lookup", params={"acct": u})
    if r.status_code == 200:
        j = jget(r)
        return True, {"name": j.get("display_name"), "followers": j.get("followers_count"),
                      "bot": j.get("bot")}
    return False, {}


async def sp_gitlab(cl, u):
    try:
        r = await cl.get("https://gitlab.com/api/v4/users", params={"username": u})
        j = jget(r)
        if isinstance(j, list):
            if j:
                d = j[0]
                return True, {"name": d.get("name"), "id": d.get("id"),
                              "created": (d.get("created_at") or "")[:10]}
            return False, {}
    except Exception:
        pass
    return None, {}


async def sp_npm(cl, u):
    try:
        r = await cl.get(f"https://registry.npmjs.org/-/user/org.couchdb.user:{u}")
        if r.status_code == 200:
            j = jget(r)
            return True, {"name": j.get("name"), "email": j.get("email")}
        if r.status_code == 404:
            return False, {}
    except Exception:
        pass
    return None, {}


async def sp_steam(cl, u):
    try:
        r = await cl.get(f"https://steamcommunity.com/id/{u}?xml=1")
        t = r.text or ""
        if "<steamID>" in t:
            nm = re.search(r"<steamID><!\[CDATA\[(.*?)\]\]></steamID>", t, re.S)
            st = re.search(r"<steamID64>(\d+)</steamID64>", t)
            return True, {"name": (nm.group(1) if nm else ""), "steamid64": st.group(1) if st else ""}
        if "The specified profile could not be found" in t:
            return False, {}
    except Exception:
        pass
    return None, {}


async def sp_leetcode(cl, u):
    try:
        q = {"query": "query($u:String!){matchedUser(username:$u){username profile{realName userAvatar countryName}}}",
             "variables": {"u": u}}
        r = await cl.post("https://leetcode.com/graphql", json=q,
                          headers={"Referer": f"https://leetcode.com/{u}/"})
        j = jget(r)
        d = ((j.get("data") or {}).get("matchedUser"))
        if d:
            return True, {"name": (d.get("profile") or {}).get("realName"),
                          "country": (d.get("profile") or {}).get("countryName")}
        if j.get("data") is not None:
            return False, {}
    except Exception:
        pass
    return None, {}


async def sp_instagram_mirror(cl, u):
    for url, ok_mark, no_mark in (
        (f"https://imginn.com/{u}/", "/profile", "not found"),
        (f"https://www.picuki.com/profile/{u}", "profile-photos", "not found"),
    ):
        try:
            r = await cl.get(url)
            t = (r.text or "").lower()
            if ok_mark in t and no_mark not in t:
                return True, {"mirror": url.split("/")[2]}
            if no_mark in t or "page not found" in t:
                return False, {}
        except Exception:
            continue
    return None, {}


async def sp_tiktok_mirror(cl, u):
    try:
        r = await cl.get(f"https://urlebird.com/user/{u}/")
        t = (r.text or "").lower()
        if "not found" in t or "no user" in t:
            return False, {}
        if u.lower() in t and ("followers" in t or "posts" in t):
            return True, {"mirror": "urlebird"}
    except Exception:
        pass
    return None, {}


SPECIAL = {
    "telegram": sp_telegram, "tiktok": sp_tiktok, "instagram": sp_instagram,
    "github": sp_github, "reddit": sp_reddit, "roblox": sp_roblox,
    "chess": sp_chess, "lichess": sp_lichess, "minecraft": sp_minecraft,
    "youtube": sp_youtube, "twitter": sp_twitter, "mastodon": sp_mastodon,
    "gitlab": sp_gitlab, "npm": sp_npm, "steam": sp_steam, "leetcode": sp_leetcode,
}


WEBCHECK = {
    "instagram": ("instagram.com", "site:instagram.com \"{}\"", "https://www.instagram.com/{}/"),
    "tiktok": ("tiktok.com", "site:tiktok.com \"@{}\"", "https://www.tiktok.com/@{}"),
    "twitter": ("x.com", "site:x.com \"{}\"", "https://x.com/{}"),
    "facebook": ("facebook.com", "site:facebook.com \"{}\"", "https://www.facebook.com/{}"),
    "reddit": ("reddit.com", "site:reddit.com/user/{}", "https://www.reddit.com/user/{}"),
}


async def web_confirm(rows, handle, cfg, state=None):
    targets = [r for r in rows if r.get("site") in WEBCHECK and r.get("state") in ("maybe", "err")]
    if not targets:
        return
    sem = asyncio.Semaphore(3)

    async def one(r):
        site = r["site"]
        dom, q, guess = WEBCHECK[site]
        q = q.format(handle)
        async with sem:
            try:
                hits = await asyncio.wait_for(web_search(q, cfg, 6), 25)
            except Exception:
                hits = []
        for h in hits:
            url = (h.get("url") or "").lower()
            if dom in url and handle.lower() in url:
                r["state"] = "yes"
                r["info"] = "confirmed via web index"
                r["url"] = h["url"]
                return
        if r.get("state") == "maybe":
            r["state"] = "blk" if r.get("note") else "maybe"

    await asyncio.gather(*[one(r) for r in targets[:4]])


async def scan_username(u, cfg, state, fast=False):
    u = u.strip().lstrip("@")
    sem = asyncio.Semaphore(40 if fast else 40)
    done = 0
    pool = [x for x in P if x[0] in FAST] if fast else P
    total = len(pool)
    await state.note(f"probing {total} platforms" + (" · fast" if fast else ""))

    async def one(name, tpl, marks):
        nonlocal done
        url = tpl.format(u)
        async with sem:
            if name in SPECIAL:
                try:
                    ok, info = await asyncio.wait_for(SPECIAL[name](cl, u), 15)
                except Exception as ex:
                    done += 1
                    return {"site": name, "url": url, "state": "err", "note": type(ex).__name__}
                done += 1
                if done % 6 == 0:
                    await state.note(f"{done}/{total} probes")
                    await state.pct(10 + int(done / total * 80))
                if ok is True:
                    return {"site": name, "url": url, "state": "yes", "info": info}
                if ok is False:
                    return {"site": name, "url": url, "state": "no"}
                return {"site": name, "url": url, "state": "maybe"}
            r = None
            for attempt in range(2):
                try:
                    if ghost(cfg):
                        await ghost_pause(cfg)
                    else:
                        await asyncio.sleep(random.uniform(0, 0.12))
                    r = await cl.get(url)
                    break
                except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout) as ex:
                    if attempt == 1:
                        done += 1
                        return {"site": name, "url": url, "state": "err",
                                "note": type(ex).__name__}
                    await asyncio.sleep(0.35)
                except Exception as ex:
                    done += 1
                    return {"site": name, "url": url, "state": "err", "note": type(ex).__name__}
            done += 1
            if done % 6 == 0:
                await state.note(f"{done}/{total} probes")
                await state.pct(10 + int(done / total * 80))
            s = r.status_code
            body = r.text.lower() if s == 200 else ""
            if s in (404, 410):
                st = "no"
            elif s == 200:
                if any(m in body for m in NF) or (marks and any(m in body for m in marks)):
                    st = "no"
                elif name in HARD:
                    st = "yes"
                else:
                    st = "maybe"
            elif s in (401, 403, 429):
                st = "blk"
            else:
                st = "maybe"
            return {"site": name, "url": url, "state": st}

    spec = [x for x in pool if x[0] in SPECIAL]
    rest = [x for x in pool if x[0] not in SPECIAL]
    async with mkcl(cfg, 8) as cl:
        res = await asyncio.gather(*[one(n, t, m) for n, t, m in spec])
        res += await asyncio.gather(*[one(n, t, m) for n, t, m in rest])

    async def grab(r):
        try:
            async with mkcl(cfg, 10) as c:
                pr = await c.get(r["url"])
            m = extract_meta(pr.text)
        except Exception:
            m = {}
        if m:
            extra = "; ".join(f"{k}={v}" for k, v in m.items() if v)
            prev = r.get("info") or ""
            if isinstance(prev, dict):
                prev = "; ".join(f"{k}={v}" for k, v in prev.items() if v)
            r["info"] = f"{prev}; {extra}" if prev else extra
        return r

    try:
        dead_ratio = len([r for r in res if r.get("state") == "err"]) / max(1, len(res))
        pend = [r for r in res if r.get("site") in ("instagram", "tiktok", "twitter", "facebook")
                and r.get("state") in ("maybe", "err")] if dead_ratio < 0.5 else []
        if pend and len(pend) >= 1 and (len(pend) / max(1, len(res))) >= 0.05:
            await state.pct(60)
            await state.note("web index cross-check")
            await asyncio.wait_for(web_confirm(res, u, cfg, state), 8)
    except Exception:
        pass

    deep = [r for r in res if r["state"] == "yes"][:20 if fast else 35]
    if deep:
        await asyncio.gather(*[grab(r) for r in deep])

    for r in res:
        if not r.get("info"):
            r.pop("info", None)
        elif isinstance(r["info"], dict):
            r["info"] = "; ".join(f"{k}={v}" for k, v in r["info"].items() if v not in (None, "", []))

    pri = {n: i for i, n in enumerate([
        "telegram", "instagram", "tiktok", "twitter", "github", "youtube",
        "discord", "facebook", "reddit", "twitch", "snapchat", "pinterest",
        "spotify", "soundcloud", "steam", "roblox", "keybase", "linktr",
        "mastodon", "bluesky", "gitlab", "medium", "npm", "pypi"])}
    hits = sorted([r for r in res if r["state"] == "yes"],
                  key=lambda x: (pri.get(x["site"], 60), x["site"]))
    maybe = sorted([r for r in res if r["state"] == "maybe"],
                   key=lambda x: (pri.get(x["site"], 60), x["site"]))
    dead = [r for r in res if r["state"] in ("err", "blk")]
    await state.pct(95)
    extra = []
    if cfg.get("telegram_api_url") and any(h["site"] == "telegram" for h in hits):
        try:
            rows, _ = await platform_lookup("telegram", u, cfg)
            if rows:
                extra = [block("telegram · third-party api", rows, "own api")]
        except Exception:
            pass

    if cfg.get("apify_key") or cfg.get("yt_key"):
        for name in ("instagram", "tiktok", "youtube", "twitter"):
            if any(h["site"] == name for h in hits):
                try:
                    await state.note(f"pulling {name} content + comments")
                    r = await asyncio.wait_for(
                        scan_social(f"{name}:{u}", cfg, Quiet()), 240)
                    extra = r.get("blocks", [])
                except Exception:
                    extra = []
                break

    return {
        "hits": len(hits), "maybe": len(maybe), "checked": len(res),
        "blocks": extra + [
            block("accounts", [{"site": h["site"], "url": h["url"],
                                "info": h.get("info", "")} for h in hits],
                  f"{len(hits)} confirmed"),
            block("soft matches", [{"site": h["site"], "url": h["url"]} for h in maybe],
                  f"{len(maybe)} unverified"),
            block("blocked / unreachable",
                  [{"site": d["site"], "note": d.get("note") or "blocked"} for d in dead[:25]],
                  f"{len(dead)} could not be checked from this ip"),
            block("profile meta", [{"site": h["site"], "meta": h.get("info", "")}
                                   for h in hits if h.get("info")][:25], "public fields"),
            block("stats", rows_of({
                "checked": len(res), "confirmed": len(hits),
                "unverified": len(maybe), "blocked": len(dead),
                "mode": "fast" if fast else "full",
            }), "maigret-style counters"),
            block("dorks", [{"dork": d} for d in dorks("username", u)]),
        ],
    }


# ---------- email ----------

HDRS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Ch-Ua": '"Chromium";v="131", "Not_A Brand";v="24"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Linux"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Cache-Control": "no-cache",
}


async def warm(cl, url, referer=None):
    try:
        h = dict(HDRS)
        if referer:
            h["Referer"] = referer
        await asyncio.wait_for(cl.get(url, headers=h), 10)
    except Exception:
        pass


async def _try(cl, method, url, referer=None, **kw):
    h = dict(HDRS)
    if referer:
        h["Origin"] = referer.rstrip("/")
        h["Referer"] = referer
    kw.setdefault("headers", h)
    for _ in range(2):
        try:
            r = await asyncio.wait_for(cl.request(method, url, **kw), 12)
            if r.status_code < 500:
                return r
        except Exception:
            pass
        await asyncio.sleep(0.3)
    return None


async def holehe(email, cfg, state):
    E = urllib.parse.quote(email)
    out = []

    async def mk(cl):
        checks = []

        async def firefox():
            r = await _try(cl, "POST", "https://api.accounts.firefox.com/v1/account/status",
                           json={"email": email})
            if r is None:
                return None
            j = jget(r)
            return "registered" if j.get("exists") else "not found"

        async def github():
            tok = (cfg.get("github_token") or "").strip()
            if not tok:
                return None
            r = await _try(cl, "GET", "https://api.github.com/search/users",
                           headers={"Authorization": f"Bearer {tok}",
                                    "Accept": "application/vnd.github+json"},
                           params={"q": f"{email} in:email", "per_page": 3})
            if r is None:
                return None
            if r.status_code == 403 or r.status_code == 401:
                return None
            j = jget(r)
            if "total_count" in j:
                return "registered" if j["total_count"] > 0 else "not found"
            return None

        async def pinterest():
            data = '{"options":{"email":"%s"}}' % email
            r = await _try(cl, "GET",
                           "https://www.pinterest.com/resource/EmailExistsResource/get/",
                           params={"source_url": "/", "data": data})
            if r is None:
                return None
            t = (r.text or "").lower()
            if '"true"' in t or "true" in t[:200]:
                return "registered"
            if "false" in t[:200]:
                return "not found"
            return None

        async def twitter():
            r = await _try(cl, "GET", "https://api.twitter.com/i/users/email_available.json",
                           referer="https://twitter.com/", params={"email": email})
            if r is None:
                return None
            j = jget(r)
            if "taken" in j:
                return "registered" if j["taken"] else "not found"
            return None

        async def duolingo():
            r = await _try(cl, "POST", "https://www.duolingo.com/api/1/users/exists",
                           referer="https://www.duolingo.com/", json={"email": email})
            if r is None:
                return None
            j = jget(r)
            if "exists" in j:
                return "registered" if j["exists"] else "not found"
            return None

        async def wordpress():
            r = await _try(cl, "GET",
                           "https://public-api.wordpress.com/rest/v1.1/users/email/exists",
                           params={"email": email})
            if r is None:
                return None
            j = jget(r)
            if "exists" in j:
                return "registered" if j["exists"] else "not found"
            return None

        async def spotify():
            r = await _try(cl, "GET", "https://www.spotify.com/api/signup/validate/",
                           params={"email": email, "marketingConsent": "false"})
            if r is None:
                return None
            j = jget(r)
            if "result" in str(j).lower():
                return "registered" if j.get("result") in (False, "false") else "not found"
            return None

        async def bitmoji():
            r = await _try(cl, "POST", "https://bitmoji.api.snapchat.com/api/user/email",
                           json={"email": email})
            if r is None:
                return None
            t = (r.text or "").lower()
            if "already" in t or "exists" in t:
                return "registered"
            if "not" in t:
                return "not found"
            return None

        async def imgur():
            r = await _try(cl, "POST", "https://api.imgur.com/account/v1/emails/check",
                           json={"email": email})
            if r is None:
                return None
            j = jget(r)
            if "data" in j:
                return "registered" if j["data"].get("taken") else "not found"
            return None

        async def adobe():
            r = await _try(cl, "POST",
                           "https://auth.services.adobe.com/signup/v2/webemailcheck",
                           json={"email": email, "country": "US"})
            if r is None:
                return None
            t = (r.text or "").lower()
            if "invalidusertype" in t or "existing" in t or "true" in t[:120]:
                return "registered"
            return None

        await asyncio.gather(
            warm(cl, "https://github.com/"),
            warm(cl, "https://twitter.com/"),
            warm(cl, "https://www.duolingo.com/"),
            warm(cl, "https://public-api.wordpress.com/"),
            warm(cl, "https://www.spotify.com/"),
            warm(cl, "https://api.imgur.com/"),
            warm(cl, "https://auth.services.adobe.com/"),
            warm(cl, "https://www.pinterest.com/"),
            warm(cl, "https://www.bitmoji.com/"),
        )
        async def office365():
            r = await _try(cl, "POST",
                           "https://login.microsoftonline.com/common/GetCredentialType",
                           referer="https://login.microsoftonline.com/",
                           json={"Username": email, "isOtherIdpSupported": True,
                                 "checkPhones": False, "isRemoteNGCSupported": True,
                                 "isCookieBannerShown": False, "isFidoSupported": True,
                                 "originalRequest": "", "country": "US",
                                 "forceotclogin": False, "isExternalFederationDisallowed": False,
                                 "isRemoteConnectSupported": False, "federationFlags": 0,
                                 "isSignup": False, "flowToken": "",
                                 "isAccessPassSupported": True})
            if r is None:
                return None
            j = jget(r)
            v = j.get("IfExistsResult")
            if v in (0, 5, 6):
                return "registered"
            if v == 1:
                return "not found"
            return None

        async def atlassian():
            r = await _try(cl, "POST", "https://id.atlassian.com/rest/available",
                           referer="https://id.atlassian.com/", json={"email": email})
            if r is None:
                return None
            j = jget(r)
            if isinstance(j.get("available"), bool):
                return "not found" if j["available"] else "registered"
            return None

        async def codecademy():
            r = await _try(cl, "POST", "https://www.codecademy.com/api/v1/users/check_email",
                           referer="https://www.codecademy.com/", json={"email": email})
            if r is None:
                return None
            t = (r.text or "").lower()
            if "true" in t:
                return "registered"
            if "false" in t:
                return "not found"
            return None

        async def discord():
            r = await _try(cl, "POST", "https://discord.com/api/v9/auth/register",
                           referer="https://discord.com/",
                           json={"email": email, "username": "probe" + str(abs(hash(email)) % 9999),
                                 "password": "Xy9!probeProbe", "consent": True,
                                 "date_of_birth": "1990-01-01", "gift_code_sku_id": None,
                                 "captcha_key": None})
            if r is None:
                return None
            t = (r.text or "").lower()
            if "already registered" in t or "email_already" in t:
                return "registered"
            if "captcha" in t:
                return None
            return None

        async def envato():
            r = await _try(cl, "GET", "https://account.envato.com/api/v1/check_email",
                           referer="https://account.envato.com/", params={"email": email})
            if r is None:
                return None
            j = jget(r)
            if "available" in j:
                return "not found" if j["available"] else "registered"
            return None

        async def replit():
            r = await _try(cl, "POST", "https://replit.com/data/user/exists",
                           referer="https://replit.com/", json={"email": email})
            if r is None:
                return None
            t = (r.text or "").lower()
            if '"exists":true' in t.replace(" ", ""):
                return "registered"
            if '"exists":false' in t.replace(" ", ""):
                return "not found"
            return None

        async def mailru():
            r = await _try(cl, "POST", "https://account.mail.ru/api/v1/user/exists",
                           referer="https://account.mail.ru/", params={"email": email})
            if r is None:
                return None
            j = jget(r)
            if "exist" in j or "exists" in j:
                v = j.get("exist", j.get("exists"))
                return "registered" if v in (True, 1, "true") else "not found"
            return None

        async def proton():
            r = await _try(cl, "POST", "https://account.proton.me/api/auth/info",
                           referer="https://account.proton.me/",
                           json={"Username": email, "Intent": "PROTON"})
            if r is None:
                return None
            j = jget(r)
            code = j.get("Code")
            if code == 1000:
                return "registered"
            if code in (8002, 2001):
                return "not found"
            return None

        async def snapchat():
            r = await _try(cl, "POST", "https://accounts.snapchat.com/accounts/merlin/login",
                           referer="https://accounts.snapchat.com/",
                           json={"email": email, "password": "x"})
            if r is None:
                return None
            t = (r.text or "").lower()
            if "not found" in t or "no account" in t:
                return "not found"
            return None

        async def venmo():
            r = await _try(cl, "POST", "https://api.venmo.com/v1/users/email",
                           referer="https://venmo.com/", json={"email": email})
            if r is None:
                return None
            if r.status_code == 404:
                return "not found"
            return None

        checks = [
            ("office365", office365), ("mail.ru", mailru), ("proton", proton),
            ("snapchat", snapchat), ("venmo", venmo), ("atlassian", atlassian),
            ("envato", envato), ("replit", replit),
            ("codecademy", codecademy), ("discord", discord),
            ("firefox", firefox), ("github", github), ("pinterest", pinterest),
            ("twitter", twitter), ("duolingo", duolingo), ("wordpress", wordpress),
            ("spotify", spotify), ("bitmoji", bitmoji), ("imgur", imgur), ("adobe", adobe),
        ]
        sem = asyncio.Semaphore(10)

        async def run_one(name, fn):
            async with sem:
                try:
                    st = await fn()
                except Exception:
                    st = None
            return {"site": name, "state": st or "unknown"}

        return await asyncio.gather(*[run_one(n, f) for n, f in checks])

    async with mkcl(cfg, 15) as cl:
        rows = await mk(cl)

    hits = [r for r in rows if r["state"] == "registered"]
    unknown = [r for r in rows if r["state"] == "unknown"]
    miss = [r for r in rows if r["state"] == "not found"]
    out.append(block("registered on", hits, f"{len(hits)} accounts"))
    if miss:
        out.append(block("not registered", miss, f"{len(miss)} clean"))
    if unknown:
        out.append(block("unknown (blocked)", unknown, f"{len(unknown)} blocked"))
    return out


async def scan_email(e, cfg, state):
    e = e.strip()
    await state.note("resolving mail servers")
    local, _, dom = e.partition("@")
    bl = []
    await state.pct(15)
    mx = []
    try:
        mx = await dns(dom, "MX", cfg)
    except Exception:
        pass
    await state.pct(35)
    grav = hashlib.md5(e.lower().encode()).hexdigest()
    gstate = "unknown"
    try:
        async with mkcl(cfg, 8) as c:
            g = await c.get(f"https://gravatar.com/avatar/{grav}?d=404")
        gstate = "exists" if g.status_code == 200 else "none"
    except Exception:
        pass
    await state.pct(50)
    try:
        await state.note("checking where the email is registered")
        for b in await holehe(e, cfg, state):
            bl.append(b)
    except Exception as ex:
        bl.append(block("registered on", [{"error": type(ex).__name__}]))
    await state.pct(70)
    bl.append(block("identity", rows_of({
        "email": e, "local": local, "domain": dom,
        "mx": ", ".join(mx) or "none",
        "deliverable": "likely" if mx else "no mx",
        "disposable": "yes" if any(d in dom for d in DISPO) else "no",
        "free_provider": "yes" if dom in FREE else "no",
        "role_account": "yes" if local.split(".")[0] in ROLE else "no",
        "gravatar": gstate,
        "avatar": f"https://gravatar.com/avatar/{grav}" if gstate == "exists" else "",
    })))

    try:
        async with mkcl(cfg, 10) as c:
            r = await c.get(f"https://emailrep.io/{urllib.parse.quote(e)}")
        if r.status_code == 200:
            j = jget(r)
            bl.append(block("emailrep", rows_of({
                "reputation": j.get("reputation"), "suspicious": j.get("suspicious"),
                "details": j.get("details"), "profiles": j.get("profiles"),
            })))
    except Exception:
        pass
    try:
        lk = await leak_providers(e, cfg)
        if lk:
            bl.append(block("leak records", lk, f"{len(lk)} providers"))
    except Exception:
        pass
    await state.pct(65)

    k = cfg.get("hibp_key")
    if k:
        try:
            async with mkcl(cfg, 15) as c:
                r = await c.get(f"https://haveibeenpwned.com/api/v3/breachedaccount/{urllib.parse.quote(e)}",
                                headers={"hibp-api-key": k, "User-Agent": "shadow-osint"})
            if r.status_code == 200:
                bl.append(block("breaches", [{"breach": b.get("Name"), "date": b.get("BreachDate"),
                                              "accounts": b.get("PwnCount")} for b in r.json()]))
            elif r.status_code == 404:
                bl.append(block("breaches", [{"state": "clean on hibp"}]))
        except Exception as ex:
            bl.append(block("breaches", [{"error": str(ex)[:80]}]))

    k = cfg.get("hunter_key")
    if k:
        try:
            async with mkcl(cfg, 15) as c:
                r = await c.get("https://api.hunter.io/v2/email-verifier",
                                params={"email": e, "api_key": k})
            j = jget(r).get("data", {})
            if j:
                bl.append(block("hunter", rows_of({
                    "result": j.get("result"), "score": j.get("score"),
                    "disposable": j.get("disposable"), "webmail": j.get("webmail"),
                    "accept_all": j.get("accept_all"),
                    "sources": len(j.get("sources") or []),
                })))
        except Exception:
            pass

    await state.pct(85)
    try:
        await state.note("searching the open web")
        hits = await web_search(f'"{e}"', cfg, 10)
        if hits:
            bl.append(block("open web", hits, f"{len(hits)} hits"))
    except Exception:
        pass
    bl.append(block("dorks", [{"dork": d} for d in dorks("email", e)]))
    return {"blocks": bl}


# ---------- ip ----------

async def scan_ip(ip, cfg, state):
    ip = ip.strip()
    await state.note("geo + asn + reputation in parallel")
    bl, out = [], {}

    async def pull(url, headers=None, params=None, cap=10):
        try:
            async with mkcl(cfg, cap) as c:
                r = await asyncio.wait_for(
                    c.get(url, headers=headers or {}, params=params or {}), cap)
            return jget(r)
        except Exception:
            return {}

    who_t = pull(f"https://ipwho.is/{ip}")
    api_t = pull(f"http://ip-api.com/json/{ip}", params={
        "fields": "status,country,regionName,city,zip,lat,lon,timezone,isp,org,as,"
                  "reverse,mobile,proxy,hosting"})
    tok = cfg.get("ipinfo_token")
    info_t = pull(f"https://ipinfo.io/{ip}/json", params={"token": tok} if tok else {})
    rdap_t = pull(f"https://rdap.org/ip/{ip}", cap=12)
    sh = cfg.get("shodan_key")
    shodan_t = pull(f"https://api.shodan.io/shodan/host/{ip}", params={"key": sh}) if sh else None
    vt = cfg.get("vt_key")
    vt_t = pull(f"https://www.virustotal.com/api/v3/ip_addresses/{ip}",
                headers={"x-apikey": vt}) if vt else None
    ab = cfg.get("abuse_key")
    abuse_t = pull("https://api.abuseipdb.com/api/v2/check",
                   headers={"Key": ab, "Accept": "application/json"},
                   params={"ipAddress": ip, "maxAgeInDays": "90"}) if ab else None
    gn = cfg.get("greynoise_key")
    gn_t = pull(f"https://api.greynoise.io/v3/community/{ip}", headers={"key": gn}) if gn else None
    ptr_t = dns(".".join(reversed(ip.split("."))) + ".in-addr.arpa", "PTR", cfg)

    tasks = [who_t, api_t, info_t, rdap_t, ptr_t] + [t for t in (shodan_t, vt_t, abuse_t, gn_t) if t]
    got = await asyncio.gather(*tasks, return_exceptions=True)
    got = [x if isinstance(x, (dict, list)) else {} for x in got]
    who, api, info, rd, ptr = got[0], got[1], got[2], got[3], got[4]
    idx = 5
    shodan_j = vt_j = abuse_j = gn_j = {}
    if shodan_t:
        shodan_j = got[idx]; idx += 1
    if vt_t:
        vt_j = got[idx]; idx += 1
    if abuse_t:
        abuse_j = got[idx]; idx += 1
    if gn_t:
        gn_j = got[idx]; idx += 1

    if who and who.get("success", True):
        out.update({
            "ip": who.get("ip"), "type": who.get("type"), "continent": who.get("continent"),
            "country": who.get("country"), "region": who.get("region"), "city": who.get("city"),
            "lat/lon": f"{who.get('latitude')},{who.get('longitude')}",
            "org": (who.get("connection") or {}).get("org"),
            "isp": (who.get("connection") or {}).get("isp"),
            "asn": (who.get("connection") or {}).get("asn"),
            "timezone": (who.get("timezone") or {}).get("id"),
        })
    if api.get("status") == "success":
        out.update({"zip": api.get("zip"), "reverse": api.get("reverse"),
                    "as_full": api.get("as"), "mobile": api.get("mobile"),
                    "proxy": api.get("proxy"), "hosting": api.get("hosting")})
    if info:
        out.update({"ipinfo_org": info.get("org"), "ipinfo_hostname": info.get("hostname"),
                    "privacy": info.get("privacy")})
    bl.append(block("network", rows_of(out)))
    await state.pct(55)

    if rd:
        bl.append(block("rdap", rows_of({
            "handle": rd.get("handle"), "name": rd.get("name"), "country": rd.get("country"),
            "type": rd.get("type"), "start": rd.get("startAddress"), "end": rd.get("endAddress"),
            "entities": [x.get("handle") for x in (rd.get("entities") or [])],
        })))
    if ptr:
        bl.append(block("reverse dns", [{"ptr": x} for x in ptr]))
    if shodan_j:
        bl.append(block("shodan", rows_of({
            "org": shodan_j.get("org"), "os": shodan_j.get("os"), "isp": shodan_j.get("isp"),
            "ports": shodan_j.get("ports"), "hostnames": shodan_j.get("hostnames"),
            "vulns": list((shodan_j.get("vulns") or {}).keys()), "tags": shodan_j.get("tags"),
        })))
    if vt_j:
        a = (vt_j.get("data") or {}).get("attributes", {}) if isinstance(vt_j.get("data"), dict) else {}
        if a:
            bl.append(block("virustotal", rows_of({
                "as_owner": a.get("as_owner"), "country": a.get("country"),
                "reputation": a.get("reputation"),
                "malicious": (a.get("last_analysis_stats") or {}).get("malicious"),
                "suspicious": (a.get("last_analysis_stats") or {}).get("suspicious"),
                "tags": a.get("tags"),
            })))
    if abuse_j:
        d = abuse_j.get("data") or {}
        if d:
            bl.append(block("abuseipdb", rows_of({
                "score": d.get("abuseConfidenceScore"), "reports": d.get("totalReports"),
                "usage": d.get("usageType"), "domain": d.get("domain"),
                "whitelisted": d.get("isWhitelisted"),
            })))
    if gn_j:
        bl.append(block("greynoise", rows_of(gn_j)))

    await state.pct(92)
    bl.append(block("dorks", [{"dork": d} for d in dorks("ip", ip)]))
    return {"blocks": bl}


# ---------- domain ----------

async def scan_domain(d, cfg, state):
    d = d.strip().lower().removeprefix("http://").removeprefix("https://").strip("/").split("/")[0]
    await state.note("dns sweep")
    bl, recs = [], {}
    for i, t in enumerate(("A", "AAAA", "MX", "NS", "TXT", "SOA", "CNAME")):
        try:
            recs[t] = await dns(d, t, cfg)
        except Exception:
            recs[t] = []
        await state.pct(10 + i * 6)
    bl.append(block("dns", rows_of(recs)))

    try:
        async with mkcl(cfg, 12) as c:
            r = await c.get(f"https://rdap.org/domain/{d}")
        if r.status_code == 200:
            j = r.json()
            bl.append(block("rdap", rows_of({
                "handle": j.get("handle"), "status": j.get("status"),
                "events": {e.get("eventAction"): e.get("eventDate") for e in (j.get("events") or [])},
                "nameservers": [n.get("ldhName") for n in (j.get("nameservers") or [])],
            })))
    except Exception:
        pass
    await state.pct(55)

    subs = []
    try:
        async with mkcl(cfg, 25) as c:
            r = await asyncio.wait_for(
                c.get("https://crt.sh/", params={"q": f"%.{d}", "output": "json"}), 30)
        j = r.json() if r.status_code == 200 else []
        subs = sorted({x.get("name_value", "").split("\n")[0] for x in j})
    except Exception:
        try:
            async with mkcl(cfg, 20) as c:
                r = await asyncio.wait_for(
                    c.get("https://api.certspotter.com/v1/issuances",
                          params={"domain": d, "include_subdomains": "true",
                                  "expand": "dns_names"}), 25)
            j = r.json() if r.status_code == 200 else []
            for x in j:
                subs += x.get("dns_names") or []
        except Exception as ex:
            bl.append(block("cert transparency", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    subs = sorted({s for s in subs if s and "*" not in s})
    if subs:
        bl.append(block("cert transparency", [{"sub": s} for s in subs[:500]], f"{len(subs)} names"))
    await state.pct(80)

    try:
        async with mkcl(cfg, 15) as c:
            r = await c.get("http://archive.org/wayback/available", params={"url": d})
        sn = jget(r).get("archived_snapshots", {}).get("closest", {})
        if sn:
            bl.append(block("wayback", [{"url": sn.get("url"), "time": sn.get("timestamp")}]))
    except Exception:
        pass

    bl.append(block("dorks", [{"dork": x} for x in dorks("domain", d)]))
    return {"blocks": bl}


# ---------- image ----------

async def scan_image(src, cfg, state):
    bl = []
    await state.note("reading image")
    url = src.strip()
    raw = None
    r = None
    local = None
    if url.startswith("upload:"):
        local = url.split(":", 1)[1]
        try:
            with open(local, "rb") as f:
                raw = f.read()
        except Exception as ex:
            bl.append(block("file", [{"error": f"{type(ex).__name__}: {str(ex)[:60]}"}]))
    elif url.startswith("http"):
        try:
            async with mkcl(cfg, 20) as c:
                r = await asyncio.wait_for(c.get(url), 25)
            raw = r.content
        except Exception as ex:
            bl.append(block("fetch", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    await state.pct(20)

    if raw:
        mime = (r.headers.get("content-type", "") if r else "") or "image/jpeg"
        if local:
            mime = "image/" + (local.rsplit(".", 1)[-1] if "." in local else "jpeg")
        bl.append(block("fingerprint", rows_of({
            "bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(),
            "sha1": hashlib.sha1(raw).hexdigest(), "sha256": hashlib.sha256(raw).hexdigest(),
            "type": mime,
        })))
        if brain.ready(cfg):
            try:
                if mime.startswith("image/"):
                    v = await brain.vision(cfg, base64.b64encode(raw).decode(), mime)
                    if v:
                        bl.append(block("ai vision", [{"analysis": v}]))
            except Exception as ex:
                bl.append(block("ai vision", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    await state.pct(38)

    rev_links = []
    rev_imgs = []
    if raw and raw[:3] in (b"\xff\xd8\xff", b"\x89PN", b"GIF", b"RIF") or (raw and len(raw) > 500):
        try:
            rev, rev_links, rev_imgs = await reverse_image(raw, mime, cfg, state)
            for e in rev:
                bl.append(block(f"{e['engine']} matches", e["rows"],
                                f"{len(e['rows'])} matches"))
            if rev_links:
                bl.append(block("open full results", rev_links, "click through"))
        except Exception as ex:
            bl.append(block("reverse upload", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    await state.pct(50)

    q = urllib.parse.quote(url, safe="") if url.startswith("http") else ""
    face = (cfg.get("face_engine") or "yandex").lower()
    piv = []
    if url.startswith("http"):
        allpiv = {
            "google": ("google lens", f"https://lens.google.com/uploadbyurl?url={q}"),
            "yandex": ("yandex images", f"https://yandex.com/images/search?rpt=imageview&url={q}"),
            "bing": ("bing visual", f"https://www.bing.com/images/searchbyimage?cbir=sbi&imgurl={q}"),
            "tineye": ("tineye", f"https://tineye.com/search?url={q}"),
            "pimeyes": ("pimeyes (faces)", "https://pimeyes.com/en"),
            "facecheck": ("facecheck.id (faces)", "https://facecheck.id/"),
            "lenso": ("lenso.ai (faces/places)", "https://lenso.ai/en"),
            "trace": ("trace.moe (anime)", f"https://trace.moe/?url={q}"),
            "sauce": ("saucenao (art)", "https://saucenao.com/"),
        }
        order = [face] if face in allpiv else ["yandex"]
        order += [x for x in allpiv if x not in order]
        piv = [allpiv[x] for x in order]
    else:
        piv = [("yandex images", "https://yandex.com/images/"),
               ("google lens", "https://lens.google.com/"),
               ("pimeyes", "https://pimeyes.com/en"),
               ("facecheck.id", "https://facecheck.id/"),
               ("lenso.ai", "https://lenso.ai/en"),
               ("tineye", "https://tineye.com/")]
    bl.append(block("engine buttons",
                    [{"engine": a, "url": b, "src": url} for a, b in piv],
                    "click to pull from that engine"))
    await state.pct(55)

    imgs = [x for x in rev_imgs if isinstance(x, dict) and x.get("thumb")]
    k = cfg.get("serpapi_key")
    if k and url.startswith("http"):
        try:
            async with mkcl(cfg, 30) as c:
                rr = await c.get("https://serpapi.com/search",
                                 params={"engine": "google_lens", "url": url, "api_key": k})
            for m in (jget(rr).get("visual_matches") or [])[:24]:
                imgs.append({"thumb": m.get("thumbnail") or m.get("image"),
                             "source": m.get("source"),
                             "title": (m.get("title") or "")[:70],
                             "link": m.get("link")})
            bl.append(block("google lens matches",
                            [{"site": m.get("title"), "url": m.get("link")} for m in
                             (jget(rr).get("visual_matches") or [])[:20]]))
        except Exception:
            pass
    await state.pct(68)

    k = cfg.get("saucenao_key")
    if k and url.startswith("http"):
        try:
            async with mkcl(cfg, 25) as c:
                rr = await c.get("https://saucenao.com/search.php",
                                 params={"api_key": k, "output_type": "2",
                                         "url": url, "numres": "10"})
            hits = []
            for h in (jget(rr).get("results") or [])[:10]:
                d = h.get("data", {})
                hits.append({"sim": h.get("header", {}).get("similarity"),
                             "title": d.get("title") or d.get("source"),
                             "author": d.get("author_name"),
                             "link": (d.get("ext_urls") or [""])[0]})
                if h.get("header", {}).get("thumbnail"):
                    imgs.append({"thumb": h["header"]["thumbnail"],
                                 "source": "saucenao",
                                 "title": (d.get("title") or "")[:70],
                                 "link": (d.get("ext_urls") or [""])[0]})
            bl.append(block("saucenao", hits))
        except Exception:
            pass

    seen = set()
    clean = []
    for x in imgs:
        t = x.get("thumb") or ""
        if t and t not in seen:
            seen.add(t)
            clean.append(x)
    if clean:
        bl.append(block("images", clean[:30], f"{len(clean)} visual matches"))
    await state.pct(88)
    if url.startswith("http"):
        bl.append(block("dorks", [{"dork": x} for x in dorks("image", url)]))
    return {"blocks": bl}


# ---------- darkweb ----------

RES_LI = re.compile(r'<li class="result">(.*?)</li>', re.S)
RES_A = re.compile(r'<h4>\s*<a\s+href="([^"]+)"[^>]*>(.*?)</a>', re.S)
RES_P = re.compile(r"<p>(.*?)</p>", re.S)
RES_CITE = re.compile(r"<cite>(.*?)</cite>", re.S)
DDG_A = re.compile(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)


def ddg_target(href):
    try:
        q = urllib.parse.urlparse(href).query
        u = urllib.parse.parse_qs(q).get("uddg")
        if u:
            return urllib.parse.unquote(u[0])
    except Exception:
        pass
    return href


def parse_ahmia(html):
    out = []
    for seg in RES_LI.findall(html):
        a = RES_A.search(seg)
        if not a:
            continue
        href = a.group(1)
        m = re.search(r"redirect_url=([^&\"']+)", href)
        url = urllib.parse.unquote(m.group(1)) if m else href
        pz = RES_P.search(seg)
        c = RES_CITE.search(seg)
        out.append({
            "title": strip(a.group(2))[:90],
            "onion": url,
            "cite": strip(c.group(1))[:80] if c else "",
            "snippet": strip(pz.group(1))[:140] if pz else "",
        })
    return out


JUNK = ("[patch", "pull request", "gitster", "lore.kernel", "imap-send",
        "diff --git", "merge branch", "mailing list", "subscriber",
        "cover.", "git/pull", "git/commit")


def handle_variants(h):
    h = (h or "").strip().lstrip("@").lower()
    if ":" in h:
        h = h.split(":", 1)[1]
    if not h:
        return []
    out = []
    subs = {"0": "o", "o": "0", "1": "l", "l": "1", "i": "1", "_": "", "e": "3"}
    for a, b in subs.items():
        if a in h:
            out.append(h.replace(a, b, 1))
    for i in range(len(h) - 1):
        if h[i] == h[i + 1]:
            out.append(h[:i] + h[i + 1:])
    if h.startswith("officiall"):
        out.append("official" + h[9:])
    if "official" in h and "officiall" not in h:
        out.append(h.replace("official", "officiall", 1))
    out.append(h.replace("_", ""))
    out.append(h + "_")
    out.append(h + "1")
    seen, clean = set(), []
    for v in out:
        if v and v != h and v not in seen and 3 <= len(v) <= 40:
            seen.add(v)
            clean.append(v)
    return clean[:6]


def relevance(rows, term, strict=False):
    t = (term or "").lower().strip()
    toks = [x for x in re.split(r"[^a-zA-Z0-9@._\-]+", t) if len(x) >= 4]
    exact = strict or ("@" in t) or (t and " " not in t and len(t) >= 6)
    keep = []
    for r in rows:
        blob = " ".join(str(v) for v in r.values()).lower()
        if any(j in blob for j in JUNK):
            continue
        if exact:
            if t and t in blob:
                keep.append(r)
        elif toks and any(x in blob for x in toks):
            keep.append(r)
        elif not toks:
            keep.append(r)
    return keep


def ahmia_hidden(html):
    m = re.search(r'<input type="hidden" name="([^"]+)" value="([^"]+)"', html)
    return {m.group(1): m.group(2)} if m else {}


async def ahmia(q, cl):
    home = await cl.get(AHMIA_ONION)
    params = {"q": q}
    params.update(ahmia_hidden(home.text))
    r = await cl.get(AHMIA_ONION + "search/", params=params)
    return parse_ahmia(r.text)


async def ddg(q, cl):
    fresh = torcl({}, 45)
    try:
        r = await fresh.get(DDG_ONION, params={"q": q}, headers={
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "identity",
        })
    finally:
        await fresh.aclose()
    out = []
    for href, title in DDG_A.findall(r.text):
        out.append({"title": strip(title)[:90], "url": ddg_target(href.replace("&amp;", "&"))})
    return out


async def torch(q, cl):
    r = await cl.get(TORCH_ONION, params={"P": q})
    out = []
    for href, title in re.findall(r'<a[^>]+href="(http[^"]+)"[^>]*>(.*?)</a>', r.text, re.S):
        t = strip(title)
        if t and len(t) > 2 and t != href and href not in t:
            out.append({"title": t[:90], "url": href})
    return out[:40]


async def scan_darkweb(q, cfg, state):
    q = q.strip()
    await state.note("connecting to tor")
    bl = []
    addr = tor_addr(cfg)
    cl = torcl(cfg, 60)
    if not cl:
        bl.append(block("tor", [{"state": "offline",
                                 "fix": "run tor, or set tor proxy in settings"}]))
        bl.append(block("engines", [
            {"engine": "ahmia (tor)", "url": "http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion/"},
            {"engine": "torch (tor)", "url": "http://xmh57jrknzkhv6y3ls3ubitzfqnkrwxhopf5aygthi7d6rplyvk3noyd.onion/"},
            {"engine": "ddg (tor)", "url": "https://duckduckgogg42xjoc72x3sjasowoarfbgcmvfimaftt6twagswzczad.onion/"},
        ]))
        return {"blocks": bl}
    try:
        probe = await asyncio.wait_for(cl.get("https://check.torproject.org/api/ip"), 30)
        bl.append(block("tor", rows_of(jget(probe))))
    except Exception as ex:
        bl.append(block("tor", [{"error": f"{type(ex).__name__}: {str(ex)[:60]}"}]))
    await state.pct(15)

    try:
        await state.note("ahmia onion index")
        hits = await asyncio.wait_for(ahmia(q, cl), 90)
        rel = relevance(hits, q)
        bl.append(block("ahmia · onion index", rel[:60],
                        f"{len(rel)} relevant" if rel else f"{len(hits)} raw, none relevant"))
    except Exception as ex:
        bl.append(block("ahmia · onion index", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    await state.pct(45)

    try:
        await state.note("duckduckgo onion")
        hits = await asyncio.wait_for(ddg(q, cl), 60)
        rel = relevance(hits, q)
        bl.append(block("duckduckgo · onion", rel[:30], f"{len(rel)} relevant" if rel else "no relevant hits"))
    except Exception as ex:
        bl.append(block("duckduckgo · onion", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    await state.pct(65)

    try:
        await state.note("torch")
        hits = await asyncio.wait_for(torch(q, cl), 60)
        if hits:
            bl.append(block("torch · onion", hits, f"{len(hits)} results"))
    except Exception:
        pass
    await state.pct(78)

    k = cfg.get("intelx_key")
    if k:
        try:
            await state.note("intelx")
            async with mkcl(cfg, 25) as c:
                r = await asyncio.wait_for(
                    c.post("https://2.intelx.io/phonebook/search", headers={"x-key": k},
                           json={"term": q, "maxresults": 50, "media": 0, "target": 0, "timeout": 10}), 30)
                sid = jget(r).get("id")
                found = []
                if sid:
                    await asyncio.sleep(2)
                    r2 = await c.get("https://2.intelx.io/phonebook/search/result",
                                     params={"id": sid, "limit": 50}, headers={"x-key": k})
                    for x in (jget(r2).get("records") or [])[:50]:
                        found.append({"name": x.get("name"), "bucket": x.get("bucket")})
                bl.append(block("intelx", found, f"{len(found)} records"))
        except Exception as ex:
            bl.append(block("intelx", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    await cl.aclose()
    await state.pct(88)
    bl.append(block("dorks", [
        {"dork": f'"{q}" filetype:sql OR filetype:csv'},
        {"dork": f'"{q}" "dump" OR "combo" OR "leak"'},
        {"dork": f'site:pastebin.com "{q}"'},
        {"dork": f'site:rentry.co "{q}"'},
    ]))
    return {"blocks": bl}


# ---------- social content ----------

APIFY = {
    "tiktok": ("clockworks~tiktok-scraper", lambda u: {
        "profiles": [u], "resultsPerPage": 30, "shouldDownloadVideos": False}),
    "instagram": ("apify~instagram-scraper", lambda u: {
        "directUrls": [f"https://www.instagram.com/{u}/"], "resultsType": "posts",
        "resultsLimit": 24}),
    "youtube": ("streamers~youtube-scraper", lambda u: {
        "startUrls": [{"url": f"https://www.youtube.com/@{u}/videos"}],
        "maxResults": 24, "maxComments": 0}),
    "twitter": ("apidojo~tweet-scraper", lambda u: {
        "searchTerms": [f"from:{u}"], "maxItems": 24, "sort": "Latest"}),
}

YT_API = "https://www.googleapis.com/youtube/v3"


async def yt_channel(cl, key, u):
    r = await cl.get(f"{YT_API}/channels", params={
        "part": "snippet,statistics,contentDetails", "forHandle": u, "key": key})
    items = jget(r).get("items") or []
    if not items:
        r = await cl.get(f"{YT_API}/channels", params={
            "part": "snippet,statistics,contentDetails", "forUsername": u, "key": key})
        items = jget(r).get("items") or []
    return items[0] if items else None


async def yt_videos(cl, key, ch, limit=15):
    up = (ch.get("contentDetails", {}).get("relatedPlaylists") or {}).get("uploads")
    if not up:
        return []
    r = await cl.get(f"{YT_API}/playlistItems", params={
        "part": "snippet", "playlistId": up, "maxResults": limit, "key": key})
    ids = [i["snippet"]["resourceId"]["videoId"] for i in (jget(r).get("items") or [])
           if i.get("snippet", {}).get("resourceId")]
    if not ids:
        return []
    r = await cl.get(f"{YT_API}/videos", params={
        "part": "snippet,statistics", "id": ",".join(ids), "key": key})
    out = []
    for v in (jget(r).get("items") or []):
        s, st = v.get("snippet", {}), v.get("statistics", {})
        out.append({
            "title": (s.get("title") or "")[:80],
            "views": st.get("viewCount"), "likes": st.get("likeCount"),
            "comments": st.get("commentCount"),
            "published": (s.get("publishedAt") or "")[:10],
            "url": f"https://youtu.be/{v.get('id')}",
        })
    return out


async def yt_comments(cl, key, video_url, limit=20):
    vid = video_url.rsplit("/", 1)[-1]
    r = await cl.get(f"{YT_API}/commentThreads", params={
        "part": "snippet", "videoId": vid, "maxResults": limit,
        "order": "relevance", "key": key})
    out = []
    for t in (jget(r).get("items") or []):
        s = (t.get("snippet") or {}).get("topLevelComment", {}).get("snippet", {})
        out.append({"author": s.get("authorDisplayName"),
                    "likes": s.get("likeCount"),
                    "text": strip(s.get("textDisplay", ""))[:140]})
    return out


async def scan_social(target, cfg, state):
    bl = []
    plat, _, handle = target.partition(":")
    plat = plat.strip().lower()
    handle = handle.strip().lstrip("@") or plat
    if plat not in ("tiktok", "instagram", "youtube", "twitter"):
        return {"blocks": [block("error", [{"error": "use tiktok:user | instagram:user | youtube:handle | twitter:user"}])]}

    await state.pct(10)
    ap = cfg.get("apify_key")
    yt = cfg.get("yt_key")

    if plat == "youtube" and yt:
        try:
            await state.note("youtube data api")
            async with mkcl(cfg, 25) as cl:
                ch = await yt_channel(cl, yt, handle)
                if not ch:
                    bl.append(block("channel", [{"state": "not found"}]))
                else:
                    st = ch.get("statistics", {})
                    sn = ch.get("snippet", {})
                    bl.append(block("channel", rows_of({
                        "title": sn.get("title"), "id": ch.get("id"),
                        "subs": st.get("subscriberCount"), "videos": st.get("videoCount"),
                        "views": st.get("viewCount"), "country": sn.get("country"),
                        "created": (sn.get("publishedAt") or "")[:10],
                        "description": (sn.get("description") or "")[:160],
                    })))
                    vids = await yt_videos(cl, yt, ch, 20)
                    bl.append(block("latest videos", vids, f"{len(vids)} pulled"))
                    if vids:
                        cm = await yt_comments(cl, yt, vids[0]["url"], 20)
                        bl.append(block("top comments", cm, f"on {vids[0]['title']}"))
            await state.pct(90)
        except Exception as ex:
            bl.append(block("youtube api", [{"error": f"{type(ex).__name__}: {str(ex)[:90]}"}]))

    if ap and not (plat == "youtube" and yt):
        actor, body = APIFY[plat]
        try:
            await state.note(f"apify · {actor}")
            async with mkcl(cfg, 240) as c:
                r = await asyncio.wait_for(c.post(
                    f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items",
                    params={"token": ap, "timeout": 220}, json=body(handle)), 230)
            items = jget(r)
            if not isinstance(items, list):
                bl.append(block("apify", [{"error": f"status {r.status_code}: {r.text[:120]}"}]))
            else:
                prof = {}
                rows = []
                for it in items[:30]:
                    if not prof:
                        prof = {
                            "author": it.get("authorMeta", {}).get("name") or it.get("ownerUsername") or it.get("channelName"),
                            "followers": it.get("authorMeta", {}).get("fans") or it.get("followersCount"),
                            "bio": (it.get("authorMeta", {}).get("signature") or "")[:140],
                        }
                    txt = (it.get("text") or it.get("caption") or it.get("title") or "")[:110]
                    rows.append({
                        "content": txt,
                        "likes": it.get("diggCount") or it.get("likesCount") or it.get("likes"),
                        "comments": it.get("commentCount") or it.get("commentsCount"),
                        "views": it.get("playCount") or it.get("viewCount") or it.get("views"),
                        "date": (it.get("createTimeISO") or it.get("timestamp") or "")[:10],
                        "url": it.get("webVideoUrl") or it.get("url"),
                    })
                if prof:
                    bl.append(block("profile", rows_of(prof)))
                bl.append(block("content", rows, f"{len(items)} items"))
                urls = [r["url"] for r in rows if r.get("url")][:3]
                if urls and plat in ("instagram", "tiktok"):
                    await state.note("pulling comments")
                    cm = await comments(plat, urls, ap, cfg)
                    if cm:
                        bl.append(block("comments", cm, f"{len(cm)} comments"))
        except Exception as ex:
            bl.append(block("apify", [{"error": f"{type(ex).__name__}: {str(ex)[:90]}"}]))

    if True:
        async with mkcl(cfg, 15) as cl:
            try:
                if plat == "tiktok":
                    bl += await tiktok_free(handle, cfg)
                    r = await cl.get(f"https://www.tiktok.com/@{handle}")
                    m = re.search(r'"followerCount":(\d+)', r.text)
                    v = re.search(r'"videoCount":(\d+)', r.text)
                    bio = re.search(r'"signature":"([^"]*)"', r.text)
                    bl.append(block("public profile", rows_of({
                        "handle": handle, "followers": m.group(1) if m else "",
                        "videos": v.group(1) if v else "",
                        "bio": bio.group(1)[:140] if bio else "",
                        "note": "add apify key for full content + comments",
                    })))
                elif plat == "instagram":
                    sess = await ig_session(handle, cfg)
                    if sess:
                        bl += sess
                    ok, info = await sp_instagram(cl, handle)
                    if not info:
                        hits = await web_search(f'site:instagram.com "{handle}"', cfg, 6)
                        for h in hits:
                            if "instagram.com" in (h.get("url") or "") and handle.lower() in h["url"].lower():
                                bl.append(block("web index", [{"found": h["url"],
                                                               "title": h.get("title", "")}],
                                                "instagram api blocked — confirmed via search index"))
                                break
                    bl.append(block("public profile", rows_of({"handle": handle, **info,
                                                               "note": "add apify key for posts + comments"})))
                elif plat == "youtube":
                    ok, _ = await sp_youtube(cl, handle)
                    bl.append(block("public profile", [{"handle": handle,
                                                        "exists": ok,
                                                        "note": "add yt key for videos + comments"}]))
            except Exception as ex:
                bl.append(block("public profile", [{"state": "unreachable",
                                                    "error": f"{type(ex).__name__}",
                                                    "note": "site blocked this network — add apify key for full content"}]))
    return {"blocks": bl}


# ---------- phone ----------

CC = {"1": "US/CA", "7": "RU/KZ", "20": "EG", "27": "ZA", "30": "GR", "31": "NL", "32": "BE",
      "33": "FR", "34": "ES", "39": "IT", "40": "RO", "41": "CH", "43": "AT", "44": "GB",
      "45": "DK", "46": "SE", "47": "NO", "48": "PL", "49": "DE", "51": "PE", "52": "MX",
      "54": "AR", "55": "BR", "56": "CL", "57": "CO", "60": "MY", "61": "AU", "62": "ID",
      "63": "PH", "64": "NZ", "65": "SG", "66": "TH", "81": "JP", "82": "KR", "84": "VN",
      "86": "CN", "90": "TR", "91": "IN", "92": "PK", "93": "AF", "94": "LK", "95": "MM",
      "98": "IR", "212": "MA", "213": "DZ", "216": "TN", "218": "LY", "234": "NG",
      "254": "KE", "351": "PT", "352": "LU", "353": "IE", "358": "FI", "380": "UA",
      "420": "CZ", "421": "SK", "972": "IL", "971": "AE", "966": "SA", "880": "BD",
      "886": "TW", "852": "HK", "855": "KH"}


async def scan_phone(p, cfg, state):
    await state.note("parsing number")
    raw = re.sub(r"[^\d+]", "", p)
    e164 = re.sub(r"[^\d]", "", raw)
    bl = []
    info = {"input": p, "e164": "+" + e164}
    for ln in (3, 2, 1):
        if e164[:ln] in CC:
            info["country"] = CC[e164[:ln]]
            info["national"] = e164[ln:]
            break
    info["length_ok"] = "likely" if 8 <= len(e164) <= 15 else "check"
    await state.pct(30)
    k = cfg.get("numverify_key")
    if k:
        try:
            async with mkcl(cfg, 15) as c:
                r = await c.get("http://apilayer.net/api/validate",
                                params={"access_key": k, "number": e164})
            j = jget(r)
            info.update({"carrier": j.get("carrier"), "line_type": j.get("line_type"),
                         "location": j.get("location"), "valid": j.get("valid")})
        except Exception:
            pass
    k = cfg.get("ipqs_key")
    if k:
        try:
            async with mkcl(cfg, 15) as c:
                r = await c.get(f"https://ipqualityscore.com/api/json/phone/{k}/{e164}")
            j = jget(r)
            info.update({"carrier2": j.get("carrier"), "line2": j.get("line_type"),
                         "fraud_score": j.get("fraud_score"), "active": j.get("active")})
        except Exception:
            pass
    bl.append(block("number", rows_of(info)))
    try:
        await state.note("live probes · telegram, whatsapp, truecaller, web")
        live = await probe_phone(e164, cfg)
        if live:
            bl.append(block("live checks", live, "fetched, not links"))
    except Exception:
        pass
    try:
        lk = await leak_providers(e164, cfg)
        if lk:
            bl.append(block("leak records", lk, f"{len(lk)} providers"))
    except Exception:
        pass
    await state.pct(80)
    bl.append(block("pivots", [
        {"engine": "truecaller", "url": f"https://www.truecaller.com/search/global/{e164}"},
        {"engine": "google", "url": f"https://www.google.com/search?q=%22{e164}%22"},
        {"engine": "whatsapp", "url": f"https://wa.me/{e164}"},
        {"engine": "telegram", "url": f"https://t.me/+{e164}"},
        {"engine": "viber", "url": f"viber://chat?number=%2B{e164}"},
    ]))
    bl.append(block("dorks", [{"dork": f'"{e164}"'}, {"dork": f'"{info.get("national","")}"'} ]))
    return {"blocks": bl}


# ---------- crypto ----------

async def scan_crypto(addr, cfg, state):
    a = addr.strip()
    bl = []
    if re.fullmatch(r"(bc1|[13])[a-zA-HJ-NP-Z0-9]{25,62}", a):
        try:
            async with mkcl(cfg, 20) as c:
                r = await c.get(f"https://blockchain.info/rawaddr/{a}")
            j = jget(r)
            bl.append(block("bitcoin", rows_of({
                "address": j.get("address"), "balance_sat": j.get("final_balance"),
                "total_received": j.get("total_received"), "txs": j.get("n_tx"),
                "first_seen": (j.get("txs") or [{}])[-1].get("time"),
            })))
        except Exception as ex:
            bl.append(block("bitcoin", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    elif re.fullmatch(r"0x[a-fA-F0-9]{40}", a):
        k = cfg.get("etherscan_key")
        if k:
            try:
                async with mkcl(cfg, 20) as c:
                    r = await c.get("https://api.etherscan.io/api", params={
                        "module": "account", "action": "balance", "address": a,
                        "tag": "latest", "apikey": k})
                bl.append(block("ethereum", rows_of(jget(r))))
            except Exception:
                pass
        else:
            bl.append(block("ethereum", [{"note": "add etherscan key"}]))
    bl.append(block("explorers", [
        {"engine": "blockchair", "url": f"https://blockchair.com/search?q={a}"},
        {"engine": "mempool", "url": f"https://mempool.space/address/{a}"},
        {"engine": "etherscan", "url": f"https://etherscan.io/address/{a}"},
        {"engine": "breadcrumbs", "url": f"https://www.breadcrumbs.app/explore?address={a}"},
    ]))
    return {"blocks": bl}


# ---------- geo ----------

async def scan_geo(q, cfg, state):
    bl = []
    m = re.match(r"\s*(-?\d+\.?\d*)\s*[, ]\s*(-?\d+\.?\d*)\s*$", q)
    if not m:
        try:
            async with mkcl(cfg, 15) as c:
                r = await c.get("https://nominatim.openstreetmap.org/search",
                                params={"q": q, "format": "json", "limit": 5},
                                headers={"User-Agent": "shadow-osint"})
            rows = [{"name": x.get("display_name"), "lat": x.get("lat"), "lon": x.get("lon"),
                     "type": x.get("type")} for x in (jget(r) or [])]
            bl.append(block("geocode", rows))
        except Exception as ex:
            bl.append(block("geocode", [{"error": str(ex)[:80]}]))
        return {"blocks": bl}
    lat, lon = m.group(1), m.group(2)
    try:
        async with mkcl(cfg, 15) as c:
            r = await c.get("https://nominatim.openstreetmap.org/reverse",
                            params={"lat": lat, "lon": lon, "format": "json"},
                            headers={"User-Agent": "shadow-osint"})
        j = jget(r)
        bl.append(block("place", rows_of({"name": j.get("display_name"),
                                          "address": j.get("address")})))
    except Exception as ex:
        bl.append(block("place", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    bl.append(block("map", [
        {"engine": "google maps", "url": f"https://www.google.com/maps?q={lat},{lon}"},
        {"engine": "osm", "url": f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}"},
        {"engine": "streetview", "url": f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat},{lon}"},
    ]))
    return {"blocks": bl}


# ---------- nuclear ----------

class Quiet:
    async def note(self, *a):
        pass

    async def pct(self, *a):
        pass


async def scan_nuclear(t, cfg, state):
    t = t.strip()
    jobs = []
    low = t.lower()
    if re.fullmatch(r"\+?\d{7,15}", re.sub(r"[\s-]", "", t)):
        jobs.append(("phone", re.sub(r"[^\d+]", "", t), scan_phone))
        jobs.append(("darkweb", t, scan_darkweb))
    elif re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", t):
        jobs.append(("ip", t, scan_ip))
        jobs.append(("darkweb", t, scan_darkweb))
    elif "@" in t and "." in t.split("@")[-1]:
        jobs += [("email", t, scan_email), ("username", t.split("@")[0], scan_username),
                 ("domain", t.split("@")[-1], scan_domain)]
    elif low.startswith("http://") or low.startswith("https://"):
        jobs.append(("image", t, scan_image))
    elif re.fullmatch(r"0x[a-fA-F0-9]{40}", t) or re.fullmatch(r"(bc1|[13])[a-zA-HJ-NP-Z0-9]{25,62}", t):
        jobs.append(("crypto", t, scan_crypto))
    elif "." in t and " " not in t and re.fullmatch(r"[a-z0-9\.\-]+\.[a-z]{2,}", low):
        jobs += [("domain", t, scan_domain), ("username", t.split(".")[0], scan_username)]
    else:
        jobs += [("username", t.lstrip("@"), scan_username), ("darkweb", t, scan_darkweb)]

    blocks = []
    done = 0
    lock = asyncio.Lock()

    async def run_one(kind, tgt, fn):
        nonlocal done
        try:
            r = await asyncio.wait_for(fn(tgt, cfg, Quiet()), 260)
            got = r.get("blocks", [])
        except Exception as ex:
            got = [block("error", [{"error": f"{type(ex).__name__}: {str(ex)[:90]}"}])]
        for b in got:
            b["t"] = f"{kind} · {b['t']}"
            blocks.append(b)
        async with lock:
            done += 1
            await state.note(f"nuclear {done}/{len(jobs)} · {kind} done")
            await state.pct(8 + int(done / len(jobs) * 82))

    await asyncio.gather(*[run_one(k, tg, fn) for k, tg, fn in jobs])
    return {"blocks": blocks, "modules": [k for k, _, _ in jobs]}



# ---------- comments ----------

async def comments(plat, urls, ap, cfg):
    actor = ("apify~instagram-comment-scraper" if plat == "instagram"
             else "clockworks~tiktok-comments-scraper")
    body = ({"directUrls": urls, "resultsLimit": 60} if plat == "instagram"
            else {"postURLs": urls, "commentsPerPost": 30, "maxRepliesPerComment": 0})
    try:
        async with mkcl(cfg, 200) as c:
            r = await asyncio.wait_for(c.post(
                f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items",
                params={"token": ap, "timeout": 180}, json=body), 195)
        items = jget(r)
        if not isinstance(items, list):
            return []
        out = []
        for it in items[:60]:
            out.append({
                "author": it.get("ownerUsername") or it.get("uniqueId") or it.get("username"),
                "text": strip(it.get("text") or it.get("comment") or "")[:130],
                "likes": it.get("likesCount") or it.get("diggCount") or it.get("likes"),
                "date": (it.get("timestamp") or it.get("createTimeISO") or "")[:10],
                "post": it.get("postUrl") or it.get("videoWebUrl") or "",
            })
        return out
    except Exception:
        return []


# ---------- exif ----------

def exif_gps(raw):
    try:
        if raw[6:10] != b"Exif":
            return None
        t = raw[10:]
        bo = ">" if t[:2] == b"\x4d\x4d" else "<"
        ifd = struct.unpack(bo + "I", t[4:8])[0]

        def entries(off):
            n = struct.unpack(bo + "H", t[off:off + 2])[0]
            out = {}
            for i in range(n):
                e = off + 2 + i * 12
                tag, typ, cnt = struct.unpack(bo + "HHI", t[e:e + 8])
                val = t[e + 8:e + 12]
                out[tag] = (typ, cnt, val, e + 8)
            return out

        def val(typ, cnt, raw4, abs_off):
            if typ == 3:
                return struct.unpack(bo + "H", raw4[:2])[0]
            if typ == 4:
                return struct.unpack(bo + "I", raw4)[0]
            if typ == 5:
                off = struct.unpack(bo + "I", raw4)[0]
                out = []
                for i in range(cnt):
                    a, b = struct.unpack(bo + "II", t[off + i * 8:off + i * 8 + 8])
                    out.append(a / b if b else 0)
                return out
            return None

        e0 = entries(ifd)
        if 0x8825 not in e0:
            return None
        typ, cnt, raw4, _ = e0[0x8825]
        gps_off = struct.unpack(bo + "I", raw4)[0]
        g = entries(gps_off)

        def dms(tag, ref_tag):
            if tag not in g or ref_tag not in g:
                return None
            typ, cnt, raw4, _ = g[tag]
            parts = val(typ, cnt, raw4, None) or []
            if len(parts) < 3:
                return None
            d = parts[0] + parts[1] / 60 + parts[2] / 3600
            typ, cnt, raw4, _ = g[ref_tag]
            ref = raw4[:1].decode("latin-1", "ignore")
            return -d if ref in ("S", "W") else d

        lat = dms(2, 1)
        lon = dms(4, 3)
        if lat is None or lon is None:
            return None
        alt = None
        if 6 in g:
            typ, cnt, raw4, _ = g[6]
            a = val(typ, cnt, raw4, None)
            if a:
                alt = round(a[0], 1)
        return {"lat": round(lat, 6), "lon": round(lon, 6), "alt": alt}
    except Exception:
        return None


# ---------- leaks ----------

LEAK_Q = ['"{v}" leak', '"{v}" dump', '"{v}" combo']


async def leak_providers(v, cfg):
    rows = []
    k = cfg.get("leakcheck_key")
    try:
        async with mkcl(cfg, 20) as c:
            r = await c.get("https://leakcheck.io/api/public",
                            params={"check": v, **({"key": k} if k else {})})
        j = jget(r)
        if r.status_code == 200 and j.get("found"):
            rows.append({"source": "leakcheck", "found": j.get("found"),
                         "sources": ", ".join(j.get("sources") or [])[:200]})
        elif r.status_code == 200:
            rows.append({"source": "leakcheck", "found": "clean"})
    except Exception:
        pass

    k = cfg.get("leakosint_key")
    if k:
        try:
            async with mkcl(cfg, 30) as c:
                r = await c.post("https://server.leakosint.com/",
                                 json={"token": k, "request": v, "limit": 100, "lang": "en"})
            j = jget(r)
            if j.get("List"):
                for name, data in list(j["List"].items())[:5]:
                    rows.append({"source": f"leakosint · {name}",
                                 "found": data.get("Info", {}).get("NumOfResults", ""),
                                 "data": strip(json.dumps(data.get("Data", [])))[:220]})
            elif j.get("Error"):
                rows.append({"source": "leakosint", "error": str(j["Error"])[:80]})
        except Exception:
            pass

    k = cfg.get("dehashed_key")
    u = cfg.get("dehashed_user")
    if k:
        try:
            import base64 as _b64
            auth = _b64.b64encode(f"{u}:{k}".encode()).decode()
            async with mkcl(cfg, 25) as c:
                r = await c.get("https://api.dehashed.com/search",
                                params={"query": v, "size": 50},
                                headers={"Authorization": f"Basic {auth}",
                                         "Accept": "application/json"})
            j = jget(r)
            for e in (j.get("entries") or [])[:40]:
                rows.append({"source": "dehashed",
                             "email": e.get("email"), "user": e.get("username"),
                             "ip": e.get("ip_address"), "db": e.get("database_name")})
        except Exception:
            pass

    k = cfg.get("breachdir_key")
    if k:
        try:
            async with mkcl(cfg, 25) as c:
                r = await c.get("https://breachdirectory.p.rapidapi.com/",
                                params={"func": "auto", "term": v},
                                headers={"x-rapidapi-key": k,
                                         "x-rapidapi-host": "breachdirectory.p.rapidapi.com"})
            j = jget(r)
            for x in (j.get("result") or [])[:40]:
                rows.append({"source": "breachdirectory",
                             "hash": x.get("password"), "sha1": x.get("sha1"),
                             "sources": ", ".join(x.get("sources") or [])[:120]})
        except Exception:
            pass
    return rows


async def scan_leaks(v, cfg, state):
    v = v.strip()
    await state.note("querying leak providers")
    bl = []
    await state.pct(5)
    rows = await leak_providers(v, cfg)
    if rows:
        bl.append(block("leak providers", rows, f"{len(rows)} records"))
    else:
        bl.append(block("leak providers", [{"state": "no key configured",
                                            "hint": "settings → leak databases"}]))
    await state.pct(20)

    addr = tor_addr(cfg)
    if addr:
        cl = torcl(cfg, 60)
        try:
            home = await asyncio.wait_for(cl.get(AHMIA_ONION), 40)
            hidden = ahmia_hidden(home.text)
            allh = []
            for i, qu in enumerate(LEAK_Q):
                qv = qu.format(v=v)
                params = {"q": qv}
                params.update(hidden)
                try:
                    await state.note(f"ahmia leak query {i+1}/{len(LEAK_Q)}")
                    r = await asyncio.wait_for(
                        cl.get(AHMIA_ONION + "search/", params=params), 30)
                    for h in parse_ahmia(r.text):
                        h["query"] = qv
                        allh.append(h)
                except Exception:
                    pass
                await state.pct(20 + int((i + 1) / len(LEAK_Q) * 55))
            seen, ded = set(), []
            for h in allh:
                key = h.get("onion", "")
                if key and key not in seen:
                    seen.add(key)
                    ded.append(h)
            ded = relevance(ded, v, strict=True)
            bl.append(block("ahmia · leak index", ded[:60],
                            f"{len(ded)} relevant onions" if ded else "no relevant hits"))
        except Exception as ex:
            bl.append(block("ahmia · leak index", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
        finally:
            await cl.aclose()
    else:
        bl.append(block("tor", [{"state": "offline", "hint": "start tor for onion leak index"}]))

    if cfg.get("intelx_key"):
        try:
            k = cfg["intelx_key"]
            async with mkcl(cfg, 25) as c:
                r = await asyncio.wait_for(c.post(
                    "https://2.intelx.io/phonebook/search", headers={"x-key": k},
                    json={"term": v, "maxresults": 50, "media": 0, "target": 0,
                          "timeout": 10}), 30)
                sid = jget(r).get("id")
                found = []
                if sid:
                    await asyncio.sleep(2)
                    r2 = await c.get("https://2.intelx.io/phonebook/search/result",
                                     params={"id": sid, "limit": 50}, headers={"x-key": k})
                    for x in (jget(r2).get("records") or [])[:50]:
                        found.append({"name": x.get("name"), "bucket": x.get("bucket")})
            bl.append(block("intelx", found, f"{len(found)} records"))
        except Exception:
            pass

    try:
        await state.note("searching the open web")
        for qq, lbl in ((f'"{v}" leak', "leak"), (f'"{v}" dump', "dump"),
                        (f'"{v}" password', "password")):
            hits = await web_search(qq, cfg, 8)
            if hits:
                bl.append(block(f"open web · {lbl}", hits, f"{len(hits)} hits"))
    except Exception:
        pass
    execq = []
    for src, dork in (("pastebin", "site:pastebin.com"), ("rentry", "site:rentry.co"),
                      ("github", "site:github.com"), ("telegram", "site:t.me"),
                      ("ghostbin", "ghostbin")):
        qq = f'{dork} "{v}"'
        hits = await web_search(qq, cfg, 5)
        execq.append({"engine": src, "query": qq, "found": len(hits)})
        if hits:
            bl.append(block(f"web · {src}", hits, f"{len(hits)} hits"))
    bl.append(block("engine queries", execq, "executed, not links"))
    return {"blocks": bl}


# ---------- agent ----------

AGENT_FN = {}


async def scan_agent(lead, cfg, state):
    if not brain.ready(cfg):
        return {"blocks": [block("agent", [{
            "state": "offline",
            "fix": "settings → AI / LLM → add an api key (deepseek, openai, openrouter, groq, local)",
            "why": "the agent needs a model to plan which modules to run",
        }])]}
    await state.note("agent planning")
    p = await brain.plan(cfg, lead)
    if not p:
        return {"blocks": [block("agent", [{"error": "planner returned nothing, try a clearer lead"}])]}
    bl = [block("plan", [{"module": t["kind"], "target": t["target"]} for t in p["targets"]],
                p.get("reasoning", "")[:120])]
    await state.pct(12)
    fn_map = {"username": scan_username, "email": scan_email, "phone": scan_phone,
              "domain": scan_domain, "ip": scan_ip, "image": scan_image,
              "darkweb": scan_darkweb, "leaks": scan_leaks, "crypto": scan_crypto,
              "geo": scan_geo, "whatsapp": scan_whatsapp, "web": scan_web,
              "platform": scan_platform}
    done = 0
    for t in p["targets"]:
        fn = fn_map.get(t["kind"])
        if not fn:
            continue
        await state.note(f"agent → {t['kind']} {t['target']}")
        try:
            r = await asyncio.wait_for(fn(t["target"], cfg, Quiet()), 260)
            for b in r.get("blocks", []):
                b["t"] = f"{t['kind']} · {b['t']}"
                bl.append(b)
        except Exception as ex:
            bl.append(block(f"{t['kind']} · error",
                            [{"error": f"{type(ex).__name__}: {str(ex)[:80]}"}]))
        done += 1
        await state.pct(12 + int(done / max(1, len(p["targets"])) * 80))
    return {"blocks": bl, "modules": [t["kind"] for t in p["targets"]]}


# ---------- meta extraction ----------

TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
META_RE = re.compile(r"<meta\s+[^>]*>", re.I)
ATTR_RE = re.compile(r'([a-zA-Z:-]+)\s*=\s*["\']([^"\']*)')


def extract_meta(html):
    out = {}
    head = html[:40000]
    for tag in META_RE.findall(head)[:60]:
        at = dict(ATTR_RE.findall(tag))
        key = (at.get("property") or at.get("name") or "").lower()
        val = at.get("content")
        if not key or not val:
            continue
        if key in ("og:title", "og:description", "og:image", "twitter:title",
                   "twitter:image", "description", "profile:username"):
            val = strip(val)[:120]
            if val and key not in out:
                out[key] = val
    if "og:title" not in out:
        m = TITLE_RE.search(head)
        if m:
            t = strip(m.group(1))[:80]
            if t:
                out["title"] = t
    return {k.replace("og:", "").replace("twitter:", "tw_"): v
            for k, v in list(out.items())[:5]}


# ---------- open web search ----------

DDG_HTML = "https://html.duckduckgo.com/html/"
SEARCH_HDR = {"Accept": "text/html,application/xhtml+xml",
              "Accept-Language": "en-US,en;q=0.9",
              "Accept-Encoding": "identity"}
SNIP_RE = re.compile(r'class="result__snippet"[^>]*>(.*?)</(?:a|div)>', re.S)


async def ddg_curl(q, cfg):
    try:
        import shutil
        if not shutil.which("curl"):
            return ""
        url = DDG_HTML + "?" + urllib.parse.urlencode({"q": q})
        p = await asyncio.create_subprocess_exec(
            "curl", "-s", "-m", "20", "-L", "-A", UA,
            "-H", "Accept-Encoding: identity",
            "-H", "Accept: text/html,application/xhtml+xml",
            "-H", "Accept-Language: en-US,en;q=0.9",
            url, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        try:
            out, _ = await asyncio.wait_for(p.communicate(), 25)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
            return ""
        return out.decode("utf-8", "replace")
    except Exception:
        return ""


def parse_ddg(html, n=10):
    rows, snips = [], SNIP_RE.findall(html)
    for i, (href, title) in enumerate(DDG_A.findall(html)):
        url = ddg_target(href.replace("&amp;", "&"))
        if not url.startswith("http") or "duckduckgo.com" in url:
            continue
        rows.append({"title": strip(title)[:80], "url": url,
                     "snippet": strip(snips[i])[:120] if i < len(snips) else ""})
        if len(rows) >= n:
            break
    return rows


async def _serp(q, cfg, n):
    key = cfg.get("serpapi_key")
    if not key:
        return []
    for attempt in range(2):
        try:
            async with mkcl(cfg, 20) as c:
                r = await asyncio.wait_for(c.get("https://serpapi.com/search", params={
                    "engine": "google", "q": q, "num": n, "api_key": key}), 25)
            rows = [{"title": x.get("title", "")[:80], "url": x.get("link", ""),
                     "snippet": (x.get("snippet") or "")[:120], "src": "serpapi"}
                    for x in (jget(r).get("organic_results") or [])[:n]]
            if rows:
                return rows
        except Exception:
            pass
        await asyncio.sleep(0.6)
    return []


async def _free(q, cfg, n):
    out = []
    try:
        async with mkcl(cfg, 15) as c:
            r = await asyncio.wait_for(c.get(DDG_HTML, params={"q": q},
                                             headers=SEARCH_HDR), 20)
        out = parse_ddg(r.text, n)
    except Exception:
        out = []
    if not out:
        out = parse_ddg(await ddg_curl(q, cfg), n)
    if not out:
        out = await bing_rss(q, cfg, n)
    if not out:
        out = await marginalia(q, cfg, n)
    for x in out:
        x["src"] = "free"
    return out


async def web_search(q, cfg, n=10):
    paid = []
    try:
        paid = await asyncio.wait_for(_serp(q, cfg, n), 22) or []
    except Exception:
        paid = []
    if len(paid) >= 3:
        return paid[:n]
    free = []
    try:
        free = await asyncio.wait_for(_free(q, cfg, n), 20) or []
    except Exception:
        free = []
    merged, seen = [], set()
    for row in paid + free:
        u = (row.get("url") or "").rstrip("/")
        if not u or u in seen:
            continue
        seen.add(u)
        merged.append(row)
        if len(merged) >= n:
            break
    return merged


async def scan_web(q, cfg, state):
    q = q.strip()
    bl = []
    await state.pct(20)
    rows = await web_search(q, cfg, 15)
    if rows:
        bl.append(block("search results", rows, f"{len(rows)} hits"))
    else:
        bl.append(block("search results", [{
            "state": "every engine refused this network",
            "fix": "add serpapi_key in settings (google search + lens), or use a different network",
        }], "0 hits"))
    await state.pct(55)
    dorks = await asyncio.gather(*[web_search(d, cfg, 3) for d in
                                   (f'"{q}" filetype:pdf', f'"{q}" site:github.com',
                                    f'"{q}" pastebin', f'"{q}" email')])
    for i, d in enumerate(("pdf", "github", "pastebin", "email")):
        if dorks[i]:
            bl.append(block(f"· {d}", dorks[i][:3]))
    await state.pct(85)
    bl.append(block("engines", [
        {"engine": "google", "url": f"https://www.google.com/search?q={urllib.parse.quote(q)}"},
        {"engine": "bing", "url": f"https://www.bing.com/search?q={urllib.parse.quote(q)}"},
        {"engine": "yandex", "url": f"https://yandex.com/search/?text={urllib.parse.quote(q)}"},
        {"engine": "ddg", "url": f"https://duckduckgo.com/?q={urllib.parse.quote(q)}"},
    ]))
    return {"blocks": bl}


# ---------- discord ----------

async def scan_discord(uid, cfg, state):
    uid = uid.strip().split("/")[-1]
    bl = []
    tok = cfg.get("discord_token")
    if not tok or not uid.isdigit():
        return {"blocks": [block("discord", [{
            "state": "needs id + bot token",
            "hint": "settings → social → discord bot token",
            "note": "username → id requires the gateway; id lookup works with a token",
        }])]}
    try:
        async with mkcl(cfg, 15) as c:
            r = await c.get(f"https://discord.com/api/v10/users/{uid}",
                            headers={"Authorization": f"Bot {tok}"})
        j = jget(r)
        if j.get("id"):
            bl.append(block("user", rows_of({
                "id": j.get("id"), "username": j.get("username"),
                "global_name": j.get("global_name"), "bot": j.get("bot"),
                "avatar": f"https://cdn.discordapp.com/avatars/{uid}/{j.get('avatar')}.png" if j.get("avatar") else "",
            })))
        else:
            bl.append(block("user", [{"error": f"status {r.status_code}"}]))
    except Exception as ex:
        bl.append(block("user", [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}]))
    bl.append(block("lookup", [
        {"engine": "discord.id", "url": f"https://discord.id/?id={uid}"},
        {"engine": "discord lookup", "url": f"https://discordlookup.com/user/{uid}"},
    ]))
    return {"blocks": bl}


# ---------- live pivot probes ----------

async def probe_phone(e164, cfg):
    out = []
    async with mkcl(cfg, 12) as c:
        async def get(u, **kw):
            try:
                return await asyncio.wait_for(c.get(u, **kw), 14)
            except Exception:
                return None
        r = await get(f"https://t.me/+{e164}")
        if r is not None:
            hit = "tgme_page_title" in r.text
            m = re.search(r'<meta property="og:title" content="([^"]*)"', r.text or "")
            out.append({"check": "telegram link", "result": "resolves" if hit else "nothing",
                        "detail": strip(m.group(1))[:60] if (hit and m) else ""})
        r = await get(f"https://wa.me/{e164}", headers={"Accept-Encoding": "identity"})
        if r is not None:
            low = (r.text or "").lower()
            state = "blocked"
            if "invalid" in low or "not on whatsapp" in low:
                state = "not on whatsapp"
            elif "whatsapp" in low:
                state = "chat page loads"
            out.append({"check": "whatsapp", "result": state, "detail": "wa.me"})
        r = await get(f"https://www.truecaller.com/search/global/{e164}")
        if r is not None:
            low = (r.text or "").lower()
            name = re.search(r'"name"\s*:\s*"([^"]{2,40})"', r.text or "")
            out.append({"check": "truecaller",
                        "result": "hit" if name else ("blocked" if r.status_code != 200 else "no name"),
                        "detail": strip(name.group(1)) if name else ""})
    hits = await web_search(f'"{e164}"', cfg, 6)
    for h in hits[:4]:
        out.append({"check": "web", "result": h["title"][:60], "detail": h["url"]})
    return out


async def scan_pivots(q, kind, cfg, state):
    bl = [block("checks", await probe_phone(re.sub(r"[^\d]", "", q), cfg),
                "live, not links")]
    return bl


# ---------- deterministic pattern brain ----------

BIG = {"telegram", "instagram", "tiktok", "twitter", "github", "youtube",
       "facebook", "discord", "linkedin", "reddit", "twitch"}


def _rows(blocks, *keys):
    for b in blocks:
        t = (b.get("t") or "").lower()
        if any(k in t for k in keys):
            return b.get("rows") or []
    return []


def _kv(rows):
    return {r.get("k"): r.get("v") for r in rows if r.get("k")}


def patterns(blocks, kind, target):
    if len(blocks) < 3:
        return []
    out = []

    def add(sig, detail, conf="med"):
        out.append({"signal": sig, "detail": detail, "confidence": conf})

    acc = _rows(blocks, "accounts")
    soft = _rows(blocks, "soft matches")
    if acc:
        sites = [str(r.get("site", "")) for r in acc]
        big = [s for s in sites if s in BIG]
        add("identity surface", f"{len(sites)} confirmed accounts" +
            (f" · high-signal: {', '.join(big[:6])}" if big else ""), "high")
        if len(sites) >= 25:
            add("handle reuse", "handle is reused broadly — treat as generic, not unique", "med")
        if "telegram" in sites:
            add("telegram", "account resolves — check channel/group memberships for graph edges", "high")
        if "instagram" in sites and len(soft) > 10:
            add("platform noise", f"{len(soft)} soft matches — most are 200-pages, verify manually", "low")
    if re.fullmatch(r"[a-z0-9_]{6,40}", str(target).lower() or ""):
        h = str(target).lower()
        if h.count("_") >= 3:
            add("phrase handle", "handle reads like a sentence, not a name — expect no personal signal", "high")
        elif h.count("_") == 0 and len(h) > 14:
            add("long handle", "long single-token handle — often a phrase or brand, not a person", "med")
    if soft and len(soft) > 40:
        add("false positive pressure", f"{len(soft)} unverified 200s — do not report them as found", "high")

    ident = _kv(_rows(blocks, "identity"))
    if ident:
        dom = ident.get("domain", "")
        loc = ident.get("local", "")
        if ident.get("disposable") == "yes":
            add("disposable email", "domain is a throwaway provider — identity is low-trust", "high")
        if ident.get("role_account") == "yes":
            add("role account", "local part is a role address (admin/info/sales) — likely shared", "med")
        if dom and dom in FREE:
            add("free provider", f"{dom} gives no org affiliation — pivot on the handle instead", "med")
        if loc and acc and any(loc.lower() in str(r.get("url", "")).lower() for r in acc):
            add("email ↔ handle", "email local part matches a confirmed account handle", "high")

    num = _kv(_rows(blocks, "number"))
    if num:
        c = num.get("country", "")
        region = num.get("region_hint", "")
        add("number origin", f"country {c} · line {num.get('line_type') or 'unknown'}", "med")
        if region and c and region not in c:
            add("region mismatch", f"number country {c} vs operator region {region}", "low")
        if num.get("length_ok") == "check":
            add("number format", "length looks off for the detected country code", "med")

    net = _kv(_rows(blocks, "network"))
    if net:
        if str(net.get("proxy")) == "True":
            add("proxy exit", "ip is flagged as proxy/vpn — geolocation is not the operator's real location", "high")
        if str(net.get("hosting")) == "True":
            add("hosting ip", "datacenter address — infrastructure, not a person", "high")

    rd = _kv(_rows(blocks, "rdap"))
    ev = {}
    try:
        ev = json.loads(rd.get("events", "{}")) if rd.get("events") else {}
    except Exception:
        ev = {}
    reg = ev.get("registration") or ""
    if reg and reg[:4].isdigit():
        age = time.gmtime().tm_year - int(reg[:4])
        if age <= 1:
            add("new domain", f"registered {reg[:10]} — young infrastructure, treat as disposable or fresh op", "high")
        else:
            add("domain age", f"registered {reg[:10]} ({age}y)", "med")

    leak = _rows(blocks, "leak providers")
    if leak:
        tot = 0
        for r in leak:
            try:
                tot += int(r.get("found") or 0)
            except Exception:
                pass
        if tot:
            add("leak exposure", f"{tot} records surfaced in paid providers", "high")
        elif any(str(r.get("found")) == "clean" for r in leak):
            add("leak exposure", "clean in connected providers — absence of evidence, not evidence of absence", "low")

    onions = _rows(blocks, "onion")
    if onions:
        cites = {}
        for r in onions:
            c = r.get("cite") or r.get("onion") or ""
            if c:
                cites[c] = cites.get(c, 0) + 1
        add("darkweb footprint", f"{len(onions)} indexed onions across {len(cites)} hosts", "med")
        rep = [c for c, n in cites.items() if n >= 3]
        if rep:
            add("repeat hosts", f"{len(rep)} onions repeat the same result — likely mirrors or SEO junk", "low")

    web = _rows(blocks, "open web", "search results")
    if web:
        add("open web", f"{len(web)} pages mention the target — read before relying", "med")

    if not out:
        add("thin surface", "no strong signals — widen the handle, try email/phone pivots", "low")
    return out[:10]


# ---------- third-party platform apis ----------

PLAT_KEY = {
    "telegram": "telegram_api_url", "instagram": "instagram_api_url",
    "facebook": "facebook_api_url", "tiktok": "tiktok_api_url",
    "whatsapp": "whatsapp_api_url", "custom": "custom_api_url",
}


def flat_rows(j, depth=0):
    out = []
    if isinstance(j, dict):
        for k, v in j.items():
            if isinstance(v, (str, int, float, bool)) and v not in ("", None):
                out.append({"field": str(k)[:40], "value": str(v)[:180]})
            elif isinstance(v, list):
                for i, x in enumerate(v[:10]):
                    for r in flat_rows(x, depth + 1):
                        out.append({"field": f"{k}[{i}].{r['field']}"[:48], "value": r["value"]})
            elif isinstance(v, dict) and depth < 3:
                for r in flat_rows(v, depth + 1):
                    out.append({"field": f"{k}.{r['field']}"[:48], "value": r["value"]})
    elif isinstance(j, list):
        for i, x in enumerate(j[:10]):
            for r in flat_rows(x, depth + 1):
                out.append({"field": f"[{i}].{r['field']}"[:48], "value": r["value"]})
    return out[:40]


def parse_custom(cfg):
    raw = (cfg.get("custom_apis") or "").strip()
    if not raw:
        return []
    try:
        import json as _j
        data = _j.loads(raw)
        return [x for x in data if isinstance(x, dict) and x.get("url")][:10]
    except Exception:
        return []


async def custom_lookup(q, cfg):
    rows = []
    for item in parse_custom(cfg):
        url = str(item.get("url", ""))
        url = url.replace("{q}", urllib.parse.quote(str(q))).replace(
            "{key}", urllib.parse.quote(str(item.get("key", ""))))
        note = item.get("note") or item.get("name") or "custom"
        try:
            async with mkcl(cfg, 20) as c:
                r = await asyncio.wait_for(c.get(url), 25)
            j = jget(r)
            flat = flat_rows(j) if j else [{"raw": (r.text or "")[:200]}]
            for x in flat[:12]:
                rows.append({"api": note, "field": x.get("field"), "value": x.get("value")})
            if not flat:
                rows.append({"api": note, "field": "status", "value": r.status_code})
        except Exception as ex:
            rows.append({"api": note, "field": "error", "value": type(ex).__name__})
    return rows


async def platform_lookup(platform, q, cfg):
    if platform == "custom":
        rows = await custom_lookup(q, cfg)
        return rows, ("" if rows else "no custom apis")
    key = PLAT_KEY.get(platform)
    if not key:
        return [], "unknown platform"
    url = (cfg.get(key) or "").strip()
    if not url:
        return [], "no url"
    kk = cfg.get(key.replace("_url", "_key"), "")
    url = url.replace("{q}", urllib.parse.quote(str(q))).replace("{key}", urllib.parse.quote(kk))
    try:
        async with mkcl(cfg, 25) as c:
            r = await asyncio.wait_for(c.get(url, headers={"Authorization": f"Bearer {kk}"} if kk else {}), 30)
        j = jget(r)
        if not j:
            return [{"status": r.status_code, "body": r.text[:180]}], ""
        rows = flat_rows(j)
        return rows or [{"status": r.status_code, "body": r.text[:180]}], ""
    except Exception as ex:
        return [{"error": f"{type(ex).__name__}: {str(ex)[:70]}"}], ""


async def scan_platform(target, cfg, state):
    plat, _, q = target.partition(":")
    plat = plat.strip().lower()
    q = q.strip().lstrip("@") or plat
    rows, why = await platform_lookup(plat, q, cfg)
    if why == "no url":
        return {"blocks": [block(plat, [{
            "state": "not configured",
            "add": f"settings → third-party apis → {plat} api url",
        }])]}
    return {"blocks": [block(f"{plat} · third-party api", rows, f"{len(rows)} fields")]}


# ---------- whatsapp ----------

async def scan_whatsapp(num, cfg, state):
    e164 = re.sub(r"[^\d]", "", num)
    bl = []
    await state.pct(25)
    async with mkcl(cfg, 15) as c:
        try:
            r = await c.get(f"https://wa.me/{e164}", headers={"Accept-Encoding": "identity"})
            low = (r.text or "").lower()
            state_s = "chat page loads"
            if "invalid" in low or "not on whatsapp" in low:
                state_s = "not registered"
            bl.append(block("wa.me", [{"number": e164, "result": state_s,
                                        "url": f"https://wa.me/{e164}"}]))
        except Exception as ex:
            bl.append(block("wa.me", [{"error": f"{type(ex).__name__}: {str(ex)[:60]}"}]))
    if cfg.get("whatsapp_api_url"):
        rows, _ = await platform_lookup("whatsapp", e164, cfg)
        if rows:
            bl.append(block("whatsapp api", rows, f"{len(rows)} fields"))
    bl.append(block("link", [{"url": f"https://wa.me/{e164}"}]))
    return {"blocks": bl}


# ---------- real reverse image upload ----------

def _imgs_from_html(html, pat, limit=24):
    out = []
    for m in re.findall(pat, html)[:limit]:
        u = m if isinstance(m, str) else (m[0] if m else "")
        if u.startswith("http") and u not in out:
            out.append(u)
    return out


def parse_yandex_sites(txt, limit=20):
    i = txt.find('"sites":[')
    if i < 0:
        return []
    seg = txt[i + 9:]
    rows = []
    for chunk in seg.split('},{"title":"')[1:]:
        title = chunk.split('"', 1)[0]
        u = re.search(r'"url":"(https?://[^"]+)"', chunk)
        th = re.search(r'"thumb":\{"url":"([^"]+)"', chunk)
        dom = re.search(r'"domain":"([^"]+)"', chunk)
        if not u:
            continue
        thumb = th.group(1) if th else ""
        if thumb.startswith("//"):
            thumb = "https:" + thumb
        rows.append({"title": strip(title)[:70],
                     "site": dom.group(1) if dom else "",
                     "url": u.group(1).split("?utm_")[0],
                     "thumb": thumb})
        if len(rows) >= limit:
            break
    return rows


async def catbox_upload(raw, mime, cfg):
    try:
        async with mkcl(cfg, 60) as c:
            r = await asyncio.wait_for(c.post(
                "https://catbox.moe/user/api.php", data={"reqtype": "fileupload"},
                files={"fileToUpload": ("image.jpg", raw, mime)}), 60)
        url = r.text.strip()
        return url if url.startswith("http") else ""
    except Exception:
        try:
            async with mkcl(cfg, 60) as c:
                r = await asyncio.wait_for(c.post(
                    "https://uguu.se/upload.php",
                    files={"files[]": ("image.jpg", raw, mime)}), 60)
            j = jget(r)
            return (j.get("files") or [{}])[0].get("url", "")
        except Exception:
            return ""


async def yandex_reverse_url(img_url, cfg):
    try:
        async with mkcl(cfg, 60) as c:
            r = await asyncio.wait_for(c.get(
                "https://yandex.com/images/search",
                params={"rpt": "imageview", "url": img_url}), 60)
            txt = html_unescape(r.text)
            m = re.search(r'"cbirId":"([^"]+)"', txt)
            if not m:
                return [], img_url
            cid = m.group(1)
            r2 = await asyncio.wait_for(c.get(
                "https://yandex.com/images/search",
                params={"rpt": "imageview", "cbir_id": cid, "cbir_page": "sites"}), 60)
            rows = parse_yandex_sites(html_unescape(r2.text))
        res = f"https://yandex.com/images/search?rpt=imageview&cbir_id={urllib.parse.quote(cid)}&cbir_page=sites"
        return rows, res
    except Exception:
        return [], ""


async def yandex_reverse(raw, mime, cfg):
    url = await catbox_upload(raw, mime, cfg)
    if not url:
        return [], ""
    rows, res = await yandex_reverse_url(url, cfg)
    return rows, (res or url)


async def bing_reverse(raw, mime, cfg, url=None):
    url = url or await catbox_upload(raw, mime, cfg)
    if not url:
        return [], ""
    try:
        async with mkcl(cfg, 60) as c:
            r = await asyncio.wait_for(c.get(
                "https://www.bing.com/images/searchbyimage",
                params={"cbir": "sbi", "imgurl": url}), 60)
            txt = html_unescape(r.text)
        rows = []
        for m in re.finditer(r'"murl":"(https?://[^"]+)"', txt):
            u = m.group(1)
            if u not in [x["url"] for x in rows]:
                rows.append({"match": "", "url": u[:120]})
        return rows[:20], str(r.url)
    except Exception:
        return [], ""


async def google_reverse(raw, mime, cfg, url=None):
    url = url or await catbox_upload(raw, mime, cfg)
    if not url:
        return [], ""
    try:
        async with mkcl(cfg, 60) as c:
            r = await asyncio.wait_for(c.get(
                "https://lens.google.com/uploadbyurl",
                params={"url": url, "hl": "en"}), 60)
            if r.status_code != 200:
                return [], ""
            url = str(r.url)
            html = r.text
        rows = []
        for m in re.finditer(r'"(https?://[^"\\]+?\.(?:jpg|jpeg|png|webp))"', html):
            u = m.group(1)
            if u not in [x["url"] for x in rows]:
                rows.append({"match": "", "url": u})
        return rows[:20], url
    except Exception:
        return [], ""


async def saucenao_file(raw, mime, cfg):
    try:
        async with mkcl(cfg, 60) as c:
            data = {"db": "999", "numres": "8"}
            if cfg.get("saucenao_key"):
                data["api_key"] = cfg["saucenao_key"]
                data["output_type"] = "2"
            r = await asyncio.wait_for(c.post(
                "https://saucenao.com/search.php", data=data,
                files={"file": ("image.jpg", raw, mime)}), 60)
        j = jget(r)
        rows, imgs = [], []
        for h in (j.get("results") or [])[:8]:
            d = h.get("data", {})
            rows.append({"similarity": h.get("header", {}).get("similarity"),
                         "title": (d.get("title") or d.get("source") or "")[:60],
                         "url": (d.get("ext_urls") or [""])[0]})
            th = h.get("header", {}).get("thumbnail")
            if th:
                imgs.append(th)
        if not rows:
            for m in re.finditer(r'<img[^>]+src="(https://[^"]+)"', r.text):
                imgs.append(m.group(1))
        return rows, imgs, "https://saucenao.com/search.php"
    except Exception:
        return [], [], ""


async def reverse_image(raw, mime, cfg, state):
    engines = []
    open_links = []
    thumbs = []

    await state.note("uploading image to a public mirror")
    pub = await catbox_upload(raw, mime, cfg)
    if not pub:
        return [], [], []
    await state.note("uploading image · yandex")
    rows, url = await yandex_reverse_url(pub, cfg)
    if url:
        open_links.append({"engine": "yandex", "url": url})
    if rows:
        for r in rows:
            if isinstance(r, dict) and r.get("thumb"):
                thumbs.append({"thumb": r["thumb"], "source": r.get("site") or "yandex",
                               "title": r.get("title", ""), "link": r.get("url", "")})
        engines.append({"engine": "yandex", "rows": rows, "url": url})

    await state.note("uploading image · bing")
    rows, url = await bing_reverse(raw, mime, cfg, pub)
    if rows:
        engines.append({"engine": "bing", "rows": rows, "url": url})

    await state.note("uploading image · google lens")
    rows, url = await google_reverse(raw, mime, cfg, pub)
    if rows:
        for r in rows[:8]:
            thumbs.append({"thumb": r["url"], "source": "google lens",
                           "title": "", "link": url})
        engines.append({"engine": "google lens", "rows": rows, "url": url})

    await state.note("uploading image · saucenao")
    rows, imgs, url = await saucenao_file(raw, mime, cfg)
    if rows:
        engines.append({"engine": "saucenao", "rows": rows, "url": url})
    for u in imgs:
        if isinstance(u, str):
            thumbs.append({"thumb": u, "source": "saucenao", "title": "", "link": url})
    return engines, open_links, thumbs


# ---------- single platform checks (fast path) ----------

def og_meta(body, prop):
    pats = [r'<meta[^>]+property=["\']%s["\'][^>]+content=["\']([^"\']*)' % prop,
            r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+property=["\']%s["\']' % prop]
    for p_ in pats:
        m = re.search(p_, body or "", re.I)
        if m:
            return strip(m.group(1))[:200]
    return ""


async def scan_telegram(h, cfg, state):
    h = (h or "").strip().lstrip("@").lower()
    bl = []
    urls = [f"https://t.me/{h}", f"https://telegram.me/{h}",
            f"https://t.me/s/{h}", f"https://t.me/{h}?embed=1"]
    body = ""
    codes = []
    attempts = 0

    async with mkcl(cfg, 15) as c:
        for u in urls:
            for _ in range(2):
                attempts += 1
                await state.note(f"trying {u.split('://')[1]}")
                try:
                    r = await asyncio.wait_for(c.get(u), 15)
                    codes.append(r.status_code)
                    t = r.text or ""
                    if "tgme_page_title" in t or "tgme_page_extra" in t or "tgme_page_photo" in t:
                        body = t
                        break
                    if "tgme_page_description" in t and not body:
                        body = t
                except Exception as ex:
                    codes.append(type(ex).__name__)
                await asyncio.sleep(0.4)
            if "tgme_page_title" in body or "tgme_page_extra" in body:
                break

    exists = ("tgme_page_title" in body or "tgme_page_extra" in body
              or "tgme_page_photo" in body)
    if exists:
        name = og_meta(body, "og:title")
        desc = og_meta(body, "og:description")
        if not desc:
            try:
                async with mkcl(cfg, 12) as c2:
                    er = await asyncio.wait_for(
                        c2.get(f"https://t.me/{h}?embed=1&discussion=1"), 15)
                eb = er.text or ""
                desc = re.search(r'<meta property="og:description" content="([^"]*)"', eb) or \
                       re.search(r'tgme_page_description[^>]*>(.*?)</div>', eb, re.S)
                if not name:
                    name = og_meta(eb, "og:title")
            except Exception:
                pass
        extra = re.search(r'tgme_page_extra">([^<]*)<', body)
        bl.append(block("telegram", rows_of({
            "handle": "@" + h,
            "name": name,
            "bio": desc,
            "members/subscribers": strip(extra.group(1))[:60] if extra else "",
            "url": f"https://t.me/{h}",
        }), "confirmed"))
    elif body:
        bl.append(block("telegram", rows_of({
            "handle": "@" + h, "state": "not found on t.me", "url": f"https://t.me/{h}",
        })))
    else:
        bl.append(block("telegram", rows_of({
            "state": "t.me unreachable from this machine",
            "tried": f"{attempts} requests",
            "codes": ", ".join(str(x) for x in codes[-4:]),
            "fix": "check your connection / firewall, or add a proxy in settings",
        })))
    await state.pct(55)

    if not exists:
        try:
            await state.note("telegram variants")
            async with mkcl(cfg, 12) as c:
                for v in handle_variants(h)[:3]:
                    try:
                        rr = await asyncio.wait_for(c.get(f"https://t.me/{v}"), 12)
                        tt = rr.text or ""
                        if "tgme_page_title" in tt or "tgme_page_extra" in tt:
                            nm = og_meta(tt, "og:title")
                            bl.append(block("telegram variant hit", rows_of({
                                "handle": "@" + v,
                                "name": nm,
                                "url": f"https://t.me/{v}",
                            })))
                            break
                    except Exception:
                        continue
        except Exception:
            pass

    try:
        ch = await tg_channel(h, cfg)
        for b in ch:
            bl.append(b)
    except Exception:
        pass

    try:
        await state.note("web index")
        hits = await asyncio.wait_for(web_search(f'site:t.me "{h}"', cfg, 6), 25)
        rows = [{"title": x["title"], "url": x["url"]} for x in hits
                if "t.me/" in (x.get("url") or "")]
        if rows:
            bl.append(block("web index", rows, f"{len(rows)} hits"))
    except Exception:
        pass
    return {"blocks": bl}


PLAT_CHECK = {"telegram": scan_telegram}


async def scan_platform_check(target, cfg, state):
    plat, _, h = target.partition(":")
    plat = plat.strip().lower()
    if plat == "telegram":
        return await scan_telegram(h, cfg, state)
    return await scan_social(f"{plat}:{h}", cfg, state)


# ---------- interest inference + enrichment ----------

INTERESTS = {
    "security / hacking": ["hack", "root", "exploit", "pentest", "cyber", "ctf", "kernel",
                           "malware", "reverse", "osint", "cve", "red team", "blue team",
                           "0day", "bug bounty", "infosec", "shell", "sudo"],
    "football": ["football", "soccer", "fifa", "striker", "messi", "ronaldo", "goal",
                 "premier league", "uefa"],
    "gym / fitness": ["gym", "fitness", "workout", "lift", "bodybuild", "gains", "calisthenics"],
    "music": ["music", "producer", "beat", "dj", "guitar", "rap", "hiphop", "album", "soundcloud"],
    "gaming": ["gamer", "gaming", "steam", "valorant", "csgo", "minecraft", "fortnite",
               "league", "dota", "roblox", "esports"],
    "crypto": ["crypto", "bitcoin", "btc", "eth", "web3", "defi", "nft", "trader", "blockchain"],
    "development": ["dev", "coder", "developer", "engineer", "python", "rust", "javascript",
                    "github", "backend", "frontend", "linux"],
    "anime": ["anime", "manga", "otaku", "waifu", "jrpg"],
    "cars / bikes": ["car", "drift", "jdm", "motorcycle", "bike", "turbo"],
    "photography": ["photo", "photography", "camera", "lens", "shoot"],
}

PLATFORM_FOR = {
    "security / hacking": ["github", "keybase", "reddit", "gitlab"],
    "football": ["reddit", "twitter"],
    "gym / fitness": ["reddit", "twitch"],
    "music": ["soundcloud", "bandcamp", "lastfm"],
    "gaming": ["steam", "twitch", "roblox"],
    "crypto": ["github", "reddit"],
    "development": ["github", "gitlab", "pypi", "stackoverflow"],
    "anime": ["myanimelist", "anilist"],
    "cars / bikes": ["reddit", "twitch"],
    "photography": ["flickr", "500px", "unsplash"],
}


def infer_interests(text):
    low = (text or "").lower()
    hits = []
    for cat, words in INTERESTS.items():
        found = [w for w in words if w in low]
        if found:
            hits.append((cat, found[:3]))
    return hits


async def check_site(name, handle, cfg):
    entry = next((p for p in P if p[0] == name), None)
    if not entry:
        return None
    _, tpl, marks = entry
    url = tpl.format(handle)
    if name in SPECIAL:
        try:
            ok, info = await asyncio.wait_for(SPECIAL[name](mkcl(cfg, 12), handle), 15)
            if ok:
                return {"site": name, "state": "confirmed", "url": url}
        except Exception:
            return None
        return None
    try:
        async with mkcl(cfg, 10) as c:
            r = await asyncio.wait_for(c.get(url), 12)
        body = (r.text or "").lower() if r.status_code == 200 else ""
        if r.status_code == 404:
            return None
        if r.status_code == 200 and not any(m in body for m in NF):
            return {"site": name, "state": "confirmed" if name in HARD else "page exists",
                    "url": url}
    except Exception:
        return None
    return None


async def enrich_handle(handle, bio, cfg, state, limit_sites=5):
    handle = (handle or "").strip().lstrip("@")
    bl = []
    await state.note("reading bio for interests")
    ints = infer_interests(f"{bio} {handle}")
    if ints:
        bl.append(block("inferred interests",
                        [{"interest": c, "signals": ", ".join(w)} for c, w in ints],
                        "from bio / handle"))
    else:
        bl.append(block("inferred interests",
                        [{"state": "no keyword signal in the bio"}]))
    await state.pct(30)

    picks = []
    for cat, _ in ints:
        for s in PLATFORM_FOR.get(cat, []):
            if s not in picks:
                picks.append(s)
    picks = picks[:limit_sites]

    if picks:
        await state.note("checking interest platforms")
        res = await asyncio.gather(*[check_site(s, handle, cfg) for s in picks])
        rows = [r for r in res if r]
        if rows:
            bl.append(block("interest platforms", rows, f"{len(rows)}/{len(picks)} hit"))
        else:
            bl.append(block("interest platforms",
                            [{"state": "nothing on " + ", ".join(picks)}]))
    await state.pct(65)

    for cat, _ in ints[:1]:
        try:
            hits = await asyncio.wait_for(
                web_search(f'"{handle}" {cat.split(" / ")[0]}', cfg, 4), 12)
            if hits:
                bl.append(block(f"web · {cat}",
                                [{"title": h["title"], "url": h["url"]} for h in hits[:4]]))
        except Exception:
            pass
    await state.pct(90)
    return {"blocks": bl}


# ---------- person chain: email -> holehe -> username from name/local ----------

def name_handles(local):
    base = re.sub(r"[^a-zA-Z0-9._-]", "", local or "")
    cands = [base, re.sub(r"\d+$", "", base), base.replace(".", ""),
             base.replace("_", ""), base.replace(".", "_"), base.replace(".", "")]
    seen, out = set(), []
    for c in cands:
        c = c.strip("._-")
        if 3 <= len(c) <= 30 and c not in seen:
            seen.add(c)
            out.append(c)
    return out[:4]


async def scan_person(target, cfg, state):
    t = (target or "").strip().lstrip("@")
    bl = []
    if "@" in t and "." in t.split("@")[-1]:
        local = t.split("@")[0]
        await state.note("email first — where it is registered")
        em = await scan_email(t, cfg, state)
        bl += em.get("blocks", [])
        cands = name_handles(local)
        await state.note(f"deriving handles: {', '.join(cands[:3])}")
        for c in cands[:2]:
            try:
                r = await asyncio.wait_for(scan_username(c, cfg, state, fast=True), 120)
                acc = [b for b in r["blocks"] if b["t"] == "accounts"]
                n = len(acc[0]["rows"]) if acc else 0
                bl.append(block(f"username · {c}", [{"confirmed": n, "handle": c}],
                                "derived from email"))
                if n:
                    for b in r["blocks"]:
                        b["t"] = f"{c} · {b['t']}"
                        bl.append(b)
                    break
            except Exception:
                continue
    else:
        await state.note("name / handle sweep")
        r = await scan_username(t, cfg, state, fast=True)
        bl += r.get("blocks", [])
        # name -> possible handles
        parts = [p for p in re.split(r"[\s._-]+", t) if len(p) > 2]
        if len(parts) >= 2:
            combos = [parts[0] + parts[1], parts[0] + "." + parts[1],
                      parts[0][0] + parts[1], parts[1] + parts[0]]
            await state.note("name permutations")
            for c in combos[:2]:
                try:
                    rr = await asyncio.wait_for(scan_username(c.lower(), cfg, state, fast=True), 120)
                    acc = [b for b in rr["blocks"] if b["t"] == "accounts"]
                    if acc and acc[0]["rows"]:
                        bl.append(block(f"name permutation · {c.lower()}",
                                        [{"handle": c.lower(), "confirmed": len(acc[0]["rows"])}]))
                        for b in rr["blocks"]:
                            b["t"] = f"{c.lower()} · {b['t']}"
                            bl.append(b)
                        break
                except Exception:
                    continue
    return {"blocks": bl}


async def image_engine(engine, url, cfg, state):
    engine = (engine or "").lower()
    q = urllib.parse.quote(url, safe="")

    if engine == "yandex":
        rows, res = await yandex_reverse_url(url, cfg)
        imgs = [{"thumb": r["thumb"], "source": r.get("site"),
                 "title": r.get("title", ""), "link": r.get("url", "")}
                for r in rows if r.get("thumb")]
        return rows, res, imgs, ""

    if engine == "google":
        k = cfg.get("serpapi_key")
        if not k:
            return [], "", [], "google needs serpapi_key — public lens url was retired"
        try:
            async with mkcl(cfg, 40) as c:
                r = await asyncio.wait_for(c.get("https://serpapi.com/search",
                                                 params={"engine": "google_lens",
                                                         "url": url, "api_key": k}), 45)
            j = jget(r)
            rows = [{"title": m.get("title"), "site": m.get("source"), "url": m.get("link")}
                    for m in (j.get("visual_matches") or [])[:20]]
            imgs = [{"thumb": m.get("thumbnail") or m.get("image"),
                     "source": m.get("source"), "title": m.get("title"),
                     "link": m.get("link")}
                    for m in (j.get("visual_matches") or [])[:20] if (m.get("thumbnail") or m.get("image"))]
            return rows, "", imgs, ""
        except Exception as ex:
            return [], "", [], type(ex).__name__

    if engine == "bing":
        rows, res = await bing_reverse(b"", "image/jpeg", cfg, url=url)
        if not rows:
            return [], "", [], "bing refused this request (no usable results)"
        return rows, res, [], ""

    if engine == "saucenao":
        return [], "", [], "saucenao needs the file — use the drop zone"

    links = {"tineye": f"https://tineye.com/search?url={q}",
             "pimeyes": "https://pimeyes.com/en",
             "facecheck": "https://facecheck.id/",
             "lenso": "https://lenso.ai/en",
             "trace.moe (anime)": f"https://trace.moe/?url={q}",
             "trace": f"https://trace.moe/?url={q}"}
    return [], "", [], "", links.get(engine, "")


# ---------- free paths: account session instead of paid api ----------

IG_UA = ("Instagram 219.0.0.12.117 Android (33/13; 420dpi; 1080x2400; "
         "samsung; SM-G991B; o1s; exynos2100; en_US; 346138276)")


async def ig_session(handle, cfg):
    sid = (cfg.get("instagram_session") or "").strip()
    if not sid:
        return []
    bl = []
    h = {"x-ig-app-id": "936619743392459", "User-Agent": IG_UA,
         "Cookie": f"sessionid={sid}; csrftoken=missing", "Accept": "*/*"}
    async with mkcl(cfg, 25) as c:
        try:
            r = await asyncio.wait_for(c.get(
                "https://i.instagram.com/api/v1/users/web_profile_info/",
                params={"username": handle}, headers=h), 30)
            j = jget(r)
            u = (j.get("data") or {}).get("user")
            if not u:
                bl.append(block("instagram session", [{"state": "session rejected or private"}]))
                return bl
            info = rows_of({
                "username": u.get("username"), "full_name": u.get("full_name"),
                "followers": (u.get("edge_followed_by") or {}).get("count"),
                "following": (u.get("edge_follow") or {}).get("count"),
                "posts": (u.get("edge_owner_to_timeline_media") or {}).get("count"),
                "bio": (u.get("biography") or "")[:160],
                "private": u.get("is_private"), "verified": u.get("is_verified"),
                "external": u.get("external_url"),
            })
            bl.append(block("instagram session", info, "logged-in read"))
            edges = ((u.get("edge_owner_to_timeline_media") or {}).get("edges") or [])[:8]
            rows = []
            for e in edges:
                n = e.get("node") or {}
                cap = ((n.get("edge_media_to_caption") or {}).get("edges") or [{}])
                txt = (cap[0].get("node") or {}).get("text", "") if cap else ""
                rows.append({"post": str(n.get("shortcode") or ""),
                             "type": n.get("__typename"),
                             "likes": (n.get("edge_liked_by") or {}).get("count"),
                             "comments": (n.get("edge_media_to_comment") or {}).get("count"),
                             "caption": txt[:110],
                             "url": f"https://instagram.com/p/{n.get('shortcode')}/"})
            if rows:
                bl.append(block("instagram posts", rows, f"{len(rows)} pulled"))
            if edges:
                pk = (edges[0].get("node") or {}).get("id")
                if pk:
                    await asyncio.sleep(1)
                    rr = await asyncio.wait_for(c.get(
                        f"https://i.instagram.com/api/v1/media/{pk}/comments/",
                        params={"can_support_threading": "true"}, headers=h), 30)
                    cj = jget(rr)
                    cs = [{"user": (x.get("user") or {}).get("username"),
                           "text": (x.get("text") or "")[:120],
                           "likes": x.get("comment_like_count")}
                          for x in (cj.get("comments") or [])[:25]]
                    if cs:
                        bl.append(block("instagram comments", cs, f"{len(cs)} on latest post"))
        except Exception as ex:
            bl.append(block("instagram session", [{"error": type(ex).__name__}]))
    return bl


async def tiktok_free(handle, cfg):
    bl = []
    try:
        async with mkcl(cfg, 25) as c:
            r = await asyncio.wait_for(
                c.get("https://tikwm.com/api/user/posts",
                      params={"unique_id": handle, "count": 12}), 30)
        j = jget(r)
        vids = ((j.get("data") or {}).get("videos") or [])
        if vids:
            rows = []
            for v in vids[:12]:
                rows.append({"title": (v.get("title") or "")[:90],
                             "plays": v.get("play_count"), "likes": v.get("digg_count"),
                             "comments": v.get("comment_count"), "shares": v.get("share_count"),
                             "date": time.strftime("%Y-%m-%d", time.gmtime(v.get("create_time") or 0))})
            bl.append(block("tiktok posts", rows, f"{len(rows)} videos · free mirror"))
            return bl
    except Exception:
        pass
    try:
        async with mkcl(cfg, 25) as c:
            r = await asyncio.wait_for(c.get(f"https://urlebird.com/user/{handle}/"), 30)
        t = r.text or ""
        if "not found" not in t.lower():
            posts = re.findall(r'<a[^>]+href="(https://urlebird.com/video/[^"]+)"[^>]*>(.*?)</a>', t)[:10]
            if posts:
                bl.append(block("tiktok posts", [{"url": u, "title": strip(x)[:90]}
                                                 for u, x in posts], "urlebird mirror"))
    except Exception:
        pass
    return bl


async def tg_channel(handle, cfg):
    bl = []
    try:
        async with mkcl(cfg, 20) as c:
            r = await asyncio.wait_for(c.get(f"https://t.me/s/{handle}"), 25)
        t = r.text or ""
        if "tgme_channel_info" in t or "tgme_widget_message" in t:
            msgs = re.findall(
                r'tgme_widget_message_text[^>]*>(.*?)</div>', t, re.S)[:15]
            rows = [{"message": strip(m)[:220]} for m in msgs if strip(m)]
            title = re.search(r'tgme_channel_info_header_title[^>]*>(.*?)<', t, re.S)
            if title:
                bl.append(block("telegram channel", [{"title": strip(title.group(1))[:80],
                                                      "public": "yes",
                                                      "url": f"https://t.me/{handle}"}]))
            if rows:
                bl.append(block("telegram messages", rows, f"{len(rows)} recent posts"))
    except Exception:
        pass
    return bl


# ---------- deep dive: follow what it finds, no asking ----------

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


async def email_hunt(handle, cfg, state, seed=""):
    bl = []
    handle = (handle or "").strip().lstrip("@").lower()
    found = set(EMAIL_RE.findall(seed or ""))

    await state.note("hunting emails from the handle")
    domains = ["gmail.com", "proton.me", "outlook.com", "yahoo.com", "icloud.com"]
    clean = re.sub(r"[^a-z0-9.]", "", handle)
    stripped = re.sub(r"[^a-z]", "", handle)
    cands = [f"{handle}@{d}" for d in domains]
    cands += [f"{clean}@{d}" for d in domains[:3]]
    cands += [f"{stripped}@{d}" for d in domains[:2]] if len(stripped) >= 4 else []
    async with mkcl(cfg, 10) as c:
        async def grav(e):
            try:
                r = await c.get(f"https://gravatar.com/avatar/{hashlib.md5(e.encode()).hexdigest()}?d=404")
                if r.status_code == 200:
                    return e
            except Exception:
                pass
            return None
        hits = [x for x in await asyncio.gather(*[grav(x) for x in cands[:7]]) if x]
    for e in hits:
        found.add(e)

    for q in (f'"{handle}" "@gmail.com"', f'"{handle}" email contact',
              f'"{handle}" "mail me"'):
        try:
            rows = await asyncio.wait_for(web_search(q, cfg, 5), 15)
            for r in rows:
                found.update(EMAIL_RE.findall((r.get("snippet") or "") + " " + (r.get("title") or "")))
        except Exception:
            pass

    if found:
        bl.append(block("email leads", [{"email": e} for e in list(found)[:10]],
                        "gravatar + open web"))
    else:
        bl.append(block("email leads", [{"state": "none found — no public email tied to the handle"}]))
    return bl


async def deep_dive(target, cfg, state):
    h = (target or "").strip().lstrip("@")
    bl = []
    seed = ""

    await state.note("telegram profile")
    try:
        tg = await asyncio.wait_for(scan_telegram(h, cfg, state), 45)
        bl += tg.get("blocks", [])
        for b in tg.get("blocks", []):
            for r in b.get("rows", []):
                seed += " " + str(r.get("v") or "")
    except Exception:
        pass

    await state.pct(30)
    await state.note("maigret-style sweep")
    confirmed = 0
    try:
        r = await asyncio.wait_for(scan_username(h, cfg, state, fast=True), 150)
        for b in r.get("blocks", []):
            if b["t"] == "accounts":
                confirmed = len(b["rows"])
            b["t"] = "sweep · " + b["t"]
            bl.append(b)
    except Exception:
        pass

    blocked = 0
    for b in bl:
        if "blocked" in (b.get("t") or "").lower():
            blocked = len(b.get("rows") or [])
    if confirmed < 3 and blocked < 25:
        for v in handle_variants(h)[:1]:
            await state.note(f"variant sweep · {v}")
            try:
                rv = await asyncio.wait_for(scan_username(v, cfg, state, fast=True), 120)
                acc = [b for b in rv.get("blocks", []) if b["t"] == "accounts"]
                n = len(acc[0]["rows"]) if acc else 0
                bl.append(block(f"variant · {v}", [{"confirmed": n}],
                                "auto-run because the exact handle was cold"))
                if n:
                    for b in rv.get("blocks", []):
                        b["t"] = f"{v} · " + b["t"]
                        bl.append(b)
                    break
            except Exception:
                continue

    mentions = sorted(set(re.findall(r"@([A-Za-z0-9_]{4,32})", seed)))
    mentions = [m for m in mentions if m.lower() != h.lower()][:4]
    if mentions:
        await state.note("following mentioned channels: " + ", ".join(mentions))
        for m in mentions:
            try:
                ch = await asyncio.wait_for(tg_channel(m, cfg), 40)
                for b in ch:
                    b["t"] = f"@{m} · " + b["t"]
                    bl.append(b)
                prof = await asyncio.wait_for(scan_telegram(m, cfg, state), 60)
                for b in prof.get("blocks", [])[:1]:
                    b["t"] = f"@{m} · " + b["t"]
                    bl.append(b)
            except Exception:
                continue

    await state.pct(70)
    await state.note("interests")
    try:
        en = await asyncio.wait_for(enrich_handle(h, seed, cfg, state), 60)
        bl += en.get("blocks", [])
    except Exception:
        pass

    await state.pct(85)
    try:
        bl += await asyncio.wait_for(email_hunt(h, cfg, state, seed), 45)
    except Exception:
        pass

    bl.append(block("next moves", [
        {"move": "join/open the mentioned channels", "why": "admins, pinned posts and forwards reveal the operator"},
        {"move": "check the handle on the platforms that missed", "why": "21 sites are usually blocked from one ip"},
        {"move": "email lead → holehe → breach lookups", "why": "email is the pivot that unlocks the rest"},
    ]))
    return {"blocks": bl}


# ---------- auto recon chain ----------

async def scan_auto(target, cfg, state):
    t = (target or "").strip()
    bl = []
    depth = 0

    async def run(kind, tgt, label):
        nonlocal depth
        if depth >= 4:
            return []
        depth += 1
        await state.note(f"chain → {kind} {tgt}")
        try:
            fn = {"email": scan_email, "username": scan_username, "domain": scan_domain,
                  "ip": scan_ip}.get(kind)
            if not fn:
                return []
            if kind == "username":
                r = await asyncio.wait_for(fn(tgt, cfg, state, fast=True), 150)
            else:
                r = await asyncio.wait_for(fn(tgt, cfg, state), 150)
            out = r.get("blocks", [])
            for b in out:
                b["t"] = f"{label} · {b['t']}"
            return out
        except Exception:
            return []

    low = t.lower()
    if "@" in t and "." in t.split("@")[-1]:
        bl += await run("email", t, "email")
        local = t.split("@")[0]
        dom = t.split("@")[-1]
        for h in name_handles(local)[:1]:
            bl += await run("username", h, f"handle·{h}")
        try:
            ips = await dns(dom, "A", cfg)
            if ips:
                bl += await run("ip", ips[0], f"ip·{dom}")
        except Exception:
            pass
    elif re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", t):
        bl += await run("ip", t, "ip")
    elif re.fullmatch(r"[a-z0-9\-]+\.[a-z]{2,}", low):
        bl += await run("domain", t, "domain")
        try:
            ips = await dns(t, "A", cfg)
            if ips:
                bl += await run("ip", ips[0], f"ip·{t}")
        except Exception:
            pass
    else:
        h = t.lstrip("@")
        bl += await run("username", h, "handle")
        emails = set()
        for b in bl:
            for r in b.get("rows", []):
                for v in r.values():
                    emails.update(EMAIL_RE.findall(str(v)))
        for e in list(emails)[:1]:
            bl += await run("email", e, "email")
    return {"blocks": bl, "chain_depth": depth}


async def recheck_sites(sites, cfg, state):
    pool = {p[0]: p for p in P}
    sem = asyncio.Semaphore(12)
    out = {}

    async with mkcl(cfg, 12) as cl:
        async def one(name):
            entry = pool.get(name)
            if not entry:
                return
            _, tpl, marks = entry
            url = tpl.format(state.handle)
            async with sem:
                for attempt in range(2):
                    try:
                        await asyncio.sleep(random.uniform(0, 0.2))
                        r = await cl.get(url)
                        body = (r.text or "").lower() if r.status_code == 200 else ""
                        if r.status_code in (404, 410):
                            st = "no"
                        elif r.status_code == 200:
                            if any(m in body for m in NF) or (marks and any(m in body for m in marks)):
                                st = "no"
                            elif name in HARD:
                                st = "yes"
                            else:
                                st = "maybe"
                        elif r.status_code in (401, 403, 429):
                            st = "blk"
                        else:
                            st = "maybe"
                        out[name] = st
                        return
                    except Exception as ex:
                        if attempt == 1:
                            out[name] = "err"
                            return
                        await asyncio.sleep(0.4)

        await asyncio.gather(*[one(s) for s in sites[:60]])
    return out
