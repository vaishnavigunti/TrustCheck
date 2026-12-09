"""Add the email verification type.

Revision ID: 5c3d7e8f9a01
Revises: 4b2c6d7e8f90
"""

import sqlalchemy as sa
from alembic import op

revision = "5c3d7e8f9a01"
down_revision = "4b2c6d7e8f90"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_context().dialect.name == "postgresql":
        op.execute("ALTER TYPE verificationtype ADD VALUE IF NOT EXISTS 'EMAIL'")


def downgrade() -> None:
    if op.get_context().dialect.name != "postgresql":
        return

    connection = op.get_bind()
    op.execute("LOCK TABLE verifications IN ACCESS EXCLUSIVE MODE")
    if connection.execute(sa.text("SELECT 1 FROM verifications WHERE verification_type = 'EMAIL' LIMIT 1")).first():
        raise RuntimeError("Email verifications exist. A downgrade would make those records unreadable.")

    op.execute("ALTER TYPE verificationtype RENAME TO verificationtype_with_email")
    op.execute("CREATE TYPE verificationtype AS ENUM ('COMPANY', 'RECRUITER', 'OFFER_LETTER', 'WEBSITE')")
    op.execute(
        "ALTER TABLE verifications ALTER COLUMN verification_type "
        "TYPE verificationtype USING verification_type::text::verificationtype"
    )
    op.execute("DROP TYPE verificationtype_with_email")
