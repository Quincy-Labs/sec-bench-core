import pytest

from sec_bench_core.adapters import get_adapter, omlx
from sec_bench_core.cli import main


class Reply:
    status_code = 200

    def json(self):
        return {"choices": [{"message": {"content": "ok"}}], "usage": {}}


@pytest.fixture
def sent(monkeypatch):
    bodies = []
    monkeypatch.setattr(omlx.requests, "post", lambda url, json, **kw: bodies.append(json) or Reply())
    return bodies


def test_request_is_unchanged_without_options(sent):
    get_adapter("lmstudio:m").complete("s", "u", max_tokens=9)
    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]
    assert sent == [
        {"model": "m", "stream": False, "temperature": 0.2, "max_tokens": 9, "messages": messages}
    ]


def test_options_are_sent(sent):
    adapter = get_adapter("lmstudio:m")
    adapter.temperature, adapter.reasoning_effort = 0.0, "none"
    adapter.complete("s", "u")
    assert sent[0]["temperature"] == 0.0 and sent[0]["reasoning_effort"] == "none"


def test_options_refused_where_unsupported(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "bench.toml").write_text('chain = "fake_chain:FakeChain"\n')
    (tmp_path / "cases").mkdir()
    with pytest.raises(SystemExit, match="not supported"):
        main(["run", "--model", "ollama:m", "--task", "detect", "--reasoning-effort", "none"])
