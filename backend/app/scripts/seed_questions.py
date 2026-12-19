"""Add missing questions to the bank. Existing ones stay untouched, so admin edits survive a restart."""
import asyncio
import json
from pathlib import Path

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.question import Question, QuestionOption

QUESTIONS = Path(__file__).with_name("questions.json")


async def main() -> None:
    bank = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    async with SessionLocal() as db:
        existing = set((await db.execute(select(Question.pisa_code))).scalars())
        missing = [q for q in bank if q["pisa_code"] not in existing]
        for q in missing:
            options = [QuestionOption(position=i, **o) for i, o in enumerate(q["options"], start=1)]
            db.add(Question(**{**q, "options": options}))
        await db.commit()
    print(f"Question bank: {len(missing)} added, {len(existing)} already there")


if __name__ == "__main__":
    asyncio.run(main())
