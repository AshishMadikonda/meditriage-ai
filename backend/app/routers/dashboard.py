from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.dependencies import allow_roles
from app.models import EmergencyVisit, Patient, TriageAssessment, User
from app.routers.emergency import PRIORITY_ORDER, visit_summary

router = APIRouter(tags=["Dashboard and reports"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), actor: User = Depends(allow_roles("administrator", "doctor", "receptionist", "triage_nurse"))):
    now = datetime.now(timezone.utc)
    today_start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    base = db.query(EmergencyVisit)
    today = base.filter(EmergencyVisit.arrival_at >= today_start).count()
    pending = base.filter(EmergencyVisit.status.in_(["registered", "awaiting_triage"])).count()
    review = base.filter(EmergencyVisit.status.in_(["awaiting_doctor", "under_review"])).count()
    completed = base.filter(EmergencyVisit.status == "completed").count()
    latest = db.query(EmergencyVisit).options(joinedload(EmergencyVisit.patient), joinedload(EmergencyVisit.doctor), joinedload(EmergencyVisit.nurse), joinedload(EmergencyVisit.vitals), joinedload(EmergencyVisit.assessments)).order_by(EmergencyVisit.arrival_at.desc()).limit(6).all()
    priorities = {name: base.filter(EmergencyVisit.priority == name).count() for name in ("urgent", "review", "routine", "unassessed")}
    recent_visits = [visit_summary(v) for v in latest]
    if actor.role == "receptionist":
        for item in recent_visits:
            item.pop("symptoms", None)
            item.pop("latest_vitals", None)
            item.pop("assessment", None)
    return {"registered_patients": db.query(Patient).count(), "visits_today": today, "awaiting_assessment": pending, "under_doctor_review": review,
            "completed_consultations": completed, "active_doctors": db.query(User).filter(User.role == "doctor", User.is_active.is_(True)).count(),
            "priority_distribution": priorities, "recent_visits": recent_visits}


def report_data(db):
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=29)
    year_start = end - timedelta(days=364)
    visits = db.query(EmergencyVisit).options(joinedload(EmergencyVisit.assessments)).filter(EmergencyVisit.arrival_at >= year_start).all()
    daily = {}
    for offset in range(30):
        day = (start.date() + timedelta(days=offset)).isoformat()
        daily[day] = 0
    for v in visits:
        day = v.arrival_at.date().isoformat()
        if day in daily:
            daily[day] += 1
    def as_utc(value):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    status_visits = [v for v in visits if as_utc(v.arrival_at) >= start]
    by_status = {name: sum(1 for v in status_visits if v.status == name) for name in ("registered", "awaiting_triage", "awaiting_doctor", "under_review", "completed")}
    by_priority = {name: sum(1 for v in status_visits if v.priority == name) for name in ("urgent", "review", "routine", "unassessed")}
    week_start = end.date() - timedelta(days=end.weekday() + 7 * 11)
    weeks = {week_start + timedelta(days=7 * i): 0 for i in range(12)}
    for v in visits:
        date = v.arrival_at.date()
        monday = date - timedelta(days=date.weekday())
        if monday in weeks:
            weeks[monday] += 1
    month_start = end.date().replace(day=1)
    months = []
    cursor = month_start
    for _ in range(12):
        months.append(cursor)
        cursor = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
    month_counts = {month: 0 for month in months}
    for v in visits:
        month = v.arrival_at.date().replace(day=1)
        if month in month_counts:
            month_counts[month] += 1
    doctors = db.query(User).filter(User.role == "doctor", User.is_active.is_(True)).all()
    workload = [{"doctor": doc.full_name, "assigned_active": db.query(EmergencyVisit).filter(EmergencyVisit.assigned_doctor_id == doc.id, EmergencyVisit.status != "completed").count(), "completed_30d": db.query(EmergencyVisit).filter(EmergencyVisit.assigned_doctor_id == doc.id, EmergencyVisit.status == "completed", EmergencyVisit.arrival_at >= start).count()} for doc in doctors]
    waits = []
    for v in status_visits:
        if v.assessments:
            first = min(a.created_at for a in v.assessments)
            arrival = v.arrival_at
            if first.tzinfo is None:
                first = first.replace(tzinfo=timezone.utc)
            if arrival.tzinfo is None:
                arrival = arrival.replace(tzinfo=timezone.utc)
            waits.append(max(0, int((first - arrival).total_seconds() / 60)))
    return {"period_days": 30, "daily_registrations": [{"date": d, "visits": n} for d, n in daily.items()],
            "weekly_registrations": [{"week_start": d.isoformat(), "visits": n} for d, n in weeks.items()],
            "monthly_registrations": [{"month": d.strftime("%Y-%m"), "visits": month_counts[d]} for d in months],
            "queue_by_status": by_status, "priority_distribution": by_priority, "doctor_workload": workload,
            "average_waiting_minutes": round(sum(waits) / len(waits), 1) if waits else None, "wait_definition": "Average minutes from emergency arrival to the first saved triage assessment, among visits with an assessment."}


@router.get("/reports")
def reports(db: Session = Depends(get_db), _=Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    return report_data(db)


@router.get("/reports/export.csv")
def export_csv(db: Session = Depends(get_db), _=Depends(allow_roles("administrator", "doctor", "triage_nurse"))):
    from fastapi.responses import StreamingResponse
    import csv
    import io
    report = report_data(db)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["date", "emergency_visits"])
    writer.writerows((row["date"], row["visits"]) for row in report["daily_registrations"])
    writer.writerow([])
    writer.writerow(["queue_status", "count"])
    writer.writerows(report["queue_by_status"].items())
    buffer.seek(0)
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=meditriage-aggregate-report.csv"})
