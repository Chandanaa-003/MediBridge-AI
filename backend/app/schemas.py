from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from .models import ExpiryStatus, TransactionType, UserRole


class HospitalCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.HOSPITAL
    hospital: HospitalCreate | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    hospital_id: int | None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class HospitalResponse(HospitalCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime | None = None


class MedicineCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    generic_name: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=100)
    strength: str = Field(min_length=1, max_length=80)
    dosage_form: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=40)


class MedicineResponse(MedicineCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime | None = None


class BatchCreate(BaseModel):
    hospital_id: int | None = None
    medicine_id: int
    batch_number: str = Field(min_length=1, max_length=80)
    manufacturing_date: date
    expiry_date: date
    available_quantity: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def valid_dates(self):
        if self.expiry_date <= self.manufacturing_date:
            raise ValueError("Expiry date must be after manufacturing date")
        return self


class BatchResponse(BatchCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    hospital_id: int
    expiry_status: ExpiryStatus
    low_stock: bool
    medicine: MedicineResponse | None = None
    created_at: datetime | None = None


class TransactionCreate(BaseModel):
    hospital_id: int | None = None
    medicine_id: int
    batch_id: int | None = None
    transaction_type: TransactionType
    quantity: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=500)


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    hospital_id: int
    medicine_id: int
    batch_id: int
    transaction_type: TransactionType
    quantity: int
    notes: str | None
    created_by: int | None
    created_at: datetime | None = None


class TransactionPageResponse(BaseModel):
    items: list[TransactionResponse]
    page: int
    page_size: int
    total: int
    pages: int


class ConsumptionCreate(BaseModel):
    hospital_id: int | None = None
    medicine_id: int
    consumption_date: date
    quantity: int = Field(gt=0)


class ConsumptionResponse(ConsumptionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    hospital_id: int
    created_at: datetime | None = None


