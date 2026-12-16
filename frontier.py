import asyncio
import re
import time

import collectors
import core
import graph


COLLECT = {
    "handle": ("username", True),
    "email": ("email", False),
    "phone": ("phone", False),
    "domain": ("domain", False),
    "ip": ("ip", False),
}

SHAPE = [
    (r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", "email"),
    (r"^\d{1,3}(\.\d{1,3}){3}$", "ip"),
    (r"^\+?\d{7,15}$", "phone"),
    (r"^[a-z0-9\-]+\.[a-z]{2,}$", "domain"),
    (r"^[A-Za-z0-9_]{3,32}$", "handle"),
]


def guess_type(value):
    v = (value or "").strip().lstrip("@")
    for pat, t in SHAPE:
        if re.fullmatch(pat, v.lower() if t != "email" else v):
            return t, v
    return "handle", v


class Quiet:
    async def note(self, *a):
        pass

    async def pct(self, *a):
        pass


async def expand(seed, cfg, state=None, budget=6, max_nodes=40):
    state = state or Quiet()
    t, v = guess_type(seed)
    root_id = graph.upsert_node(t, v, label="seed", conf=0.9)
    queue = [(root_id, t, v, 1.0)]
    visited = set()
    runs = []
    spent = 0

    while queue and budget > 0 and len(visited) < max_nodes:
        nid, ntype, value, score = queue.pop(0)
        if nid in visited or ntype not in COLLECT:
            continue
        visited.add(nid)
        kind, fast = COLLECT[ntype]
        await state.note(f"expanding {ntype} {value}")
        try:
            fn = collectors.SCANNERS.get(kind) if hasattr(collectors, "SCANNERS") else None
            if fn is None:
                fn = {
                    "username": collectors.scan_username,
                    "email": collectors.scan_email,
                    "phone": collectors.scan_phone,
                    "domain": collectors.scan_domain,
                    "ip": collectors.scan_ip,
                }[kind]
            if kind == "username":
                res = await asyncio.wait_for(fn(value, cfg, state, fast=True), 150)
            else:
                res = await asyncio.wait_for(fn(value, cfg, state), 150)
        except Exception:
            budget -= 1
            continue
        blocks = res.get("blocks", [])
        added = graph.ingest(f"pivot:{int(time.time())}", kind, value, blocks)
        runs.append({"node": value, "type": ntype, "kind": kind, **added})
        budget -= 1
        spent += 1
        await state.pct(10 + spent * 12)

        for n in graph.neighbors(nid, 60):
            if n["dir"] != "out":
                continue
            if n["type"] in COLLECT and n["confidence"] >= 0.5 and n["id"] not in visited:
                queue.append((n["id"], n["type"], n["value"], float(n["confidence"])))

    return {"runs": runs, "budget_left": budget, "nodes_seen": len(visited),
            "graph": graph.stats()}


async def watch_tick(cfg):
    c = core.db()
    due = c.execute("select * from watch where active=1 and "
                    "(last_run is null or last_run + every_hours*3600 < ?)", (time.time(),)).fetchall()
    c.close()
    fired = []
    for w in due:
        before = graph.stats()["nodes"]
        try:
            await expand(w["target"], cfg, Quiet(), budget=2)
        except Exception:
            pass
        after = graph.stats()["nodes"]
        delta = after - before
        c = core.db()
        c.execute("update watch set last_run=?, last_sig=? where id=?",
                  (time.time(), str(after), w["id"]))
        c.commit()
        c.close()
        if delta > 0:
            core.notify(f"watch {w['target']}: +{delta} nodes")
            fired.append({"target": w["target"], "new_nodes": delta})
    return fired
