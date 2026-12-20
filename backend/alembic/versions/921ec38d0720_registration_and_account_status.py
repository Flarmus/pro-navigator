"""registration and account status

Revision ID: 921ec38d0720
Revises: 8751f766b046
Create Date: 2026-12-20 18:03:42.538272

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "921ec38d0720"
down_revision: str | Sequence[str] | None = "8751f766b046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    status = postgresql.ENUM("active", "pending", "rejected", name="account_status")
    status.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "users",
        sa.Column(
            "status",
            postgresql.ENUM(name="account_status", create_type=False),
            server_default="active",
            nullable=False,
        ),
    )
    op.add_column("users", sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "guardian_consent", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "application",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column("users", sa.Column("class_code", sa.String(length=16), nullable=True))
    op.create_unique_constraint(op.f("uq_users_class_code"), "users", ["class_code"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("uq_users_class_code"), "users", type_="unique")
    op.drop_column("users", "class_code")
    op.drop_column("users", "application")
    op.drop_column("users", "guardian_consent")
    op.drop_column("users", "consent_at")
    op.drop_column("users", "status")
    postgresql.ENUM(name="account_status").drop(op.get_bind(), checkfirst=True)
