import hashlib
import json
import re
import sqlite3
import time

import core

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
DOMAIN_RE = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}\b")
HANDLE_RE = re.compile(r"@([A-Za-z0-9_]{3,32})")

TYPE_OF_KIND = {
    "username": "handle", "telegram": "handle", "social": "handle", "person": "handle",
    "email": "email", "phone": "phone", "whatsapp": "phone", "domain": "domain",
    "ip": "ip", "crypto": "wallet", "image": "image", "darkweb": "keyword",
    "leaks": "keyword", "web": "keyword", "geo": "place", "auto_recon": "seed",
    "deep_dive": "handle", "nuclear": "seed",
}

SKIP_DOMAIN = {
    "gmail.com", "google.com", "googleapis.com", "youtube.com", "facebook.com",
    "twitter.com", "x.com", "instagram.com", "t.me", "telegram.org", "github.com",
    "w3.org", "schema.org", "cloudflare.com", "gstatic.com", "jsdelivr.net",
    "unpkg.com", "jquery.com", "example.com",
}


def now():
    return time.time()


def norm(kind):
    return TYPE_OF_KIND.get(kind, "artifact")


def upsert_node(type_, value, label="", conf=0.5):
    value = str(value).strip()[:200]
    if not value:
        return None
    c = core.db()
    row = c.execute("select id,confidence from nodes where type=? and value=?",
                    (type_, value)).fetchone()
    if row:
        nid = row["id"]
        new_conf = max(float(row["confidence"] or 0), float(conf))
        c.execute("update nodes set last_seen=?, confidence=?, label=case when ?<>'' then ? else label end "
                  "where id=?", (now(), new_conf, label, label[:200], nid))
        c.commit()
        c.close()
        return nid
    cur = c.execute("insert into nodes(type,value,label,confidence,first_seen,last_seen) "
                    "values(?,?,?,?,?,?)", (type_, value, label[:200], conf, now(), now()))
    nid = cur.lastrowid
    c.commit()
    c.close()
    return nid


def upsert_edge(src, dst, rel, conf=0.5, source="scan"):
    if not src or not dst or src == dst:
        return None
    c = core.db()
    row = c.execute("select id,confidence from edges where src=? and dst=? and rel=?",
                    (src, dst, rel)).fetchone()
    if row:
        c.execute("update edges set confidence=?, ts=? where id=?",
                  (max(float(row["confidence"] or 0), conf), now(), row["id"]))
        c.commit()
        c.close()
        return row["id"]
    cur = c.execute("insert into edges(src,dst,rel,confidence,source,ts) values(?,?,?,?,?,?)",
                    (src, dst, rel, conf, source, now()))
    eid = cur.lastrowid
    c.commit()
    c.close()
    return eid


def add_evidence(node_id, url="", note="", sha=None):
    c = core.db()
    c.execute("insert into evidence(node_id,url,sha,note,ts) values(?,?,?,?,?)",
              (node_id, (url or "")[:300], sha or "", (note or "")[:200], now()))
    c.commit()
    c.close()


def hash_row(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, default=str).encode()).hexdigest()


def link_case(case_id, node_id):
    if not case_id or not node_id:
        return
    c = core.db()
    c.execute("insert or ignore into case_nodes(case_id,node_id,ts) values(?,?,?)",
              (case_id, node_id, now()))
    c.commit()
    c.close()


def _texts(rows):
    out = []
    for r in rows:
        if isinstance(r, dict):
            for v in r.values():
                if isinstance(v, (str, int, float)):
                    out.append(str(v))
        else:
            out.append(str(r))
    return out


