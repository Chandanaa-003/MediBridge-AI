from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from .config import get_settings
from .database import get_db
from .dependencies import get_current_user, require_admin, resolve_hospital_id
from .models import DailyConsumption, ExpiryStatus, Hospital, InventoryTransaction, Medicine, MedicineBatch, TransactionType, User, UserRole
from .schemas import BatchCreate, BatchResponse, ConsumptionCreate, ConsumptionResponse, HospitalCreate, HospitalResponse, MedicineCreate, MedicineResponse, TransactionCreate, TransactionPageResponse, TransactionResponse

router = APIRouter(prefix="/api", tags=["inventory"])


def expiry_status(expiry: date) -> ExpiryStatus:
    today = date.today()
    if expiry < today:
        return ExpiryStatus.EXPIRED
    if expiry <= today + timedelta(days=get_settings().expiry_warning_days):
        return ExpiryStatus.EXPIRING_SOON
    return ExpiryStatus.ACTIVE


def serialize_batch(batch: MedicineBatch) -> BatchResponse:
    return BatchResponse.model_validate({"id": batch.id, "hospital_id": batch.hospital_id, "medicine_id": batch.medicine_id, "batch_number": batch.batch_number, "manufacturing_date": batch.manufacturing_date, "expiry_date": batch.expiry_date, "available_quantity": batch.available_quantity, "expiry_status": expiry_status(batch.expiry_date), "low_stock": batch.available_quantity <= get_settings().low_stock_threshold, "medicine": batch.medicine, "created_at": batch.created_at})


