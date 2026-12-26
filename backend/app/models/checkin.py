import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.question import option_fk


class Classroom(Base):
    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("teacher_id", "name", name="uq_classes_teacher_name"),
        CheckConstraint("size > 0", name="ck_classes_size"),
        CheckConstraint("grade BETWEEN 1 AND 12", name="ck_classes_grade"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    grade: Mapped[int | None] = mapped_column(SmallInteger)
    size: Mapped[int] = mapped_column(SmallInteger)


class Checkin(Base):
    __tablename__ = "checkins"
    __table_args__ = (
        CheckConstraint("status IN ('draft','open','closed')", name="ck_checkins_status"),
        CheckConstraint(
            "(status = 'draft') = (opened_at IS NULL) AND (status = 'closed') = (closed_at IS NOT NULL)",
            name="ck_checkins_dates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(10), default="draft", server_default="draft")
    public_token: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CheckinQuestion(Base):
    __tablename__ = "checkin_questions"
    __table_args__ = (UniqueConstraint("checkin_id", "position", name="uq_checkin_questions_position"),)

    checkin_id: Mapped[int] = mapped_column(ForeignKey("checkins.id", ondelete="CASCADE"), primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"), primary_key=True)
    position: Mapped[int] = mapped_column(SmallInteger)


class Submission(Base):
    """One anonymous student's answers. The ID comes from the browser, so a repeat is recognised."""

    __tablename__ = "submissions"
    __table_args__ = (CheckConstraint("source IN ('live','replay','sample')", name="ck_submissions_source"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    checkin_id: Mapped[int] = mapped_column(ForeignKey("checkins.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(10))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SubmissionAnswer(Base):
    __tablename__ = "submission_answers"
    __table_args__ = (option_fk(),)

    submission_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[int] = mapped_column(primary_key=True)
    option_code: Mapped[int] = mapped_column(SmallInteger)


class RejectedSubmission(Base):
    """Answers the consumer refused, and why. Unique so a redelivered message is listed once."""

    __tablename__ = "rejected_submissions"
    __table_args__ = (UniqueConstraint("submission_id", "received_at", name="uq_rejected_submissions_message"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    checkin_id: Mapped[int | None] = mapped_column(ForeignKey("checkins.id", ondelete="CASCADE"), index=True)
    submission_id: Mapped[uuid.UUID | None]
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(String(300))
    rejected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CheckinTotal(Base):
    """Live totals, updated by the consumer. Repeats what submission_answers holds, for speed."""

    __tablename__ = "checkin_totals"
    __table_args__ = (
        option_fk(),
        CheckConstraint("source IN ('live','replay','sample')", name="ck_checkin_totals_source"),
        CheckConstraint("count >= 0", name="ck_checkin_totals_count"),
    )

    checkin_id: Mapped[int] = mapped_column(ForeignKey("checkins.id", ondelete="CASCADE"), primary_key=True)
    question_id: Mapped[int] = mapped_column(primary_key=True)
    option_code: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    source: Mapped[str] = mapped_column(String(10), primary_key=True)
    count: Mapped[int]


class ActionPlan(Base):
    __tablename__ = "action_plans"
    __table_args__ = (
        CheckConstraint("goal BETWEEN 0 AND 100", name="ck_action_plans_goal"),
        CheckConstraint("status IN ('open','done')", name="ck_action_plans_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    checkin_id: Mapped[int] = mapped_column(ForeignKey("checkins.id", ondelete="CASCADE"), index=True)
    question_id: Mapped[int | None] = mapped_column(ForeignKey("questions.id"))
    text: Mapped[str] = mapped_column(String(1000))
    goal: Mapped[int | None] = mapped_column(SmallInteger)
    due_date: Mapped[date]
    status: Mapped[str] = mapped_column(String(10), default="open", server_default="open")


class FollowUp(Base):
    __tablename__ = "follow_ups"
    __table_args__ = (
        UniqueConstraint("checkin_id", "focus", name="uq_follow_ups_checkin_focus"),
        CheckConstraint("focus IN ('skipping','lateness','phones')", name="ck_follow_ups_focus"),
        CheckConstraint("status IN ('open','closed')", name="ck_follow_ups_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    checkin_id: Mapped[int] = mapped_column(ForeignKey("checkins.id", ondelete="CASCADE"))
    focus: Mapped[str] = mapped_column(String(10))
    public_token: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="open", server_default="open")


class FollowUpAnswer(Base):
    __tablename__ = "follow_up_answers"
    __table_args__ = (
        CheckConstraint("option >= 0", name="ck_follow_up_answers_option"),
        CheckConstraint("source IN ('live','sample')", name="ck_follow_up_answers_source"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    follow_up_id: Mapped[int] = mapped_column(ForeignKey("follow_ups.id", ondelete="CASCADE"), index=True)
    option: Mapped[int] = mapped_column(SmallInteger)
    source: Mapped[str] = mapped_column(String(10))


class HelpRequest(Base):
    """Never linked to a submission. The ID is random because a counter would reveal the order."""

    __tablename__ = "help_requests"
    __table_args__ = (CheckConstraint("status IN ('new','talked','done')", name="ck_help_requests_status"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    class_id: Mapped[int] = mapped_column(ForeignKey("classes.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    topic: Mapped[str] = mapped_column(String(50))
    message: Mapped[str | None] = mapped_column(String(500))
    requested_on: Mapped[date] = mapped_column(server_default=func.current_date())
    status: Mapped[str] = mapped_column(String(10), default="new", server_default="new")
