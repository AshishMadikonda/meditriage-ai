from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import allow_roles
from app.models import ClinicalNote, EmergencyVisit, Patient, User
from app.schemas import PatientCreate, PatientDirectoryOut, PatientOut
from app.utils import make_code, record_audit

router = APIRouter(prefix="/patients", tags=["Patients"])
STAFF = ("administrator", "doctor", "receptionist", "triage_nurse")


@router.get("", response_model=list[PatientDirectoryOut])
def list_patients(search: str = Query(default="", max_length=120), limit: int = Query(default=100, ge=1, le=250), db: Session = Depends(get_db), _=Depends(allow_roles(*STAFF))):
    query = db.query(Patient)
    if search.strip():
        term = f"%{search.strip()}%"
        query = query.filter((Patient.full_name.ilike(term)) | (Patient.patient_code.ilike(term)) | (Patient.phone.ilike(term)))
    return query.order_by(Patient.created_at.desc()).limit(limit).all()


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "receptionist", "triage_nurse"))):
    patient = Patient(patient_code=make_code("PT"), **payload.model_dump())
    db.add(patient)
    db.flush()
    record_audit(db, actor.id, "patient_created", "patient", patient.id)
    db.commit()
    db.refresh(patient)
    return patient


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: int, db: Session = Depends(get_db), _=Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(patient_id: int, payload: PatientCreate, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "receptionist", "triage_nurse"))):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    for key, value in payload.model_dump().items():
        setattr(patient, key, value)
    record_audit(db, actor.id, "patient_updated", "patient", patient.id)
    db.commit()
    db.refresh(patient)
    return patient


@router.get("/{patient_id}/history")
def patient_history(patient_id: int, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    visits = db.query(EmergencyVisit).options(joinedload(EmergencyVisit.vitals), joinedload(EmergencyVisit.assessments), joinedload(EmergencyVisit.notes).joinedload(ClinicalNote.doctor)).filter(EmergencyVisit.patient_id == patient_id).order_by(EmergencyVisit.arrival_at.desc()).all()
    if actor.role == "doctor":
        visits = [visit for visit in visits if visit.assigned_doctor_id == actor.id]
        if not visits:
            raise HTTPException(status_code=403, detail="You can only access history for patients with a visit assigned to you")
    return {
        "patient": PatientOut.model_validate(patient),
        "visits": [{
            "id": v.id, "visit_code": v.visit_code, "chief_complaint": v.chief_complaint, "symptoms": v.symptoms,
            "symptom_duration": v.symptom_duration, "arrival_at": v.arrival_at, "status": v.status, "priority": v.priority,
            "vitals": [{"heart_rate": x.heart_rate, "systolic_bp": x.systolic_bp, "diastolic_bp": x.diastolic_bp, "temperature_c": x.temperature_c, "respiratory_rate": x.respiratory_rate, "spo2": x.spo2, "observations": x.observations, "taken_at": x.taken_at, "recorder": x.recorder.full_name} for x in v.vitals],
            "assessments": [{"priority": a.priority, "recommendation": a.recommendation, "flags": a.flags, "created_at": a.created_at} for a in v.assessments],
            "notes": ([{"doctor": n.doctor.full_name, "note": n.note, "created_at": n.created_at} for n in v.notes] if actor.role in ("administrator", "doctor") else []),
        } for v in visits]
    }
