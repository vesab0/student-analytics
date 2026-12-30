from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

WORDING = {
    "skipping": (
        "Many of us skipped classes lately. What would help you most to come to every class?",
        [
            "The lessons are boring",
            "I’m behind and need help to catch up",
            "Getting to school is hard",
            "Problems with other students",
            "Something at home",
            "I don’t skip classes",
        ],
    ),
    "lateness": (
        "Many of us arrived late recently. What would help you most to be on time?",
        [
            "Transport is bad",
            "I don’t sleep enough",
            "Not enough time between lessons",
            "Something at home",
            "I don’t feel like coming",
            "I’m not late",
        ],
    ),
    "phones": (
        "Phones interrupt many of our lessons. What would help you most to leave yours alone in class?",
        [
            "The lesson is boring",
            "We need one clear rule for everyone",
            "A place to put phones during lessons",
            "Give us more to do",
            "My family needs to reach me",
            "My phone doesn’t distract me",
        ],
    ),
}


def upgrade() -> None:
    op.add_column('follow_ups', sa.Column('ask', sa.String(length=300), nullable=True))
    op.add_column('follow_ups', sa.Column('suggestions', sa.JSON(), nullable=True))
    table = sa.table('follow_ups', sa.column('focus', sa.String), sa.column('ask', sa.String), sa.column('suggestions', sa.JSON))
    for focus, (ask, suggestions) in WORDING.items():
        op.execute(table.update().where(table.c.focus == focus).values(ask=ask, suggestions=suggestions))
    op.alter_column('follow_ups', 'ask', nullable=False)
    op.alter_column('follow_ups', 'suggestions', nullable=False)
    # A question the teacher wrote has no topic.
    op.alter_column('follow_ups', 'focus', existing_type=sa.String(length=10), nullable=True)


def downgrade() -> None:
    op.execute('DELETE FROM follow_ups WHERE focus IS NULL')
    op.alter_column('follow_ups', 'focus', existing_type=sa.String(length=10), nullable=False)
    op.drop_column('follow_ups', 'suggestions')
    op.drop_column('follow_ups', 'ask')
