from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

OLD_OPTIONS = {
    "skipping": [
        "Help to catch up, because I’m behind",
        "Lessons that feel more useful or interesting",
        "An easier way to get to school",
        "Fewer problems with other students",
        "Support with something at home",
        "Something else",
        "I don’t skip classes",
    ],
    "lateness": [
        "Better transport to school",
        "More time between lessons",
        "Help with my sleep or morning routine",
        "Support with something at home",
        "Something else",
        "I’m not late",
    ],
    "phones": [
        "One clear rule that everyone follows",
        "A place to put phones during lessons",
        "Lessons with more for us to do",
        "A way for my family to reach me if needed",
        "Something else",
        "My phone doesn’t distract me",
    ],
}


def upgrade() -> None:
    op.add_column('follow_up_answers', sa.Column('text', sa.String(length=500), nullable=True))
    fill = sa.text(
        'UPDATE follow_up_answers a SET text = :label FROM follow_ups f '
        'WHERE a.follow_up_id = f.id AND f.focus = :focus AND a.option = :option'
    )
    for focus, labels in OLD_OPTIONS.items():
        for option, label in enumerate(labels):
            op.execute(fill.bindparams(label=label, focus=focus, option=option))
    op.alter_column('follow_up_answers', 'text', nullable=False)
    op.drop_constraint('ck_follow_up_answers_option', 'follow_up_answers')
    op.drop_column('follow_up_answers', 'option')
    op.create_check_constraint('ck_follow_up_answers_text', 'follow_up_answers', "text <> ''")


def downgrade() -> None:
    # Written answers cannot be turned back into options.
    op.execute('DELETE FROM follow_up_answers')
    op.drop_constraint('ck_follow_up_answers_text', 'follow_up_answers')
    op.drop_column('follow_up_answers', 'text')
    op.add_column('follow_up_answers', sa.Column('option', sa.SmallInteger(), nullable=False))
    op.create_check_constraint('ck_follow_up_answers_option', 'follow_up_answers', 'option >= 0')
