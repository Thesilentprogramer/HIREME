from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

import aiosqlite

from backend.domain import Lead, Stage


class SqliteLeadStore:
    """SQLite adapter for LeadStore. Only module that owns SQL strings."""

    def __init__(self, db_path: Path | str) -> None:
        self._db_path = str(db_path)
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA foreign_keys = ON")

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    async def migrate(self, schema_path: Path) -> None:
        sql = schema_path.read_text(encoding="utf-8")
        assert self._conn is not None
        await self._conn.executescript(sql)
        await self._conn.commit()

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("LeadStore not connected")
        return self._conn

    async def exists_by_url(self, url: str) -> bool:
        cursor = await self.conn.execute(
            "SELECT 1 FROM leads WHERE source_url = ? LIMIT 1", (url,)
        )
        row = await cursor.fetchone()
        return row is not None

    async def insert(self, lead: Lead) -> str:
        await self.conn.execute(
            """
            INSERT INTO leads (
              id, company, role, source_platform, source_url, jd_raw, jd_summary,
              deadline, salary_range, location, remote, stage, fit_score,
              quality_score, hiring_manager_id, created_at, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lead.id,
                lead.company,
                lead.role,
                lead.source_platform,
                lead.source_url,
                lead.jd_raw,
                lead.jd_summary,
                lead.deadline.isoformat() if lead.deadline else None,
                lead.salary_range,
                lead.location,
                int(lead.remote),
                lead.stage.value if isinstance(lead.stage, Stage) else lead.stage,
                lead.fit_score,
                lead.quality_score,
                lead.hiring_manager_id,
                lead.created_at.isoformat() if lead.created_at else None,
                lead.last_updated.isoformat() if lead.last_updated else None,
            ),
        )
        await self.conn.commit()
        return lead.id

    async def list_all(self) -> list[Lead]:
        cursor = await self.conn.execute(
            "SELECT * FROM leads ORDER BY created_at DESC"
        )
        rows = await cursor.fetchall()
        return [self._row_to_lead(row) for row in rows]

    async def get(self, lead_id: str) -> Lead | None:
        cursor = await self.conn.execute(
            "SELECT * FROM leads WHERE id = ?", (lead_id,)
        )
        row = await cursor.fetchone()
        return self._row_to_lead(row) if row else None

    @staticmethod
    def _row_to_lead(row: aiosqlite.Row) -> Lead:
        def parse_date(value: str | None) -> date | None:
            if not value:
                return None
            return date.fromisoformat(value[:10])

        def parse_dt(value: str | None) -> datetime:
            if not value:
                return datetime.now(timezone.utc)
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return datetime.now(timezone.utc)

        return Lead(
            id=row["id"],
            company=row["company"],
            role=row["role"],
            source_platform=row["source_platform"] or "",
            source_url=row["source_url"] or "",
            jd_raw=row["jd_raw"] or "",
            jd_summary=row["jd_summary"],
            deadline=parse_date(row["deadline"]),
            salary_range=row["salary_range"],
            location=row["location"],
            remote=bool(row["remote"]),
            stage=Stage(row["stage"]) if row["stage"] else Stage.SAVED,
            fit_score=row["fit_score"],
            quality_score=row["quality_score"],
            hiring_manager_id=row["hiring_manager_id"],
            created_at=parse_dt(row["created_at"]),
            last_updated=parse_dt(row["last_updated"]),
        )


async def create_memory_store(schema_path: Path) -> SqliteLeadStore:
    """In-memory SQLite store for tests."""
    store = SqliteLeadStore(":memory:")
    await store.connect()
    await store.migrate(schema_path)
    return store
