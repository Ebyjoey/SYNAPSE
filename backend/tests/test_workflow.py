import time


def first_case(client, headers):
    return client.get("/api/v1/investigations?status=ASSIGNED&size=1", headers=headers).json()["data"][0]


def wait_for_ai(client, headers, case_id):
    for _ in range(100):
        case = client.get(f"/api/v1/investigations/{case_id}", headers=headers).json()["data"]
        if case["ai_state"] != "RUNNING":
            return case
        time.sleep(0.2)
    raise AssertionError("AI investigation did not finish")


def test_full_lifecycle(client, login):
    analyst, reviewer, admin = login("analyst"), login("reviewer"), login("admin")
    case = first_case(client, analyst)
    url = f"/api/v1/investigations/{case['id']}"

    # Cannot skip states or decide before the AI investigation.
    assert client.patch(f"{url}/status", json={"status": "CLOSED"}, headers=analyst).status_code == 409
    assert client.post("/api/v1/ai/investigate", json={"investigation_id": case["id"]}, headers=analyst).status_code == 202
    done = wait_for_ai(client, analyst, case["id"])
    assert done["ai_state"] == "DONE" and done["report"]["llm_mode"] == "mock"
    assert done["report"]["governance"]["valid_citations"]
    tools = [s["tool"] for s in done["trace"]]
    assert "retrieve_financial_policy" in tools and "get_rl_recommendation" in tools

    assert (
        client.post(f"{url}/comments", json={"body": "Device log ref #A1", "kind": "EVIDENCE"}, headers=analyst).status_code
        == 201
    )
    assert client.patch(f"{url}/status", json={"status": "ESCALATED"}, headers=analyst).status_code == 200
    assert client.post(f"{url}/review", json={"decision": "APPROVED", "comment": "self"}, headers=analyst).status_code == 403
    assert client.post(f"{url}/review", json={"decision": "APPROVED", "comment": "Agreed"}, headers=reviewer).status_code == 200
    assert client.patch(f"{url}/status", json={"status": "CLOSED"}, headers=admin).status_code == 200

    final = client.get(url, headers=admin).json()["data"]
    assert final["status"] == "CLOSED"
    assert len([t for t in final["timeline"] if t["action"] == "STATUS_CHANGED"]) == 5
    assert client.post(f"{url}/comments", json={"body": "late"}, headers=admin).status_code == 409
    notes = client.get("/api/v1/notifications", headers=analyst).json()["data"]
    assert any("approved" in n["message"] for n in notes)


def test_analyst_cannot_see_other_analysts_cases(client, login):
    other = first_case(client, login("analyst2"))
    assert client.get(f"/api/v1/investigations/{other['id']}", headers=login("analyst")).status_code == 404


def test_only_admin_assigns_and_only_to_analysts(client, login):
    admin = login("admin")
    case = client.get("/api/v1/investigations?status=NEW&size=1", headers=admin).json()["data"][0]
    users = {u["role"]: u["id"] for u in client.get("/api/v1/users", headers=admin).json()["data"]}
    url = f"/api/v1/investigations/{case['id']}/assign"
    assert client.post(url, json={"assignee_id": users["REVIEWER"]}, headers=admin).status_code == 409
    assert client.post(url, json={"assignee_id": users["ANALYST"]}, headers=login("analyst")).status_code == 403
    assert client.post(url, json={"assignee_id": users["ANALYST"]}, headers=admin).status_code == 200


def test_simulate_suspicious_transaction_opens_case(client, login):
    analyst = login("analyst")
    cid = client.get("/api/v1/transactions/options", headers=analyst).json()["data"]["customers"][0]["id"]
    body = {"customer_id": cid, "amount": 90000, "city": "Dubai", "category": "crypto", "new_device": True}
    res = client.post("/api/v1/transactions/simulate", json=body, headers=analyst)
    assert res.status_code == 201, res.text
    assert res.json()["data"]["investigation_id"]
    assert client.post("/api/v1/transactions/simulate", json={**body, "amount": -1}, headers=analyst).status_code == 422


def test_search_pagination_and_platform_endpoints(client, login):
    admin = login("admin")
    page = client.get("/api/v1/transactions?level=HIGH&size=5", headers=admin).json()
    assert len(page["data"]) == 5 and page["meta"]["total"] > 5
    assert client.get("/api/v1/transactions?q=%25", headers=admin).json()["meta"]["total"] == 0
    for path in (
        "/analytics/overview",
        "/analytics/performance",
        "/rl/metrics",
        "/audit",
        "/policies",
        "/ai/execution-trace",
        "/ready",
    ):
        assert client.get(f"/api/v1{path}", headers=admin).status_code == 200, path
    chat = client.post("/api/v1/ai/chat", json={"question": "When is escalation mandatory?"}, headers=admin).json()["data"]
    assert chat["llm_mode"] == "mock" and "MOCK" in chat["answer"] and chat["documents"]


def test_websocket_rejects_bad_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with client.websocket_connect("/api/v1/ws") as ws:
        ws.send_text("garbage")
        with pytest.raises(WebSocketDisconnect):
            ws.receive_text()
