import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from deck_agent.renderer import PROJECT_ROOT, render_spec
from deck_agent.ui import make_handler


def test_local_ui_loads_google_configuration():
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urlopen(base) as response:
            html = response.read().decode("utf-8")
        with urlopen(f"{base}/api/status") as response:
            status = json.loads(response.read())
        with pytest.raises(HTTPError) as workflow_response:
            urlopen(f"{base}/workflow.svg")
        assert workflow_response.value.code == 404
        assert "Describe your presentation" in html
        assert "Complete project workflow" not in html
        assert "/workflow.svg" not in html
        assert "Generate both &amp; compare" in html
        assert "Use example" in html
        assert "example-prompt" in html
        assert 'id="model"' not in html
        assert "Download PowerPoint" not in html
        assert "download_url" not in html
        assert "Your API key stays in the local .env file" not in html
        assert status["provider"] == "google"
        assert status["api_version"] == 6
        assert status["model"] == "gemini-3.5-flash-lite"
        assert "deep_agent_skills" not in status
        assert 'id="deep-agent-skill"' not in html
        assert "The Deep Agent will choose the most useful extra specialist skills" in html
        assert "Skills and tools used by each approach" in html
        assert "skills_comparison_path" in html
        assert isinstance(status["configured"], bool)
        assert "openai" not in status
        assert "anthropic" not in status
        assert 'name="api_key"' not in html
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_ui_comparison_endpoint_saves_both_decks_and_report(monkeypatch):
    target = PROJECT_ROOT / "output" / "presentation_112233aabb.pptx"
    spec = json.loads((PROJECT_ROOT / "samples/benchmark/deck.json").read_text(encoding="utf-8"))

    def fake_compare_from_prompt(*, prompt, provider, model_name, api_key, project_root):
        assert prompt == "Create a concise investor update."
        assert provider == "google"
        assert model_name == "gemini-3.5-flash-lite"
        assert api_key == ""
        render_spec(spec, target, project_root=project_root)
        return {
            "standalone": {
                "path": "output/standalone.pptx",
                "review": {"valid": True, "slide_count": 6},
            },
            "deep_agent": {
                "path": "output/deep_agent.pptx",
                "review": {"valid": True, "slide_count": 6},
            },
            "deep_agent_skill_selection": {
                "skills": [{"id": "visual-storyteller", "label": "Visual Storyteller"}],
                "rationale": "The brief needs a visual-first slide sequence.",
            },
            "comparison_path": "output/comparison.md",
            "skills_comparison_path": "output/skills_comparison.md",
        }

    monkeypatch.setattr("deck_agent.ui.compare_from_prompt", fake_compare_from_prompt)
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
                "model": "gemini-3.5-flash-lite",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.loads(response.read())
        assert result["ok"] is True
        assert result["standalone"]["review"]["valid"] is True
        assert result["deep_agent"]["review"]["valid"] is True
        assert result["deep_agent_skill_selection"]["skills"][0]["id"] == "visual-storyteller"
        assert result["deep_agent_skill_selection"]["rationale"]
        assert result["comparison_path"] == "output/comparison.md"
        assert result["skills_comparison_path"] == "output/skills_comparison.md"
        assert "download_url" not in result
        assert "api_key" not in json.dumps(result)
        assert target.read_bytes()[:2] == b"PK"
        with pytest.raises(HTTPError) as error:
            urlopen(f"{base}/output/{target.name}")
        assert error.value.code == 404
    finally:
        target.unlink(missing_ok=True)
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
