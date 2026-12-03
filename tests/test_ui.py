import json
import threading
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen

from deck_agent.renderer import PROJECT_ROOT, render_spec
from deck_agent.ui import make_handler


def test_local_ui_loads_and_reports_provider_defaults():
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urlopen(base) as response:
            html = response.read().decode("utf-8")
        with urlopen(f"{base}/api/status") as response:
            status = json.loads(response.read())
        assert "Describe your presentation" in html
        assert "gemini-4-carbon" in html
        assert {provider["id"] for provider in status["providers"]} == {
            "google",
            "openai",
            "anthropic",
        }
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_ui_generation_endpoint_and_powerpoint_download(monkeypatch):
    target = PROJECT_ROOT / "output" / "presentation_112233aabb.pptx"
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))

    def fake_generate_from_prompt(*, prompt, provider, model_name, api_key, project_root):
        assert prompt == "Create a concise investor update."
        assert provider == "google"
        assert model_name == "gemini-4-carbon"
        assert api_key == "temporary-key"
        render_spec(spec, target, project_root=project_root)
        return {
            "filename": target.name,
            "download_url": f"/output/{target.name}",
            "review": {"slide_count": 6, "chart_part_count": 1, "table_slide_count": 1},
        }

    monkeypatch.setattr("deck_agent.ui.generate_from_prompt", fake_generate_from_prompt)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        request = Request(
            f"{base}/api/generate",
            data=json.dumps({
                "prompt": "Create a concise investor update.",
                "provider": "google",
                "model": "gemini-4-carbon",
                "api_key": "temporary-key",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.loads(response.read())
        assert result["ok"] is True
        assert "temporary-key" not in json.dumps(result)
        with urlopen(f"{base}{result['download_url']}") as response:
            downloaded = response.read()
        assert downloaded[:2] == b"PK"
    finally:
        target.unlink(missing_ok=True)
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
