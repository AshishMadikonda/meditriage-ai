from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import allow_roles, current_user
from app.models import ClinicalNote, EmergencyVisit, Patient, TriageAssessment, User, VitalSign
from app.schemas import AssignInput, NoteCreate, StatusInput, VisitCreate, VitalsCreate
from app.triage_engine import evaluate_triage
from app.utils import make_code, record_audit

router = APIRouter(prefix="/emergency", tags=["Emergency care"])
STAFF = ("administrator", "doctor", "receptionist", "triage_nurse")
PRIORITY_ORDER = {"urgent": 0, "review": 1, "routine": 2, "unassessed": 3}
STATUS_ORDER = {"registered": 0, "awaiting_triage": 1, "awaiting_doctor": 2, "under_review": 3, "completed": 4}


def get_visit(db, visit_id, actor=None):
    visit = db.query(EmergencyVisit).options(joinedload(EmergencyVisit.patient), joinedload(EmergencyVisit.doctor), joinedload(EmergencyVisit.nurse), joinedload(EmergencyVisit.vitals), joinedload(EmergencyVisit.assessments)).filter(EmergencyVisit.id == visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="Emergency visit not found")
    if actor and actor.role == "doctor" and visit.assigned_doctor_id != actor.id:
        raise HTTPException(status_code=403, detail="You can only access visits assigned to you")
    return visit


def visit_summary(v):
    latest = v.vitals[-1] if v.vitals else None
    assessment = v.assessments[-1] if v.assessments else None
    return {
        "id": v.id, "visit_code": v.visit_code, "patient_id": v.patient_id, "patient_code": v.patient.patient_code,
        "patient_name": v.patient.full_name, "chief_complaint": v.chief_complaint, "symptoms": v.symptoms,
        "symptom_duration": v.symptom_duration, "arrival_at": v.arrival_at, "status": v.status, "priority": v.priority,
        "assigned_doctor_id": v.assigned_doctor_id, "doctor_name": v.doctor.full_name if v.doctor else None,
        "assigned_nurse_id": v.assigned_nurse_id, "nurse_name": v.nurse.full_name if v.nurse else None,
        "latest_vitals": {"heart_rate": latest.heart_rate, "systolic_bp": latest.systolic_bp, "diastolic_bp": latest.diastolic_bp, "temperature_c": latest.temperature_c, "respiratory_rate": latest.respiratory_rate, "spo2": latest.spo2, "taken_at": latest.taken_at} if latest else None,
        "assessment": {"recommendation": assessment.recommendation, "flags": assessment.flags, "created_at": assessment.created_at} if assessment else None,
    }


@router.post("", status_code=201)
def create_visit(payload: VisitCreate, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "receptionist", "triage_nurse"))):
    if not db.get(Patient, payload.patient_id):
        raise HTTPException(status_code=404, detail="Patient not found")
    visit = EmergencyVisit(visit_code=make_code("ER"), created_by_id=actor.id, **payload.model_dump())
    db.add(visit)
    db.flush()
    record_audit(db, actor.id, "emergency_visit_created", "emergency_visit", visit.id)
    db.commit()
    return {"id": visit.id, "visit_code": visit.visit_code, "status": visit.status}


@router.get("/queue")
def queue(status: str | None = Query(default=None), search: str = Query(default="", max_length=100), db: Session = Depends(get_db), actor: User = Depends(allow_roles(*STAFF))):
    query = db.query(EmergencyVisit).options(joinedload(EmergencyVisit.patient), joinedload(EmergencyVisit.doctor), joinedload(EmergencyVisit.nurse), joinedload(EmergencyVisit.vitals), joinedload(EmergencyVisit.assessments))
    if status:
        query = query.filter(EmergencyVisit.status == status)
    if actor.role == "doctor":
        query = query.filter(EmergencyVisit.assigned_doctor_id == actor.id)
    if search.strip():
        term = f"%{search.strip()}%"
        query = query.join(Patient).filter((Patient.full_name.ilike(term)) | (Patient.patient_code.ilike(term)) | (EmergencyVisit.visit_code.ilike(term)) | (EmergencyVisit.chief_complaint.ilike(term)))
    rows = query.all()
    rows.sort(key=lambda v: (PRIORITY_ORDER.get(v.priority, 4), v.arrival_at))
    summaries = [visit_summary(v) for v in rows]
    if actor.role == "receptionist":
        for item in summaries:
            item.pop("symptoms", None)
            item.pop("latest_vitals", None)
            item.pop("assessment", None)
    return summaries


