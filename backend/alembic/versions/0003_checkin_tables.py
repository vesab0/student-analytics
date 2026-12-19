"""class check-in tables

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('import_runs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('label', sa.String(length=200), nullable=False),
    sa.Column('is_test', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('status', sa.String(length=10), server_default='running', nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('rows_read', sa.Integer(), server_default='0', nullable=False),
    sa.Column('rows_saved', sa.Integer(), server_default='0', nullable=False),
    sa.Column('rows_rejected', sa.Integer(), server_default='0', nullable=False),
    sa.Column('answers_saved', sa.Integer(), server_default='0', nullable=False),
    sa.Column('issues', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=False),
    sa.CheckConstraint("status IN ('running','done','failed')", name='ck_import_runs_status'),
    sa.CheckConstraint('rows_read >= 0 AND rows_saved >= 0 AND rows_rejected >= 0 AND answers_saved >= 0', name='ck_import_runs_counts'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('pisa_students',
    sa.Column('student_id', sa.String(length=20), nullable=False),
    sa.Column('school_id', sa.String(length=20), nullable=True),
    sa.Column('country', sa.String(length=3), nullable=False),
    sa.Column('gender', sa.SmallInteger(), nullable=True),
    sa.Column('weight', sa.Float(), nullable=False),
    sa.Column('pv1_math', sa.Float(), nullable=True),
    sa.Column('pv2_math', sa.Float(), nullable=True),
    sa.Column('pv3_math', sa.Float(), nullable=True),
    sa.Column('pv4_math', sa.Float(), nullable=True),
    sa.Column('pv5_math', sa.Float(), nullable=True),
    sa.Column('pv6_math', sa.Float(), nullable=True),
    sa.Column('pv7_math', sa.Float(), nullable=True),
    sa.Column('pv8_math', sa.Float(), nullable=True),
    sa.Column('pv9_math', sa.Float(), nullable=True),
    sa.Column('pv10_math', sa.Float(), nullable=True),
    sa.CheckConstraint('weight > 0', name='ck_pisa_students_weight'),
    sa.PrimaryKeyConstraint('student_id')
    )
    op.create_table('questions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('pisa_code', sa.String(length=20), nullable=False),
    sa.Column('topic', sa.String(length=50), nullable=False),
    sa.Column('text', sa.String(length=500), nullable=False),
    sa.Column('measure', sa.String(length=200), nullable=False),
    sa.Column('worse_when', sa.String(length=4), nullable=True),
    sa.Column('in_template', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('active', sa.Boolean(), server_default='true', nullable=False),
    sa.CheckConstraint("worse_when IN ('high','low')", name='ck_questions_worse_when'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('pisa_code')
    )
    op.create_table('classes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('teacher_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('grade', sa.SmallInteger(), nullable=True),
    sa.Column('size', sa.SmallInteger(), nullable=False),
    sa.CheckConstraint('grade BETWEEN 1 AND 12', name='ck_classes_grade'),
    sa.CheckConstraint('size > 0', name='ck_classes_size'),
    sa.ForeignKeyConstraint(['teacher_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('teacher_id', 'name', name='uq_classes_teacher_name')
    )
    op.create_table('question_options',
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.SmallInteger(), autoincrement=False, nullable=False),
    sa.Column('label', sa.String(length=200), nullable=False),
    sa.Column('position', sa.SmallInteger(), nullable=False),
    sa.Column('counted', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('question_id', 'code'),
    sa.UniqueConstraint('question_id', 'position', name='uq_question_options_position')
    )
    op.create_table('rejected_rows',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('import_run_id', sa.Integer(), nullable=False),
    sa.Column('row_number', sa.Integer(), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.ForeignKeyConstraint(['import_run_id'], ['import_runs.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_rejected_rows_import_run_id'), 'rejected_rows', ['import_run_id'], unique=False)
    op.create_table('benchmarks',
    sa.Column('import_run_id', sa.Integer(), nullable=False),
    sa.Column('population', sa.String(length=10), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('option_code', sa.SmallInteger(), nullable=False),
    sa.Column('share', sa.Float(), nullable=False),
    sa.Column('answers', sa.Integer(), nullable=False),
    sa.CheckConstraint("population IN ('world','kosovo')", name='ck_benchmarks_population'),
    sa.CheckConstraint('answers >= 0', name='ck_benchmarks_answers'),
    sa.CheckConstraint('share BETWEEN 0 AND 100', name='ck_benchmarks_share'),
    sa.ForeignKeyConstraint(['import_run_id'], ['import_runs.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['question_id', 'option_code'], ['question_options.question_id', 'question_options.code'], ),
    sa.PrimaryKeyConstraint('import_run_id', 'population', 'question_id', 'option_code')
    )
    op.create_table('checkins',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('class_id', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('status', sa.String(length=10), server_default='draft', nullable=False),
    sa.Column('public_token', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('opened_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(status = 'draft') = (opened_at IS NULL) AND (status = 'closed') = (closed_at IS NOT NULL)", name='ck_checkins_dates'),
    sa.CheckConstraint("status IN ('draft','open','closed')", name='ck_checkins_status'),
    sa.ForeignKeyConstraint(['class_id'], ['classes.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('public_token')
    )
    op.create_index(op.f('ix_checkins_class_id'), 'checkins', ['class_id'], unique=False)
    op.create_table('help_requests',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('class_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('topic', sa.String(length=50), nullable=False),
    sa.Column('message', sa.String(length=500), nullable=True),
    sa.Column('requested_on', sa.Date(), server_default=sa.text('CURRENT_DATE'), nullable=False),
    sa.Column('status', sa.String(length=10), server_default='new', nullable=False),
    sa.CheckConstraint("status IN ('new','talked','done')", name='ck_help_requests_status'),
    sa.ForeignKeyConstraint(['class_id'], ['classes.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_help_requests_class_id'), 'help_requests', ['class_id'], unique=False)
    op.create_table('pisa_answers',
    sa.Column('student_id', sa.String(length=20), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('option_code', sa.SmallInteger(), nullable=False),
    sa.Column('weight', sa.Float(), nullable=False),
    sa.CheckConstraint('weight > 0', name='ck_pisa_answers_weight'),
    sa.ForeignKeyConstraint(['question_id', 'option_code'], ['question_options.question_id', 'question_options.code'], ),
    sa.ForeignKeyConstraint(['student_id'], ['pisa_students.student_id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('student_id', 'question_id')
    )
    op.create_table('action_plans',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('checkin_id', sa.Integer(), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=True),
    sa.Column('text', sa.String(length=1000), nullable=False),
    sa.Column('goal', sa.SmallInteger(), nullable=True),
    sa.Column('due_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=10), server_default='open', nullable=False),
    sa.CheckConstraint("status IN ('open','done')", name='ck_action_plans_status'),
    sa.CheckConstraint('goal BETWEEN 0 AND 100', name='ck_action_plans_goal'),
    sa.ForeignKeyConstraint(['checkin_id'], ['checkins.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_action_plans_checkin_id'), 'action_plans', ['checkin_id'], unique=False)
    op.create_table('checkin_questions',
    sa.Column('checkin_id', sa.Integer(), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('position', sa.SmallInteger(), nullable=False),
    sa.ForeignKeyConstraint(['checkin_id'], ['checkins.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ),
    sa.PrimaryKeyConstraint('checkin_id', 'question_id'),
    sa.UniqueConstraint('checkin_id', 'position', name='uq_checkin_questions_position')
    )
    op.create_table('checkin_totals',
    sa.Column('checkin_id', sa.Integer(), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('option_code', sa.SmallInteger(), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('count', sa.Integer(), nullable=False),
    sa.CheckConstraint("source IN ('live','replay','sample')", name='ck_checkin_totals_source'),
    sa.CheckConstraint('count >= 0', name='ck_checkin_totals_count'),
    sa.ForeignKeyConstraint(['checkin_id'], ['checkins.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['question_id', 'option_code'], ['question_options.question_id', 'question_options.code'], ),
    sa.PrimaryKeyConstraint('checkin_id', 'question_id', 'option_code', 'source')
    )
    op.create_table('follow_ups',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('checkin_id', sa.Integer(), nullable=False),
    sa.Column('focus', sa.String(length=10), nullable=False),
    sa.Column('public_token', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=10), server_default='open', nullable=False),
    sa.CheckConstraint("focus IN ('skipping','lateness','phones')", name='ck_follow_ups_focus'),
    sa.CheckConstraint("status IN ('open','closed')", name='ck_follow_ups_status'),
    sa.ForeignKeyConstraint(['checkin_id'], ['checkins.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('checkin_id', 'focus', name='uq_follow_ups_checkin_focus'),
    sa.UniqueConstraint('public_token')
    )
    op.create_table('submissions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('checkin_id', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("source IN ('live','replay','sample')", name='ck_submissions_source'),
    sa.ForeignKeyConstraint(['checkin_id'], ['checkins.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_submissions_checkin_id'), 'submissions', ['checkin_id'], unique=False)
    op.create_table('follow_up_answers',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('follow_up_id', sa.Integer(), nullable=False),
    sa.Column('option', sa.SmallInteger(), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.CheckConstraint("source IN ('live','sample')", name='ck_follow_up_answers_source'),
    sa.CheckConstraint('option >= 0', name='ck_follow_up_answers_option'),
    sa.ForeignKeyConstraint(['follow_up_id'], ['follow_ups.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_follow_up_answers_follow_up_id'), 'follow_up_answers', ['follow_up_id'], unique=False)
    op.create_table('submission_answers',
    sa.Column('submission_id', sa.Uuid(), nullable=False),
    sa.Column('question_id', sa.Integer(), nullable=False),
    sa.Column('option_code', sa.SmallInteger(), nullable=False),
    sa.ForeignKeyConstraint(['question_id', 'option_code'], ['question_options.question_id', 'question_options.code'], ),
    sa.ForeignKeyConstraint(['submission_id'], ['submissions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('submission_id', 'question_id')
    )


def downgrade() -> None:
    op.drop_table('submission_answers')
    op.drop_index(op.f('ix_follow_up_answers_follow_up_id'), table_name='follow_up_answers')
    op.drop_table('follow_up_answers')
    op.drop_index(op.f('ix_submissions_checkin_id'), table_name='submissions')
    op.drop_table('submissions')
    op.drop_table('follow_ups')
    op.drop_table('checkin_totals')
    op.drop_table('checkin_questions')
    op.drop_index(op.f('ix_action_plans_checkin_id'), table_name='action_plans')
    op.drop_table('action_plans')
    op.drop_table('pisa_answers')
    op.drop_index(op.f('ix_help_requests_class_id'), table_name='help_requests')
    op.drop_table('help_requests')
    op.drop_index(op.f('ix_checkins_class_id'), table_name='checkins')
    op.drop_table('checkins')
    op.drop_table('benchmarks')
    op.drop_index(op.f('ix_rejected_rows_import_run_id'), table_name='rejected_rows')
    op.drop_table('rejected_rows')
    op.drop_table('question_options')
    op.drop_table('classes')
    op.drop_table('questions')
    op.drop_table('pisa_students')
    op.drop_table('import_runs')