def ingest(scan_id, kind, target, blocks, case_id=None):
    root_type = norm(kind)
    root = upsert_node(root_type, target, label=kind, conf=0.9)
    link_case(case_id, root)
    added = {"nodes": 0, "edges": 0, "evidence": 0}
    seen_values = set()

    def node_for(t, v, label="", conf=0.5):
        nid = upsert_node(t, v, label, conf)
        if nid:
            link_case(case_id, nid)
            if (t, v) not in seen_values:
                seen_values.add((t, v))
                added["nodes"] += 1
        return nid

    for b in blocks or []:
        title = (b.get("t") or "").lower()
        note = (b.get("note") or "").lower()
        rows = b.get("rows") or []
        conf = 0.9 if "confirmed" in note else (0.55 if "unverified" in note else 0.35)

        for r in rows:
            if not isinstance(r, dict):
                continue
            site = r.get("site") or r.get("source") or r.get("engine")
            url = r.get("url") or r.get("link") or ""

            if "accounts" in title and site:
                sn = node_for("site", site, label=site, conf=0.8)
                if sn and upsert_edge(root, sn, "registered_on", conf, scan_id):
                    added["edges"] += 1
                if url:
                    add_evidence(sn, url, "profile", hash_row(r))
                    added["evidence"] += 1
            elif "registered on" in title and site:
                sn = node_for("site", site, conf=0.8)
                if sn and upsert_edge(root, sn, "registered_on", 0.9, scan_id):
                    added["edges"] += 1
            elif "network" in title or "rdap" in title:
                kv = {}
                if "k" in r and "v" in r:
                    kv[r["k"]] = r["v"]
                else:
                    kv = r
                for key in ("org", "isp", "asn", "as_full", "ipinfo_org", "name", "handle"):
                    v = kv.get(key)
                    if v:
                        on = node_for("org", str(v)[:120], conf=0.7)
                        if on and upsert_edge(root, on, "operated_by", 0.6, scan_id):
                            added["edges"] += 1

        for text in _texts(rows):
            for h in HANDLE_RE.findall(text):
                hn = node_for("handle", h, conf=0.5)
                if hn and upsert_edge(root, hn, "mentioned", 0.45, scan_id):
                    added["edges"] += 1
            for e in EMAIL_RE.findall(text):
                en = node_for("email", e.lower(), conf=0.5)
                if en and upsert_edge(root, en, "contact", 0.45, scan_id):
                    added["edges"] += 1
            for ip in IP_RE.findall(text):
                inode = node_for("ip", ip, conf=0.4)
                if inode and upsert_edge(root, inode, "resolves_to", 0.4, scan_id):
                    added["edges"] += 1
            for d in DOMAIN_RE.findall(text.lower()):
                if d in SKIP_DOMAIN or len(d) > 60:
                    continue
                dn = node_for("domain", d, conf=0.4)
                if dn and upsert_edge(root, dn, "mentions_domain", 0.35, scan_id):
                    added["edges"] += 1
    return added


def get_node(nid):
    c = core.db()
    n = c.execute("select * from nodes where id=?", (nid,)).fetchone()
    c.close()
    return dict(n) if n else None


def find_nodes(q, limit=40):
    q = (q or "").strip()
    c = core.db()
    if q:
        rows = c.execute("select * from nodes where value like ? or label like ? "
                         "order by confidence desc, last_seen desc limit ?",
                         (f"%{q}%", f"%{q}%", limit)).fetchall()
    else:
        rows = c.execute("select * from nodes order by last_seen desc limit ?", (limit,)).fetchall()
    c.close()
    return [dict(r) for r in rows]


def neighbors(nid, limit=80):
    c = core.db()
    edges = c.execute(
        "select e.rel, e.confidence, e.source, n.id, n.type, n.value, n.label, "
        "case when e.src=? then 'out' else 'in' end dir "
        "from edges e join nodes n on n.id = case when e.src=? then e.dst else e.src end "
        "where e.src=? or e.dst=? order by e.confidence desc limit ?",
        (nid, nid, nid, nid, limit)).fetchall()
    c.close()
    return [dict(r) for r in edges]


def node_evidence(nid, limit=30):
    c = core.db()
    rows = c.execute("select url, sha, note, ts from evidence where node_id=? "
                     "order by ts desc limit ?", (nid, limit)).fetchall()
    c.close()
    return [dict(r) for r in rows]


def stats():
    c = core.db()
    n = c.execute("select count(*) c from nodes").fetchone()["c"]
    e = c.execute("select count(*) c from edges").fetchone()["c"]
    ev = c.execute("select count(*) c from evidence").fetchone()["c"]
    by = c.execute("select type, count(*) c from nodes group by type order by c desc").fetchall()
    c.close()
    return {"nodes": n, "edges": e, "evidence": ev, "by_type": {r["type"]: r["c"] for r in by}}


def diff_since(ts):
    c = core.db()
    n = c.execute("select count(*) c from nodes where last_seen>?", (ts,)).fetchone()["c"]
    e = c.execute("select count(*) c from edges where ts>?", (ts,)).fetchone()["c"]
    newn = c.execute("select type,value from nodes where first_seen>? limit 20", (ts,)).fetchall()
    c.close()
    return {"nodes_touched": n, "edges_new": e, "new_nodes": [dict(r) for r in newn]}


def graph_json(limit=400):
    c = core.db()
    ns = c.execute("select id,type,value,label,confidence from nodes "
                   "order by confidence desc, last_seen desc limit ?", (limit,)).fetchall()
    ids = {r["id"] for r in ns}
    es = c.execute("select src,dst,rel,confidence from edges limit 1200").fetchall()
    c.close()
    return {
        "nodes": [dict(r) for r in ns],
        "edges": [dict(r) for r in es if r["src"] in ids and r["dst"] in ids],
    }