@router.get("/{visit_id}")
def visit_detail(visit_id: int, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    v = get_visit(db, visit_id, actor)
    return {**visit_summary(v), "medical_history": v.medical_history, "allergies": v.allergies, "current_medications": v.current_medications, "emergency_contact": v.emergency_contact,
            "vitals_history": [{"heart_rate": x.heart_rate, "systolic_bp": x.systolic_bp, "diastolic_bp": x.diastolic_bp, "temperature_c": x.temperature_c, "respiratory_rate": x.respiratory_rate, "spo2": x.spo2, "observations": x.observations, "taken_at": x.taken_at, "recorder": x.recorder.full_name} for x in v.vitals]}


@router.post("/{visit_id}/vitals", status_code=201)
def add_vitals(visit_id: int, payload: VitalsCreate, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    visit = get_visit(db, visit_id, actor)
    vitals = VitalSign(visit_id=visit.id, recorded_by_id=actor.id, **payload.model_dump())
    db.add(vitals)
    db.flush()
    record_audit(db, actor.id, "vitals_recorded", "emergency_visit", visit.id)
    db.commit()
    return {"id": vitals.id, "taken_at": vitals.taken_at}


@router.post("/{visit_id}/assess")
def assess(visit_id: int, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    visit = get_visit(db, visit_id, actor)
    latest = visit.vitals[-1] if visit.vitals else None
    values = {field: getattr(latest, field) if latest else None for field in ("heart_rate", "systolic_bp", "diastolic_bp", "temperature_c", "respiratory_rate", "spo2")}
    result = evaluate_triage(visit.symptoms, values)
    assessment = TriageAssessment(visit_id=visit.id, created_by_id=actor.id, **result)
    db.add(assessment)
    visit.priority = result["priority"]
    if visit.status in ("registered", "awaiting_triage"):
        visit.status = "awaiting_doctor"
    record_audit(db, actor.id, "triage_assessed", "emergency_visit", visit.id, {"priority": result["priority"]})
    db.commit()
    return {**result, "created_at": assessment.created_at}


@router.post("/{visit_id}/assign")
def assign(visit_id: int, payload: AssignInput, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "triage_nurse"))):
    visit = get_visit(db, visit_id)
    if payload.doctor_id is not None:
        doctor = db.get(User, payload.doctor_id)
        if not doctor or doctor.role != "doctor" or not doctor.is_active:
            raise HTTPException(status_code=422, detail="Select an active doctor account")
        visit.assigned_doctor_id = doctor.id
        if visit.status in ("registered", "awaiting_triage"):
            visit.status = "awaiting_doctor"
    if payload.nurse_id is not None:
        nurse = db.get(User, payload.nurse_id)
        if not nurse or nurse.role != "triage_nurse" or not nurse.is_active:
            raise HTTPException(status_code=422, detail="Select an active triage nurse account")
        visit.assigned_nurse_id = nurse.id
    record_audit(db, actor.id, "visit_assignment_changed", "emergency_visit", visit.id, {"doctor_id": visit.assigned_doctor_id, "nurse_id": visit.assigned_nurse_id})
    db.commit()
    return {"assigned_doctor_id": visit.assigned_doctor_id, "assigned_nurse_id": visit.assigned_nurse_id, "status": visit.status}


@router.patch("/{visit_id}/status")
def update_status(visit_id: int, payload: StatusInput, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    visit = get_visit(db, visit_id, actor)
    if payload.status == "completed" and actor.role != "doctor" and actor.role != "administrator":
        raise HTTPException(status_code=403, detail="Only a doctor can complete a consultation")
    if payload.status == "under_review" and actor.role == "triage_nurse":
        raise HTTPException(status_code=403, detail="A doctor must start clinical review")
    if STATUS_ORDER[payload.status] < STATUS_ORDER[visit.status]:
        raise HTTPException(status_code=409, detail="Visit statuses cannot move backward. Create a new visit if further emergency review is needed.")
    old = visit.status
    visit.status = payload.status
    record_audit(db, actor.id, "visit_status_changed", "emergency_visit", visit.id, {"from": old, "to": payload.status})
    db.commit()
    return {"id": visit.id, "status": visit.status}


@router.post("/{visit_id}/notes", status_code=201)
def add_note(visit_id: int, payload: NoteCreate, db: Session = Depends(get_db), actor: User = Depends(allow_roles("doctor"))):
    visit = get_visit(db, visit_id, actor)
    note = ClinicalNote(visit_id=visit.id, doctor_id=actor.id, note=payload.note)
    db.add(note)
    record_audit(db, actor.id, "clinical_note_added", "emergency_visit", visit.id)
    db.commit()
    return {"id": note.id, "created_at": note.created_at}


@router.get("/{visit_id}/notes")
def list_notes(visit_id: int, db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "doctor"))):
    get_visit(db, visit_id, actor)
    return [{"id": n.id, "doctor": n.doctor.full_name, "note": n.note, "created_at": n.created_at} for n in db.query(ClinicalNote).options(joinedload(ClinicalNote.doctor)).filter(ClinicalNote.visit_id == visit_id).order_by(ClinicalNote.created_at.desc()).all()]
