"""add Phase 2 hospital inventory tables

Revision ID: 20261213_0001
Revises: 20261214_0000
"""
from alembic import op
import sqlalchemy as sa

revision = "20261213_0001"
down_revision = "20261214_0000"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("medicine_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("medicine_id", sa.Integer(), sa.ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_number", sa.String(length=80), nullable=False),
        sa.Column("manufacturing_date", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("available_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("hospital_id", "medicine_id", "batch_number", name="uq_batch_hospital_medicine"),
    )
    op.create_index("ix_medicine_batches_hospital_id", "medicine_batches", ["hospital_id"])
    op.create_index("ix_medicine_batches_medicine_id", "medicine_batches", ["medicine_id"])
    op.create_index("ix_medicine_batches_batch_number", "medicine_batches", ["batch_number"])
    op.create_index("ix_medicine_batches_expiry_date", "medicine_batches", ["expiry_date"])
    op.create_table("inventory_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("medicine_id", sa.Integer(), sa.ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("medicine_batches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("transaction_type", sa.Enum("STOCK_IN", "STOCK_OUT", "ADJUSTMENT", name="transactiontype"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("notes", sa.String(length=500)),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_inventory_transactions_hospital_id", "inventory_transactions", ["hospital_id"])
    op.create_index("ix_inventory_transactions_medicine_id", "inventory_transactions", ["medicine_id"])
    op.create_index("ix_inventory_transactions_batch_id", "inventory_transactions", ["batch_id"])
    op.create_index("ix_inventory_transactions_transaction_type", "inventory_transactions", ["transaction_type"])
    op.create_index("ix_inventory_transactions_created_at", "inventory_transactions", ["created_at"])
    op.create_table("daily_consumption",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("medicine_id", sa.Integer(), sa.ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("consumption_date", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("hospital_id", "medicine_id", "consumption_date", name="uq_daily_consumption"),
    )
    op.create_index("ix_daily_consumption_hospital_id", "daily_consumption", ["hospital_id"])
    op.create_index("ix_daily_consumption_medicine_id", "daily_consumption", ["medicine_id"])
    op.create_index("ix_daily_consumption_consumption_date", "daily_consumption", ["consumption_date"])


def downgrade() -> None:
    op.drop_table("daily_consumption")
    op.drop_table("inventory_transactions")
    op.drop_table("medicine_batches")
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="transactiontype").drop(bind, checkfirst=True)
