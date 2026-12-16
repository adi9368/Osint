# plugins

drop a .py file here. it needs two things:

```python
MANIFEST = {"id": "my_source", "name": "My source", "desc": "...", "target": "any"}

async def RUN(target, cfg, state):
    return {"blocks": [{"t": "my source", "rows": [{"k": "v"}], "note": ""}]}
```

- `target` is whatever the user typed
- `cfg` is the settings dict (keys included)
- `state` has `await state.note("...")` and `await state.pct(0-100)`
- return blocks: `{"t": title, "rows": [ {..} ], "note": "optional"}`

loaded at startup, listed in the UI under Plugins, runnable from the agent as `plugin:<id>:<target>`.
