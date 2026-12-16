import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Department, User
from app.security import hash_password


@pytest.fixture
def client():
    engine = create_engine("sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    with TestingSession() as db:
        department = Department(name="Emergency")
        db.add(department)
        db.flush()
        for email, name, role in [
            ("admin@test.local", "Test Admin", "administrator"),
            ("doctor@test.local", "Test Doctor", "doctor"),
            ("nurse@test.local", "Test Nurse", "triage_nurse"),
            ("front@test.local", "Test Receptionist", "receptionist"),
        ]:
            db.add(User(email=email, full_name=name, password_hash=hash_password("StrongPass-2026!"), role=role, department_record=department))
        db.commit()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def auth(client, email="admin@test.local"):
    response = client.post("/api/auth/login", json={"email": email, "password": "StrongPass-2026!"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_patient(client, headers):
    response = client.post("/api/patients", headers=headers, json={"full_name": "Synthetic Patient 01", "allergies": "Synthetic test value"})
    assert response.status_code == 201
    return response.json()


def test_login_patient_visit_vitals_triage_queue_and_reports(client):
    headers = auth(client)
    patient = create_patient(client, headers)
    visit_response = client.post("/api/emergency", headers=headers, json={"patient_id": patient["id"], "chief_complaint": "Breathing concern", "symptoms": "Difficulty breathing reported"})
    assert visit_response.status_code == 201
    visit_id = visit_response.json()["id"]
    invalid = client.post(f"/api/emergency/{visit_id}/vitals", headers=headers, json={"systolic_bp": 70, "diastolic_bp": 90})
    assert invalid.status_code == 422
    saved = client.post(f"/api/emergency/{visit_id}/vitals", headers=headers, json={"heart_rate": 132, "systolic_bp": 120, "diastolic_bp": 80, "spo2": 90})
    assert saved.status_code == 201
    assessment = client.post(f"/api/emergency/{visit_id}/assess", headers=headers)
    assert assessment.status_code == 200
    assert assessment.json()["priority"] == "urgent"
    queue = client.get("/api/emergency/queue", headers=headers)
    assert queue.status_code == 200
    assert queue.json()[0]["id"] == visit_id
    assert queue.json()[0]["assessment"]["flags"]
    report = client.get("/api/reports", headers=headers)
    assert report.status_code == 200
    assert len(report.json()["daily_registrations"]) == 30
    assert len(report.json()["weekly_registrations"]) == 12
    assert len(report.json()["monthly_registrations"]) == 12
    csv = client.get("/api/reports/export.csv", headers=headers)
    assert csv.status_code == 200 and "emergency_visits" in csv.text


def test_login_required_and_receptionist_has_limited_record_access(client):
    assert client.get("/api/patients").status_code == 401
    admin_headers = auth(client)
    patient = create_patient(client, admin_headers)
    front_headers = auth(client, "front@test.local")
    directory = client.get("/api/patients", headers=front_headers)
    assert directory.status_code == 200
    assert "allergies" not in directory.json()[0]
    assert client.get(f"/api/patients/{patient['id']}", headers=front_headers).status_code == 403
    assert client.get(f"/api/patients/{patient['id']}/history", headers=front_headers).status_code == 403
    created_visit = client.post("/api/emergency", headers=front_headers, json={"patient_id": patient["id"], "chief_complaint": "Intake queue entry", "symptoms": "Synthetic private symptoms"})
    assert created_visit.status_code == 201
    dashboard = client.get("/api/dashboard", headers=front_headers).json()
    assert "symptoms" not in dashboard["recent_visits"][0]
    queue = client.get("/api/emergency/queue", headers=front_headers).json()
    assert "latest_vitals" not in queue[0] and "assessment" not in queue[0]
    assert client.post("/api/auth/register", json={}).status_code == 404


def test_doctor_assignment_note_status_and_patient_history(client):
    admin_headers = auth(client)
    patient = create_patient(client, admin_headers)
    visit = client.post("/api/emergency", headers=admin_headers, json={"patient_id": patient["id"], "chief_complaint": "Follow-up concern", "symptoms": "Reported discomfort"}).json()
    doctor = client.get("/api/users/doctors", headers=admin_headers).json()[0]
    nurse = client.get("/api/users/nurses", headers=admin_headers).json()[0]
    assigned = client.post(f"/api/emergency/{visit['id']}/assign", headers=admin_headers, json={"doctor_id": doctor["id"], "nurse_id": nurse["id"]})
    assert assigned.status_code == 200
    doctor_headers = auth(client, "doctor@test.local")
    queue = client.get("/api/emergency/queue", headers=doctor_headers)
    assert [item["id"] for item in queue.json()] == [visit["id"]]
    note = client.post(f"/api/emergency/{visit['id']}/notes", headers=doctor_headers, json={"note": "Synthetic review note for test."})
    assert note.status_code == 201
    completed = client.patch(f"/api/emergency/{visit['id']}/status", headers=doctor_headers, json={"status": "completed"})
    assert completed.status_code == 200
    backwards = client.patch(f"/api/emergency/{visit['id']}/status", headers=doctor_headers, json={"status": "registered"})
    assert backwards.status_code == 409
    history = client.get(f"/api/patients/{patient['id']}/history", headers=doctor_headers)
    assert history.status_code == 200
    assert history.json()["visits"][0]["notes"][0]["note"] == "Synthetic review note for test."


def test_staff_creation_and_department_management(client):
    headers = auth(client)
    response = client.post("/api/users", headers=headers, json={"full_name": "Another Nurse", "email": "another@test.local", "password": "TemporaryPass-2026", "role": "triage_nurse", "department": "Cardiology"})
    assert response.status_code == 201
    assert response.json()["department"] == "Cardiology"
    departments = client.get("/api/users/departments", headers=headers)
    assert departments.status_code == 200
    assert {d["name"] for d in departments.json()} >= {"Emergency", "Cardiology"}
