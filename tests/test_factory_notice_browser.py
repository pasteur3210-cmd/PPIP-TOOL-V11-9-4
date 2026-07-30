from pathlib import Path
from integrations import factory_notice_browser as fb


def test_profile_is_local_user_path():
    assert "PPIP_Reporter" in str(fb.default_profile_dir())


def test_cdp_url_localhost():
    assert fb._cdp_url(9223) == "http://127.0.0.1:9223"


def test_classify_login_page():
    assert fb.classify_session_response(200, "text/html", "Please identify yourself: Password Sign In") == "AUTH_REQUIRED"


def test_classify_xml():
    assert fb.classify_session_response(200, "text/xml", "<?xml version='1.0'?><viewentries></viewentries>") == "LOGIN_OK"


def test_launch_command_source_has_remote_debug_and_no_no_sandbox():
    source = Path(fb.__file__).read_text(encoding="utf-8")
    assert "--remote-debugging-port=" in source
    assert "--remote-debugging-address=127.0.0.1" in source
    assert "--no-sandbox" not in source


def test_existing_edge_design_uses_connect_over_cdp():
    source = Path(fb.__file__).read_text(encoding="utf-8")
    assert "connect_over_cdp" in source
    assert "launch_persistent_context" not in source


def test_browser_not_running_status(monkeypatch):
    monkeypatch.setattr(fb, "_is_debug_port_ready", lambda *a, **k: False)
    result = fb.check_fn_session_browser()
    assert result["status"] == "BROWSER_NOT_RUNNING"
