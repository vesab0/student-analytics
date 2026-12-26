from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def option_fk(ondelete: str | None = None) -> ForeignKeyConstraint:
    """An answer must be one of the allowed options of its own question."""
    return ForeignKeyConstraint(
        ["question_id", "option_code"],
        ["question_options.question_id", "question_options.code"],
        ondelete=ondelete,
    )


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (CheckConstraint("worse_when IN ('high','low')", name="ck_questions_worse_when"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pisa_code: Mapped[str] = mapped_column(String(20), unique=True)
    topic: Mapped[str] = mapped_column(String(50))
    text: Mapped[str] = mapped_column(String(500))
    # What the share of the counted options means, e.g. "Skipped at least one class"
    measure: Mapped[str] = mapped_column(String(200))
    # Which direction of that share is bad news. NULL means neither (homework, AI use)
    worse_when: Mapped[str | None] = mapped_column(String(4))
    in_template: Mapped[bool] = mapped_column(default=False, server_default="false")
    active: Mapped[bool] = mapped_column(default=True, server_default="true")

    options: Mapped[list["QuestionOption"]] = relationship(
        order_by="QuestionOption.position", cascade="all, delete-orphan", lazy="selectin"
    )


class QuestionOption(Base):
    __tablename__ = "question_options"
    __table_args__ = (UniqueConstraint("question_id", "position", name="uq_question_options_position"),)

    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True)
    code: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    label: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(SmallInteger)
    # Whether this option counts towards the question's measure
    counted: Mapped[bool]
