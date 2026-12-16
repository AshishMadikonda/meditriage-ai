"""Configurable illustrative checks; this is not a validated clinical protocol."""

import json
import os
from pathlib import Path

DEFAULT_RULESET = Path(__file__).parent / "data" / "triage_rules.json"


def load_rules(path: str | None = None):
    rules_path = Path(path or os.getenv("TRIAGE_RULESET_PATH", str(DEFAULT_RULESET)))
    return json.loads(rules_path.read_text(encoding="utf-8"))


def evaluate_triage(symptoms: str, vitals: dict, rules: dict | None = None):
    config = rules or load_rules()
    flags = []
    text = (symptoms or "").lower()
    for phrase in config["urgent_symptoms"]:
        if phrase.lower() in text:
            flags.append({"level": "urgent", "source": "symptoms", "message": f"Reported symptom contains '{phrase}'."})

    t = config["thresholds"]
    checks = [
        ("spo2", lambda x: x < t["spo2"]["urgent_below"], "urgent", "SpO₂ recorded below the illustrative review threshold"),
        ("heart_rate", lambda x: x < t["heart_rate"]["urgent_below"] or x > t["heart_rate"]["urgent_above"], "urgent", "Heart rate recorded outside the illustrative review thresholds"),
        ("systolic_bp", lambda x: x < t["systolic_bp"]["urgent_below"] or x > t["systolic_bp"]["urgent_above"], "urgent", "Systolic blood pressure recorded outside the illustrative review thresholds"),
        ("diastolic_bp", lambda x: x > t["diastolic_bp"]["urgent_above"], "urgent", "Diastolic blood pressure recorded above the illustrative review threshold"),
        ("respiratory_rate", lambda x: x < t["respiratory_rate"]["urgent_below"] or x > t["respiratory_rate"]["urgent_above"], "urgent", "Respiratory rate recorded outside the illustrative review thresholds"),
        ("temperature_c", lambda x: x >= t["temperature_c"]["urgent_at_or_above"], "urgent", "Temperature recorded above the illustrative review threshold"),
        ("spo2", lambda x: t["spo2"]["urgent_below"] <= x < t["spo2"]["review_below"], "review", "SpO₂ recorded in the illustrative review range"),
        ("heart_rate", lambda x: t["heart_rate"]["review_from"] <= x <= t["heart_rate"]["urgent_above"], "review", "Heart rate recorded in the illustrative review range"),
        ("temperature_c", lambda x: t["temperature_c"]["review_from"] <= x < t["temperature_c"]["urgent_at_or_above"], "review", "Temperature recorded in the illustrative review range"),
    ]
    for field, condition, level, message in checks:
        value = vitals.get(field)
        if value is not None and condition(value):
            flags.append({"level": level, "source": field, "message": message})

    missing_labels = {"heart_rate": "heart rate", "systolic_bp": "blood pressure", "temperature_c": "temperature", "respiratory_rate": "respiratory rate", "spo2": "oxygen saturation"}
    missing = [label for field, label in missing_labels.items() if vitals.get(field) is None]
    if missing:
        flags.append({"level": "information", "source": "missing_data", "message": "Not recorded: " + ", ".join(missing)})
    priority = "urgent" if any(f["level"] == "urgent" for f in flags) else "review" if any(f["level"] == "review" for f in flags) else "routine"
    recommendation = {"urgent": "Immediate clinical assessment indicated", "review": "Prompt clinical review indicated", "routine": "Clinical review required"}[priority]
    return {"priority": priority, "recommendation": recommendation, "flags": flags}
