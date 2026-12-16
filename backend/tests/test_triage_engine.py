from app.triage_engine import evaluate_triage


def test_urgent_symptom_is_flagged_without_diagnosis():
    result = evaluate_triage("Patient reports chest pain", {})
    assert result["priority"] == "urgent"
    assert "Immediate clinical assessment" in result["recommendation"]
    assert any(flag["source"] == "symptoms" for flag in result["flags"])


def test_missing_values_are_visible_and_no_urgent_flag():
    result = evaluate_triage("Minor hand cut", {"heart_rate": 78})
    assert result["priority"] == "routine"
    assert any(flag["source"] == "missing_data" for flag in result["flags"])


def test_vital_sign_flag_explains_trigger():
    result = evaluate_triage("Fatigue", {"spo2": 90})
    assert result["priority"] == "urgent"
    assert any("SpO₂" in flag["message"] for flag in result["flags"])
