"""replace the lecturer and student roles with teacher

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_users_role", "users")
    # Students no longer have accounts. Registration now creates teachers, so old accounts become teachers too
    op.execute("UPDATE users SET role = 'teacher' WHERE role IN ('lecturer', 'student')")
    op.create_check_constraint("ck_users_role", "users", "role IN ('admin','teacher')")
    op.alter_column("users", "role", server_default="teacher")


def downgrade() -> None:
    op.drop_constraint("ck_users_role", "users")
    op.execute("UPDATE users SET role = 'lecturer' WHERE role = 'teacher'")
    op.create_check_constraint("ck_users_role", "users", "role IN ('admin','lecturer','student')")
    op.alter_column("users", "role", server_default="student")
