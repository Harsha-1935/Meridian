"""Offline, idempotent v2 -> v3 data migration. Run with server stopped."""

import secrets, time
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend import db
from backend.schema import Job


def migrate():
    count = 0
    with Session(db.engine) as s, s.begin():
        for record in s.scalars(
            select(db.Record)
            .where(
                db.Record.kind == "run",
                (db.Record.expiry == 0) | (db.Record.expiry > time.time()),
            )
            .with_for_update()
        ):
            j = record.payload
            if not record.owner.startswith("usr_") or j.get("Opening"):
                continue
            key = secrets.token_hex(16)
            payload = Job.model_validate(
                {k: j[k] for k in Job.model_fields if k in j}
            ).model_dump()
            payload.update(
                Weights=j["Weights"],
                Department="",
                Status="Closed",
                created=record.created,
                version=3,
            )
            s.add(
                db.Record(
                    id=key,
                    owner=record.owner,
                    kind="opening",
                    created=record.created,
                    expiry=record.expiry,
                    payload=payload,
                )
            )
            record.payload = {**j, "Opening": key}
            count += 1
    return count


if __name__ == "__main__":
    print("Linked screenings:", migrate())