@router.get("/hospitals", response_model=list[HospitalResponse])
def list_hospitals(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = select(Hospital).order_by(Hospital.name)
    if user.role != UserRole.ADMIN:
        query = query.where(Hospital.id == user.hospital_id)
    return db.scalars(query).all()


@router.get("/hospitals/{hospital_id}", response_model=HospitalResponse)
def get_hospital(hospital_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    resolve_hospital_id(hospital_id, user)
    hospital = db.get(Hospital, hospital_id)
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital not found")
    return hospital


@router.post("/hospitals", response_model=HospitalResponse, status_code=status.HTTP_201_CREATED)
def create_hospital(payload: HospitalCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    hospital = Hospital(**payload.model_dump())
    db.add(hospital)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Hospital name already exists")
    db.refresh(hospital)
    return hospital


@router.put("/hospitals/{hospital_id}", response_model=HospitalResponse)
def update_hospital(hospital_id: int, payload: HospitalCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    hospital = db.get(Hospital, hospital_id)
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital not found")
    for key, value in payload.model_dump().items():
        setattr(hospital, key, value)
    db.commit(); db.refresh(hospital)
    return hospital


@router.delete("/hospitals/{hospital_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_hospital(hospital_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    hospital = db.get(Hospital, hospital_id)
    if not hospital:
        raise HTTPException(status_code=404, detail="Hospital not found")
    db.delete(hospital); db.commit()


@router.get("/medicines", response_model=list[MedicineResponse])
def list_medicines(q: str | None = None, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    query = select(Medicine).order_by(Medicine.name)
    if q:
        term = f"%{q.strip()}%"
        query = query.where(or_(Medicine.name.ilike(term), Medicine.generic_name.ilike(term), Medicine.category.ilike(term)))
    return db.scalars(query).all()


@router.post("/medicines", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
def create_medicine(payload: MedicineCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    medicine = Medicine(**payload.model_dump())
    db.add(medicine); db.commit(); db.refresh(medicine)
    return medicine


@router.get("/medicines/{medicine_id}", response_model=MedicineResponse)
def get_medicine(medicine_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    medicine = db.get(Medicine, medicine_id)
    if not medicine:
        raise HTTPException(status_code=404, detail="Medicine not found")
    return medicine


@router.post("/inventory/batches", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def create_batch(payload: BatchCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    hospital_id = resolve_hospital_id(payload.hospital_id, user)
    if not db.get(Hospital, hospital_id) or not db.get(Medicine, payload.medicine_id):
        raise HTTPException(status_code=404, detail="Hospital or medicine not found")
    existing = db.scalar(select(MedicineBatch).where(MedicineBatch.hospital_id == hospital_id, MedicineBatch.medicine_id == payload.medicine_id, MedicineBatch.batch_number == payload.batch_number))
    if existing:
        raise HTTPException(status_code=409, detail="Batch already exists for this medicine and hospital")
    batch = MedicineBatch(**payload.model_dump(exclude={"hospital_id"}), hospital_id=hospital_id)
    db.add(batch); db.commit(); db.refresh(batch)
    return serialize_batch(batch)


@router.get("/inventory/batches", response_model=dict)
def list_batches(hospital_id: int | None = None, medicine_id: int | None = None, expiry_status_filter: ExpiryStatus | None = Query(None, alias="expiry_status"), q: str | None = None, low_stock_only: bool = False, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    hospital_id = resolve_hospital_id(hospital_id, user)
    query = select(MedicineBatch).options(joinedload(MedicineBatch.medicine)).order_by(MedicineBatch.expiry_date)
    if hospital_id is not None: query = query.where(MedicineBatch.hospital_id == hospital_id)
    if medicine_id is not None: query = query.where(MedicineBatch.medicine_id == medicine_id)
    if q: query = query.join(Medicine).where(or_(MedicineBatch.batch_number.ilike(f"%{q}%"), Medicine.name.ilike(f"%{q}%"), Medicine.generic_name.ilike(f"%{q}%")))
    rows = db.scalars(query).all()
    filtered = [row for row in rows if (expiry_status_filter is None or expiry_status(row.expiry_date) == expiry_status_filter) and (not low_stock_only or row.available_quantity <= get_settings().low_stock_threshold)]
    total = len(filtered); start = (page - 1) * page_size
    return {"items": [serialize_batch(row) for row in filtered[start:start + page_size]], "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}


@router.post("/inventory/transactions", response_model=list[TransactionResponse], status_code=status.HTTP_201_CREATED)
def create_transaction(payload: TransactionCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    hospital_id = resolve_hospital_id(payload.hospital_id, user)
    base = select(MedicineBatch).where(MedicineBatch.hospital_id == hospital_id, MedicineBatch.medicine_id == payload.medicine_id)
    if payload.batch_id is not None: base = base.where(MedicineBatch.id == payload.batch_id)
    batches = db.scalars(base.order_by(MedicineBatch.expiry_date)).all()
    if not batches: raise HTTPException(status_code=404, detail="No matching inventory batch found")
    if payload.transaction_type == TransactionType.STOCK_IN and payload.batch_id is None:
        raise HTTPException(status_code=422, detail="A batch is required for stock-in")
    if payload.transaction_type in (TransactionType.STOCK_OUT, TransactionType.ADJUSTMENT) and payload.transaction_type == TransactionType.STOCK_OUT:
        batches = [batches[0]] if payload.batch_id else batches
        available = sum(max(batch.available_quantity, 0) for batch in batches if batch.expiry_date >= date.today())
        if available < payload.quantity: raise HTTPException(status_code=409, detail="Insufficient non-expired stock")
    remaining = payload.quantity; created = []
    for batch in batches:
        if remaining <= 0: break
        if payload.transaction_type == TransactionType.STOCK_IN:
            moved = remaining; batch.available_quantity += moved
        elif payload.transaction_type == TransactionType.STOCK_OUT:
            if batch.expiry_date < date.today() or batch.available_quantity <= 0: continue
            moved = min(batch.available_quantity, remaining); batch.available_quantity -= moved
        else:
            if payload.batch_id is None: raise HTTPException(status_code=422, detail="A batch is required for adjustment")
            if batch.available_quantity < payload.quantity: raise HTTPException(status_code=409, detail="Adjustment would create negative stock")
            moved = payload.quantity; batch.available_quantity -= moved
        created.append(InventoryTransaction(hospital_id=hospital_id, medicine_id=payload.medicine_id, batch_id=batch.id, transaction_type=payload.transaction_type, quantity=moved, notes=payload.notes, created_by=user.id)); remaining -= moved
    if remaining: raise HTTPException(status_code=409, detail="Unable to apply requested stock movement")
    db.add_all(created); db.commit()
    for item in created: db.refresh(item)
    return created


@router.get("/inventory/transactions", response_model=TransactionPageResponse)
def list_transactions(hospital_id: int | None = None, medicine_id: int | None = None, transaction_type: TransactionType | None = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    hospital_id = resolve_hospital_id(hospital_id, user)
    query = select(InventoryTransaction).order_by(InventoryTransaction.created_at.desc())
    if hospital_id is not None: query = query.where(InventoryTransaction.hospital_id == hospital_id)
    if medicine_id is not None: query = query.where(InventoryTransaction.medicine_id == medicine_id)
    if transaction_type is not None: query = query.where(InventoryTransaction.transaction_type == transaction_type)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return TransactionPageResponse(
        items=[TransactionResponse.model_validate(item) for item in items],
        page=page,
        page_size=page_size,
        total=total,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("/inventory/consumption", response_model=ConsumptionResponse, status_code=status.HTTP_201_CREATED)
def record_consumption(payload: ConsumptionCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    hospital_id = resolve_hospital_id(payload.hospital_id, user)
    record = db.scalar(select(DailyConsumption).where(DailyConsumption.hospital_id == hospital_id, DailyConsumption.medicine_id == payload.medicine_id, DailyConsumption.consumption_date == payload.consumption_date))
    if record: record.quantity += payload.quantity
    else: record = DailyConsumption(**payload.model_dump(exclude={"hospital_id"}), hospital_id=hospital_id); db.add(record)
    db.commit(); db.refresh(record)
    return record


@router.get("/inventory/consumption", response_model=list[ConsumptionResponse])
def list_consumption(hospital_id: int | None = None, medicine_id: int | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    hospital_id = resolve_hospital_id(hospital_id, user)
    query = select(DailyConsumption).order_by(DailyConsumption.consumption_date.desc())
    if hospital_id is not None: query = query.where(DailyConsumption.hospital_id == hospital_id)
    if medicine_id is not None: query = query.where(DailyConsumption.medicine_id == medicine_id)
    return db.scalars(query).all()
