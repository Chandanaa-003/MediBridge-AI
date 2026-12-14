"""Seed synthetic, repeatable Phase 2 demo data.

Run from the backend directory after the database has been migrated:
    python seed_demo_data.py

The records use deterministic names, batch numbers, and transaction notes. A
second run only reports existing records and does not update or delete data.
"""

from datetime import date, timedelta

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import DailyConsumption, Hospital, InventoryTransaction, Medicine, MedicineBatch, TransactionType


HOSPITALS = [
    ("Harborview Regional Medical Center", "Seattle", "Washington"),
    ("Redstone County Hospital", "Austin", "Texas"),
    ("Greenfield University Hospital", "Boston", "Massachusetts"),
]

MEDICINES = [
    ("Piperacillin/Tazobactam", "Piperacillin/tazobactam", "Antibiotic", "4.5 g", "IV vial", "vial"),
    ("Norepinephrine", "Norepinephrine bitartrate", "Critical care", "4 mg/4 mL", "Injection ampoule", "ampoule"),
    ("Enoxaparin", "Enoxaparin sodium", "Anticoagulant", "40 mg/0.4 mL", "Prefilled syringe", "syringe"),
    ("Levothyroxine", "Levothyroxine sodium", "Endocrine", "100 mcg", "Tablet", "tablet"),
    ("Pantoprazole", "Pantoprazole sodium", "Gastrointestinal", "40 mg", "IV vial", "vial"),
    ("Lidocaine", "Lidocaine hydrochloride", "Local anesthetic", "2%", "Injection vial", "vial"),
    ("Furosemide", "Furosemide", "Cardiovascular", "40 mg", "Tablet", "tablet"),
    ("Cefepime", "Cefepime hydrochloride", "Antibiotic", "2 g", "IV vial", "vial"),
    ("Dexamethasone", "Dexamethasone sodium phosphate", "Anti-inflammatory", "4 mg", "Tablet", "tablet"),
    ("Potassium Chloride", "Potassium chloride", "Electrolyte", "20 mEq/100 mL", "IV bag", "bag"),
]

# hospital index, medicine index, expiry offset, stock-in, stock-out
BATCHES = [
    (0, 0, 400, 300, 60), (0, 1, 12, 50, 42), (0, 2, 280, 1000, 100),
    (0, 3, -15, 120, 120), (0, 4, 75, 240, 60), (0, 5, 210, 80, 75),
    (0, 6, 380, 200, 50),
    (1, 7, -10, 100, 100), (1, 8, 20, 120, 108), (1, 9, 450, 600, 100),
    (1, 0, 70, 180, 70), (1, 1, 8, 40, 34), (1, 2, 240, 180, 50),
    (1, 4, -25, 90, 90),
    (2, 7, 500, 900, 100), (2, 8, 120, 300, 80), (2, 9, 18, 70, 61),
    (2, 3, 365, 140, 50), (2, 5, -5, 60, 60), (2, 6, 270, 700, 50),
]


def get_or_create_hospitals(db):
    hospitals = []
    for name, city, state in HOSPITALS:
        hospital = db.scalar(select(Hospital).where(Hospital.name == name))
        if hospital is None:
            hospital = Hospital(name=name, city=city, state=state)
            db.add(hospital)
            db.flush()
        hospitals.append(hospital)
    return hospitals


def get_or_create_medicines(db):
    medicines = []
    for name, generic_name, category, strength, dosage_form, unit in MEDICINES:
        medicine = db.scalar(select(Medicine).where(Medicine.name == name))
        if medicine is None:
            medicine = Medicine(name=name, generic_name=generic_name, category=category, strength=strength, dosage_form=dosage_form, unit=unit)
            db.add(medicine)
            db.flush()
        medicines.append(medicine)
    return medicines


def seed_demo_data() -> dict[str, int]:
    # This only creates missing tables for local development; it never alters
    # existing rows. Production databases should run `alembic upgrade head`.
    Base.metadata.create_all(bind=engine)
    today = date.today()
    created = {"hospitals": 0, "medicines": 0, "batches": 0, "transactions": 0, "consumption": 0}
    db = SessionLocal()
    try:
        before_hospitals = db.scalar(select(Hospital.id).limit(1))
        hospitals = get_or_create_hospitals(db)
        created["hospitals"] = len(HOSPITALS) if before_hospitals is None else 0
        before_medicines = db.scalar(select(Medicine.id).limit(1))
        medicines = get_or_create_medicines(db)
        created["medicines"] = len(MEDICINES) if before_medicines is None else 0

        for index, (hospital_index, medicine_index, expiry_offset, stock_in, stock_out) in enumerate(BATCHES, start=1):
            hospital = hospitals[hospital_index]
            medicine = medicines[medicine_index]
            batch_number = f"EXPERIMENT-{index:03d}"
            batch = db.scalar(select(MedicineBatch).where(MedicineBatch.hospital_id == hospital.id, MedicineBatch.medicine_id == medicine.id, MedicineBatch.batch_number == batch_number))
            if batch is None:
                batch = MedicineBatch(
                    hospital_id=hospital.id,
                    medicine_id=medicine.id,
                    batch_number=batch_number,
                    manufacturing_date=today - timedelta(days=365),
                    expiry_date=today + timedelta(days=expiry_offset),
                    available_quantity=stock_in - stock_out,
                )
                db.add(batch)
                db.flush()
                created["batches"] += 1

            stock_in_note = f"DEMO-DATA {batch_number} initial stock-in"
            if db.scalar(select(InventoryTransaction.id).where(InventoryTransaction.notes == stock_in_note)) is None:
                db.add(InventoryTransaction(hospital_id=hospital.id, medicine_id=medicine.id, batch_id=batch.id, transaction_type=TransactionType.STOCK_IN, quantity=stock_in, notes=stock_in_note))
                created["transactions"] += 1
            stock_out_note = f"DEMO-DATA {batch_number} routine stock-out"
            if db.scalar(select(InventoryTransaction.id).where(InventoryTransaction.notes == stock_out_note)) is None and stock_out:
                db.add(InventoryTransaction(hospital_id=hospital.id, medicine_id=medicine.id, batch_id=batch.id, transaction_type=TransactionType.STOCK_OUT, quantity=stock_out, notes=stock_out_note))
                created["transactions"] += 1

        for hospital_index, hospital in enumerate(hospitals):
            for medicine_index, medicine in enumerate(medicines[:5]):
                for days_ago, quantity in ((1, 12 + medicine_index * 3 + hospital_index * 2), (3, 9 + medicine_index * 2), (7, 14 + hospital_index * 3)):
                    consumption_date = today - timedelta(days=days_ago)
                    existing = db.scalar(select(DailyConsumption.id).where(DailyConsumption.hospital_id == hospital.id, DailyConsumption.medicine_id == medicine.id, DailyConsumption.consumption_date == consumption_date))
                    if existing is None:
                        db.add(DailyConsumption(hospital_id=hospital.id, medicine_id=medicine.id, consumption_date=consumption_date, quantity=quantity))
                        created["consumption"] += 1
        db.commit()
        return created
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    counts = seed_demo_data()
    print("Synthetic demo data seeding complete:")
    for name, count in counts.items():
        print(f"  {name}: {count} created")

