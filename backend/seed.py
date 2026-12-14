"""Seed deterministic synthetic Phase 2 demo data.

Run from backend after configuring .env: `python seed.py`.
"""
from datetime import date, timedelta

from sqlalchemy import select

from app.auth import hash_password
from app.database import Base, SessionLocal, engine
from app.models import Hospital, Medicine, MedicineBatch, User, UserRole


HOSPITALS = [
    ("Northstar Medical Center", "Indianapolis", "Indiana"),
    ("Riverbend University Hospital", "Columbus", "Ohio"),
    ("Lakeside Community Health", "Chicago", "Illinois"),
]
MEDICINES = [
    ("Ceftriaxone", "Ceftriaxone", "Antibiotic", "1 g", "Vial", "vial"),
    ("Insulin Glargine", "Insulin glargine", "Endocrine", "100 units/mL", "Pen", "pen"),
    ("Amoxicillin", "Amoxicillin", "Antibiotic", "500 mg", "Capsule", "capsule"),
    ("Atorvastatin", "Atorvastatin", "Cardiovascular", "20 mg", "Tablet", "tablet"),
    ("Heparin Sodium", "Heparin sodium", "Anticoagulant", "5,000 units/mL", "Vial", "vial"),
    ("Acetaminophen", "Acetaminophen", "Analgesic", "500 mg", "Tablet", "tablet"),
    ("Metformin", "Metformin hydrochloride", "Endocrine", "500 mg", "Tablet", "tablet"),
    ("Ondansetron", "Ondansetron", "Antiemetic", "4 mg", "Tablet", "tablet"),
    ("Vancomycin", "Vancomycin hydrochloride", "Antibiotic", "1 g", "Vial", "vial"),
    ("Amlodipine", "Amlodipine besylate", "Cardiovascular", "10 mg", "Tablet", "tablet"),
]


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin = db.scalar(select(User).where(User.email == "admin@medibridge.demo"))
        if not admin:
            db.add(User(email="admin@medibridge.demo", full_name="MediBridge Admin", password_hash=hash_password("AdminDemo123!"), role=UserRole.ADMIN))
        hospitals = []
        for name, city, state in HOSPITALS:
            hospital = db.scalar(select(Hospital).where(Hospital.name == name))
            if not hospital:
                hospital = Hospital(name=name, city=city, state=state); db.add(hospital); db.flush()
            hospitals.append(hospital)
        medicines = []
        for values in MEDICINES:
            medicine = db.scalar(select(Medicine).where(Medicine.name == values[0]))
            if not medicine:
                medicine = Medicine(name=values[0], generic_name=values[1], category=values[2], strength=values[3], dosage_form=values[4], unit=values[5]); db.add(medicine); db.flush()
            medicines.append(medicine)
        today = date.today()
        for hospital_index, hospital in enumerate(hospitals):
            for medicine_index, medicine in enumerate(medicines):
                for batch_index, expiry_offset in enumerate((365 + medicine_index * 7, 45 - hospital_index * 8)):
                    batch_number = f"DEMO-{hospital_index + 1:02d}-{medicine_index + 1:02d}-{batch_index + 1:02d}"
                    if not db.scalar(select(MedicineBatch).where(MedicineBatch.hospital_id == hospital.id, MedicineBatch.medicine_id == medicine.id, MedicineBatch.batch_number == batch_number)):
                        db.add(MedicineBatch(hospital_id=hospital.id, medicine_id=medicine.id, batch_number=batch_number, manufacturing_date=today - timedelta(days=120), expiry_date=today + timedelta(days=expiry_offset), available_quantity=max(3, 80 - medicine_index * 4 - hospital_index * 8)))
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
    print("Seeded 3 hospitals, 10 medicines, multiple batches, and admin@medibridge.demo / AdminDemo123!")

