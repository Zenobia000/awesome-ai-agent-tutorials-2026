import json

from fastapi.testclient import TestClient

from oncall_agent.api import create_app


def sse_events(text):
    for block in text.strip().split("\n\n"):
        kind, data = block.split("\n", 1)
        yield (
            kind.removeprefix("event: "),
            json.loads(data.removeprefix("data: ")),
        )


def test_http_sse_approval_flow(runtime):
    with TestClient(create_app(runtime.settings, runtime)) as client:
        assert client.get("/").status_code == 200
        assert client.get("/health").json()["mode"] == "demo"

        response = client.post("/api/incidents/stream", json={})
        events = list(sse_events(response.text))
        assert [k for k, _ in events][0] == "incident"
        assert [d["step"] for k, d in events if k == "step"] == [
            "investigate",
            "plan",
        ]
        state = events[-1][1]
        assert state["status"] == "awaiting_approval"

        identifier = state["incident_id"]
        assert client.get(f"/api/incidents/{identifier}").json()["pending"]
        decision = {"action_id": identifier, "approved": True, "reviewer": "t"}
        route = f"/api/incidents/{identifier}/decision"
        assert client.post(route, json=decision).json()["status"] == "verified"
        assert client.post(route, json=decision).status_code == 409
        assert client.get("/api/incidents/missing").status_code == 404


def test_input_is_validated(runtime):
    with TestClient(create_app(runtime.settings, runtime)) as client:
        bad = client.post("/api/incidents", json={"service": "arbitrary"})
        assert bad.status_code == 422
        flag = {"action_id": "x", "approved": "yes", "reviewer": "t"}
        assert (
            client.post("/api/incidents/x/decision", json=flag).status_code
            == 422
        )
