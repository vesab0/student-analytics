from alembic import op
import sqlalchemy as sa

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('import_runs', sa.Column('source', sa.String(length=100), nullable=True))
    op.add_column('import_runs', sa.Column('error', sa.String(length=500), nullable=True))
    op.drop_constraint('ck_import_runs_status', 'import_runs')
    op.create_check_constraint('ck_import_runs_status', 'import_runs', "status IN ('queued','running','done','failed')")


def downgrade() -> None:
    op.execute("UPDATE import_runs SET status = 'failed' WHERE status = 'queued'")
    op.drop_constraint('ck_import_runs_status', 'import_runs')
    op.create_check_constraint('ck_import_runs_status', 'import_runs', "status IN ('running','done','failed')")
    op.drop_column('import_runs', 'error')
    op.drop_column('import_runs', 'source')
