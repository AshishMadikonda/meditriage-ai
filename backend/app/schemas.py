from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


RoleName = Literal["administrator", "doctor", "receptionist", "triage_nurse"]
CaseStatus = Literal["registered", "awaiting_triage", "awaiting_doctor", "under_review", "completed"]


class LoginInput(BaseModel):
    email: str
    password: str


class UserCreate(BaseModel):
    email: str
    full_name: str = Field(min_length=2, max_length=140)
    password: str = Field(min_length=12, max_length=128)
    role: RoleName
    department: str | None = Field(default=None, max_length=100)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str
    department: str | None
    is_active: bool


class PatientCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=40)
    phone: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    emergency_contact: str | None = Field(default=None, max_length=200)
    medical_history: str | None = None
    allergies: str | None = None
    medications: str | None = None


class PatientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_code: str
    full_name: str
    date_of_birth: date | None
    gender: str | None
    phone: str | None
    email: str | None
    emergency_contact: str | None
    medical_history: str | None
    allergies: str | None
    medications: str | None
    created_at: datetime


class PatientDirectoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    patient_code: str
    full_name: str
    date_of_birth: date | None
    gender: str | None
    phone: str | None
    created_at: datetime


class VisitCreate(BaseModel):
    patient_id: int
    chief_complaint: str = Field(min_length=2, max_length=300)
    symptoms: str = Field(min_length=2, max_length=5000)
    symptom_duration: str | None = Field(default=None, max_length=120)
    medical_history: str | None = None
    allergies: str | None = None
    current_medications: str | None = None
    emergency_contact: str | None = Field(default=None, max_length=200)


class VitalsCreate(BaseModel):
    heart_rate: int | None = Field(default=None, ge=20, le=300)
    systolic_bp: int | None = Field(default=None, ge=40, le=300)
    diastolic_bp: int | None = Field(default=None, ge=20, le=200)
    temperature_c: float | None = Field(default=None, ge=25, le=45)
    respiratory_rate: int | None = Field(default=None, ge=1, le=100)
    spo2: int | None = Field(default=None, ge=0, le=100)
    observations: str | None = Field(default=None, max_length=3000)

    @model_validator(mode="after")
    def validate_pressure(self):
        if self.systolic_bp is not None and self.diastolic_bp is not None and self.systolic_bp <= self.diastolic_bp:
            raise ValueError("Systolic blood pressure must exceed diastolic blood pressure")
        if all(getattr(self, field) is None for field in ("heart_rate", "systolic_bp", "diastolic_bp", "temperature_c", "respiratory_rate", "spo2")):
            raise ValueError("Enter at least one vital sign")
        return self


class AssignInput(BaseModel):
    doctor_id: int | None = None
    nurse_id: int | None = None


class StatusInput(BaseModel):
    status: CaseStatus


class NoteCreate(BaseModel):
    note: str = Field(min_length=3, max_length=10000)
