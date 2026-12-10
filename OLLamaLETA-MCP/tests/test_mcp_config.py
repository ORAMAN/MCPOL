import json
from pathlib import Path

from mcp_runtime import load_mcp_config, _safe_name


def test_load_config(tmp_path: Path):
    path = tmp_path / "MCP.json"
    path.write_text(json.dumps({"servers": [{"name": "web", "enabled": True}]}), encoding="utf-8")
    assert load_mcp_config(str(path))["servers"][0]["name"] == "web"


def test_invalid_config_rejected(tmp_path: Path):
    path = tmp_path / "MCP.json"
    path.write_text('{"servers": {}}', encoding="utf-8")
    try:
        load_mcp_config(str(path))
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError")


def test_tool_name_sanitization():
    assert _safe_name("web server!") == "web_server_"
