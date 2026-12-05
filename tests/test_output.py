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


def test_bundle_inlines_every_sibling_file(tmp_path, monkeypatch):
    from hillhike.output import bundle_index
    monkeypatch.delenv("HILLHIKE_MAPBOX_TOKEN", raising=False)
    (tmp_path / "basemap").mkdir()
    (tmp_path / "gpx").mkdir()
    (tmp_path / "basemap" / "a.jpg").write_bytes(b"\xff\xd8\xff")
    (tmp_path / "basemap" / "a.js").write_text("window.HH_AREA({});")
    (tmp_path / "basemap" / "areas.js").write_text("window.HH_AREAS={};")
    (tmp_path / "gpx" / "r.gpx.js").write_text('window.HH_GPX("r.gpx","</script>");')
    out = tmp_path / "index.html"
    write_index(out, [], {"title": "t", "subtitle": ""})
    bundle_index(out)
    html = out.read_text()
    assert '<script src="' not in html
    assert "data:image/jpeg;base64," in html
    assert html.count("</script>") == html.count("<script")  # the payload's </script> is escaped


def test_index_template_has_balanced_style_tags():
    # a stray <style> inside a style block makes the browser drop the page's CSS
    from hillhike.output import INDEX_HTML
    assert INDEX_HTML.count("<style") == INDEX_HTML.count("</style>")
