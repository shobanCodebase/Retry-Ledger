from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_metrics_comparison_serves_locked_artifacts_exactly():
    resp = client.get("/metrics/comparison")
    assert resp.status_code == 200
    body = resp.json()

    assert "model_quality" in body
    assert "policy_value" in body

    rl_ips = round(body["policy_value"]["retry_ledger"]["ips"]["mean"], 2)
    bl_ips = round(body["policy_value"]["fixed_schedule_baseline"]["ips"]["mean"], 2)
    assert abs(rl_ips - 4917.48) < 0.5
    assert abs(bl_ips - 4641.15) < 0.5
    assert "SIMULATED" in body["policy_value"]["note"]