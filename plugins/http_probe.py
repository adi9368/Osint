MANIFEST = {
    "id": "http_probe",
    "name": "HTTP probe",
    "desc": "fetch a url, report status, title, server header and sha256 of the body",
    "author": "shadow",
    "target": "url",
}


async def RUN(target, cfg, state):
    import hashlib
    import re
    import collectors

    url = (target or "").strip()
    if not url.startswith("http"):
        return {"blocks": [{"t": "http probe", "rows": [{"error": "need a url"}], "note": ""}]}
    async with collectors.mkcl(cfg, 20) as c:
        r = await c.get(url)
    body = r.content or b""
    title = re.search(r"<title[^>]*>(.*?)</title>", r.text or "", re.S | re.I)
    rows = [{
        "url": url,
        "status": r.status_code,
        "server": r.headers.get("server", ""),
        "type": r.headers.get("content-type", "").split(";")[0],
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest()[:32],
        "title": re.sub(r"\s+", " ", title.group(1)).strip()[:120] if title else "",
    }]
    return {"blocks": [{"t": "http probe", "rows": rows, "note": "plugin"}]}
