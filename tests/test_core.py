import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["SHADOW_TEST"] = "1"

import core


def setup_module(module):
    core.DBPATH = os.path.join(tempfile.mkdtemp(), "test.db")
    core.boot()


def test_graph_upsert_and_edges():
    import graph
    a = graph.upsert_node("handle", "durov", conf=0.9)
    b = graph.upsert_node("site", "telegram", conf=0.8)
    assert a and b
    graph.upsert_edge(a, b, "registered_on", 0.9)
    graph.upsert_edge(a, b, "registered_on", 0.95)
    s = graph.stats()
    assert s["nodes"] >= 2
    assert s["edges"] == 1


def test_guess_type():
    import frontier
    assert frontier.guess_type("x@y.com")[0] == "email"
    assert frontier.guess_type("1.2.3.4")[0] == "ip"
    assert frontier.guess_type("example.com")[0] == "domain"
    assert frontier.guess_type("@durov")[0] == "handle"


def test_ingest_blocks():
    import graph
    blocks = [
        {"t": "accounts", "note": "2 confirmed",
         "rows": [{"site": "github", "url": "https://github.com/x"}]},
        {"t": "network", "rows": [{"k": "org", "v": "Google LLC"}]},
    ]
    added = graph.ingest("s1", "username", "x", blocks)
    assert added["nodes"] >= 1
    assert graph.stats()["edges"] >= 1


def test_totp():
    sec = core.totp_new()
    code = core.totp_code(sec)
    assert core.totp_ok(sec, code)
    assert not core.totp_ok(sec, "000000")
