import importlib.util
import os

BASE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.join(BASE, "plugins")


def _files():
    if not os.path.isdir(PLUGIN_DIR):
        return []
    return sorted(f for f in os.listdir(PLUGIN_DIR)
                  if f.endswith(".py") and not f.startswith("_"))


def load_all():
    reg = {}
    for f in _files():
        path = os.path.join(PLUGIN_DIR, f)
        name = "shadow_plugin_" + f[:-3]
        try:
            spec = importlib.util.spec_from_file_location(name, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            man = getattr(mod, "MANIFEST", None)
            run = getattr(mod, "RUN", None)
            if isinstance(man, dict) and callable(run) and man.get("id"):
                reg[man["id"]] = {"manifest": man, "run": run, "file": f}
        except Exception:
            continue
    return reg


def describe():
    out = []
    for pid, p in load_all().items():
        m = p["manifest"]
        out.append({
            "id": pid,
            "name": m.get("name", pid),
            "desc": m.get("desc", ""),
            "author": m.get("author", ""),
            "target": m.get("target", "any"),
            "file": p["file"],
        })
    return out


async def run(pid, target, cfg, state):
    reg = load_all()
    if pid not in reg:
        return {"blocks": [{"t": "plugin", "rows": [{"error": "unknown plugin"}], "note": ""}]}
    try:
        res = await reg[pid]["run"](target, cfg, state)
        if isinstance(res, dict) and "blocks" in res:
            return res
        return {"blocks": [{"t": "plugin", "rows": [{"error": "bad return shape"}], "note": ""}]}
    except Exception as ex:
        return {"blocks": [{"t": "plugin", "rows": [{"error": f"{type(ex).__name__}: {ex}"}],
                            "note": ""}]}
