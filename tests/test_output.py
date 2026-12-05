from pathlib import Path

import pytest

from hillhike.output import write_index


def _build(tmp_path, monkeypatch, token):
    monkeypatch.delenv("HILLHIKE_MAPBOX_TOKEN", raising=False)
    if token is not None:
        monkeypatch.setenv("HILLHIKE_MAPBOX_TOKEN", token)
    out = tmp_path / "index.html"
    write_index(out, [], {"title": "t", "subtitle": ""})
    return out.read_text()


def test_no_token_means_no_mapbox_layer(tmp_path, monkeypatch):
    html = _build(tmp_path, monkeypatch, None)
    assert "const mbToken = \"\";" in html


def test_public_token_is_embedded_at_build_time(tmp_path, monkeypatch):
    html = _build(tmp_path, monkeypatch, "pk.abc123.DEF-_")
    assert "const mbToken = \"pk.abc123.DEF-_\";" in html


def test_secret_token_is_refused(tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        _build(tmp_path, monkeypatch, "sk.secret")
