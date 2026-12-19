from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.question import option_fk


class ImportRun(Base):
    __tablename__ = "import_runs"
    __table_args__ = (
        CheckConstraint("status IN ('running','done','failed')", name="ck_import_runs_status"),
        CheckConstraint(
            "rows_read >= 0 AND rows_saved >= 0 AND rows_rejected >= 0 AND answers_saved >= 0",
            name="ck_import_runs_counts",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(200))
    is_test: Mapped[bool] = mapped_column(default=False, server_default="false")
    status: Mapped[str] = mapped_column(String(10), default="running", server_default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rows_read: Mapped[int] = mapped_column(default=0, server_default="0")
    rows_saved: Mapped[int] = mapped_column(default=0, server_default="0")
    rows_rejected: Mapped[int] = mapped_column(default=0, server_default="0")
    answers_saved: Mapped[int] = mapped_column(default=0, server_default="0")
    # Quality findings: [{"problem": ..., "count": ..., "handling": ...}]
    issues: Mapped[list[dict]] = mapped_column(JSONB, default=list, server_default="[]")


class RejectedRow(Base):
    __tablename__ = "rejected_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    import_run_id: Mapped[int] = mapped_column(ForeignKey("import_runs.id", ondelete="CASCADE"), index=True)
    row_number: Mapped[int]
    reason: Mapped[str] = mapped_column(String(300))


class Benchmark(Base):
    """Weighted share of each answer, written by Spark. Repeats what pisa_answers holds, for speed."""

    __tablename__ = "benchmarks"
    __table_args__ = (
        option_fk(),
        CheckConstraint("population IN ('world','kosovo')", name="ck_benchmarks_population"),
        CheckConstraint("share BETWEEN 0 AND 100", name="ck_benchmarks_share"),
        CheckConstraint("answers >= 0", name="ck_benchmarks_answers"),
    )

    import_run_id: Mapped[int] = mapped_column(ForeignKey("import_runs.id", ondelete="CASCADE"), primary_key=True)
    population: Mapped[str] = mapped_column(String(10), primary_key=True)
    question_id: Mapped[int] = mapped_column(primary_key=True)
    option_code: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    share: Mapped[float]
    answers: Mapped[int]


class PisaStudent(Base):
    __tablename__ = "pisa_students"
    __table_args__ = (CheckConstraint("weight > 0", name="ck_pisa_students_weight"),)

    # PISA IDs are text in the source file. Comparing them with numbers matches nothing
    student_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    school_id: Mapped[str | None] = mapped_column(String(20))
    country: Mapped[str] = mapped_column(String(3))
    gender: Mapped[int | None] = mapped_column(SmallInteger)
    weight: Mapped[float]
    # Ten estimates of one score. Calculate with each, then average the results
    pv1_math: Mapped[float | None]
    pv2_math: Mapped[float | None]
    pv3_math: Mapped[float | None]
    pv4_math: Mapped[float | None]
    pv5_math: Mapped[float | None]
    pv6_math: Mapped[float | None]
    pv7_math: Mapped[float | None]
    pv8_math: Mapped[float | None]
    pv9_math: Mapped[float | None]
    pv10_math: Mapped[float | None]


class PisaAnswer(Base):
    """One row per student and question. No index on question_id yet: the performance test adds it."""

    __tablename__ = "pisa_answers"
    __table_args__ = (option_fk(), CheckConstraint("weight > 0", name="ck_pisa_answers_weight"))

    student_id: Mapped[str] = mapped_column(
        ForeignKey("pisa_students.student_id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[int] = mapped_column(primary_key=True)
    option_code: Mapped[int] = mapped_column(SmallInteger)
    weight: Mapped[float]
