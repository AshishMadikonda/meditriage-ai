from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.core.config import CORS_ORIGINS, SEED_ADMIN_EMAIL, SEED_ADMIN_PASSWORD, SEED_DEMO_DATA
from app.database import Base, SessionLocal, engine
from app.models import Department, EmergencyVisit, Patient, TriageAssessment, User, VitalSign
from app.routers import auth, dashboard, emergency, patients, users
from app.security import hash_password
from app.triage_engine import evaluate_triage
from app.utils import make_code


def initialize_database():
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == SEED_ADMIN_EMAIL).first()
        if not admin:
            department = db.query(Department).filter(Department.name == "Administration").first()
            if not department:
                department = Department(name="Administration")
                db.add(department)
                db.flush()
            admin = User(email=SEED_ADMIN_EMAIL, full_name="Demo Administrator", password_hash=hash_password(SEED_ADMIN_PASSWORD), role="administrator", department_record=department)
            db.add(admin)
            db.flush()
        if SEED_DEMO_DATA and db.query(Patient).count() == 0:
            examples = [
                ("Demo Patient 001", "Chest discomfort reported", "Chest pain since this morning", {"heart_rate": 118, "systolic_bp": 142, "diastolic_bp": 88, "temperature_c": 37.2, "respiratory_rate": 22, "spo2": 96}),
                ("Demo Patient 002", "Fever and fatigue", "Fever and fatigue for one day", {"heart_rate": 96, "systolic_bp": 122, "diastolic_bp": 78, "temperature_c": 38.4, "respiratory_rate": 18, "spo2": 97}),
                ("Demo Patient 003", "Minor hand injury", "Small cut on left hand", {"heart_rate": 78, "systolic_bp": 116, "diastolic_bp": 74, "temperature_c": 36.8, "respiratory_rate": 16, "spo2": 99}),
            ]
            for name, complaint, symptoms, values in examples:
                patient = Patient(patient_code=make_code("PT"), full_name=name, medical_history="Synthetic demo record")
                db.add(patient)
                db.flush()
                visit = EmergencyVisit(visit_code=make_code("ER"), patient_id=patient.id, chief_complaint=complaint, symptoms=symptoms, medical_history=patient.medical_history, created_by_id=admin.id, status="awaiting_doctor")
                db.add(visit)
                db.flush()
                db.add(VitalSign(visit_id=visit.id, recorded_by_id=admin.id, **values))
                result = evaluate_triage(symptoms, values)
                visit.priority = result["priority"]
                db.add(TriageAssessment(visit_id=visit.id, created_by_id=admin.id, **result))
            db.flush()
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="MediTriage AI", version="1.0.0", description="Hospital emergency workflow and illustrative clinical decision support. This system does not diagnose or replace clinical judgment.", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False, allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])
app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(patients.router, prefix="/api")
app.include_router(emergency.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/api/health", tags=["System"])
def health():
    return {"status": "ok", "service": "MediTriage AI"}
