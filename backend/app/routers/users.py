from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import allow_roles, current_user
from app.models import AuditLog, Department, User
from app.schemas import UserCreate, UserOut
from app.security import hash_password
from app.utils import record_audit

router = APIRouter(prefix="/users", tags=["Staff"])


@router.get("/doctors", response_model=list[UserOut])
def doctors(db: Session = Depends(get_db), _=Depends(current_user)):
    return db.query(User).filter(User.role == "doctor", User.is_active.is_(True)).order_by(User.full_name).all()


@router.get("/nurses", response_model=list[UserOut])
def nurses(db: Session = Depends(get_db), _=Depends(current_user)):
    return db.query(User).filter(User.role == "triage_nurse", User.is_active.is_(True)).order_by(User.full_name).all()


@router.get("", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _=Depends(allow_roles("administrator"))):
    return db.query(User).order_by(User.full_name).all()


@router.post("", response_model=UserOut, status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db), admin: User = Depends(allow_roles("administrator"))):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    department = None
    if payload.department and payload.department.strip():
        name = payload.department.strip()
        department = db.query(Department).filter(Department.name.ilike(name)).first()
        if not department:
            department = Department(name=name)
            db.add(department)
            db.flush()
    user = User(email=email, full_name=payload.full_name, password_hash=hash_password(payload.password), role=payload.role, department_record=department)
    db.add(user)
    db.flush()
    record_audit(db, admin.id, "staff_created", "user", user.id, {"role": user.role})
    db.commit()
    db.refresh(user)
    return user


@router.get("/departments")
def list_departments(db: Session = Depends(get_db), _=Depends(current_user)):
    return [{"id": d.id, "name": d.name} for d in db.query(Department).order_by(Department.name).all()]


@router.post("/departments", status_code=201)
def create_department(name: str, db: Session = Depends(get_db), admin: User = Depends(allow_roles("administrator"))):
    clean_name = name.strip()
    if not clean_name or len(clean_name) > 100:
        raise HTTPException(status_code=422, detail="Department name must contain 1 to 100 characters")
    if db.query(Department).filter(Department.name.ilike(clean_name)).first():
        raise HTTPException(status_code=409, detail="Department already exists")
    department = Department(name=clean_name)
    db.add(department)
    db.flush()
    record_audit(db, admin.id, "department_created", "department", department.id)
    db.commit()
    return {"id": department.id, "name": department.name}


@router.get("/audit")
def audit_events(limit: int = 100, db: Session = Depends(get_db), _=Depends(allow_roles("administrator"))):
    limit = max(1, min(limit, 250))
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    actors = {u.id: u.full_name for u in db.query(User).filter(User.id.in_([r.actor_id for r in rows if r.actor_id is not None])).all()} if rows else {}
    return [{"id": row.id, "actor": actors.get(row.actor_id, "System"), "action": row.action, "entity_type": row.entity_type, "entity_id": row.entity_id, "detail": row.detail, "created_at": row.created_at} for row in rows]


@router.patch("/{user_id}/active", response_model=UserOut)
def set_active(user_id: int, active: bool, db: Session = Depends(get_db), admin: User = Depends(allow_roles("administrator"))):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Staff account not found")
    if user.id == admin.id and not active:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account")
    user.is_active = active
    record_audit(db, admin.id, "staff_status_changed", "user", user.id, {"active": active})
    db.commit()
    db.refresh(user)
    return user
