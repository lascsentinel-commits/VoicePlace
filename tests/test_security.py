"""Pruebas de regresión de seguridad para VoicePlace-Private."""

import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app as vp_app

REPO_DIR = Path(__file__).resolve().parent.parent


def test_security_headers_and_cors():
    assert "*" not in vp_app.ALLOWED_ORIGINS
    client = TestClient(vp_app.app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert resp.headers.get("Referrer-Policy") == "no-referrer"


def test_audio_endpoint_blocks_path_traversal():
    client = TestClient(vp_app.app)
    for bad in ("..%2F..%2Fetc%2Fpasswd", "../../etc/passwd", "subdir/test.mp3", "evil$name.mp3"):
        resp = client.get(f"/api/audio/{bad}")
        assert resp.status_code in (400, 403, 404)
    # Specifically test direct call with traversal filename
    with pytest.raises(Exception):
        vp_app.get_audio("../app.py")


def test_no_shell_true_in_app():
    src = (REPO_DIR / "app.py").read_text(encoding="utf-8")
    assert "shell=True" not in src


def test_player_page_escapes_stored_xss(tmp_path, monkeypatch):
    import sqlite3

    db = tmp_path / "vp_test.db"
    monkeypatch.setattr(vp_app, "DB_PATH", db)
    vp_app.init_db()
    conn = sqlite3.connect(db)
    conn.execute(
        """INSERT INTO historial_audios
           (id, texto, voz_id, voz_label, velocidad, duracion_segundos, duracion_formateada, origen, archivo_mp3, fecha_hora)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);""",
        ("vp_xss", "<script>alert(1)</script>", "<img src=x onerror=alert(2)>", "<script>evil()</script>", 1.0, 1.0, "1s", "device", "x.mp3", "00:00"),
    )
    conn.commit()
    conn.close()

    client = TestClient(vp_app.app)
    resp = client.get("/player/vp_xss")
    assert resp.status_code == 200
    assert "<script>alert(1)</script>" not in resp.text
    assert "<script>evil()</script>" not in resp.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in resp.text


def test_cli_rejects_non_http_server_schemes():
    spec = importlib.util.spec_from_file_location("vp_cli", REPO_DIR / "cli.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.validate_server_url("http://localhost:8095/") == "http://localhost:8095"
    for bad in ("file:///etc/passwd", "ftp://evil.local", "javascript:alert(1)"):
        with pytest.raises(ValueError):
            mod.validate_server_url(bad)


def test_frontend_has_no_unescaped_innerhtml():
    html_src = (REPO_DIR / "static" / "index.html").read_text(encoding="utf-8")
    assert "sel.innerHTML" not in html_src
    assert "feed.innerHTML" not in html_src
