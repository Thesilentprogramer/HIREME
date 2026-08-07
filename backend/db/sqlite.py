from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite

from backend.domain import Company, HiringManager, Lead, Stage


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
        await self._migrate_columns()
        await self._conn.commit()

    async def _migrate_columns(self) -> None:
        """Add columns for existing DBs without dropping data."""
        cursor = await self.conn.execute("PRAGMA table_info(leads)")
        cols = {row[1] for row in await cursor.fetchall()}
        additions = {
            "apply_url": "TEXT",
            "match_score": "REAL",
            "tailored_resume_tex": "TEXT",
            "tailored_resume_pdf": "TEXT",
            "cover_note": "TEXT",
            "applied_at": "TIMESTAMP",
            "application_receipt_json": "TEXT",
            "tailor_draft_json": "TEXT",
        }
        for name, col_type in additions.items():
            if name not in cols:
                await self.conn.execute(f"ALTER TABLE leads ADD COLUMN {name} {col_type}")

        cursor = await self.conn.execute("PRAGMA table_info(email_matches)")
        email_cols = {row[1] for row in await cursor.fetchall()}
        email_additions = {
            "gmail_message_id": "TEXT",
            "subject": "TEXT",
            "snippet": "TEXT",
            "confidence": "REAL",
            "requires_review": "BOOLEAN DEFAULT 0",
        }
        for name, col_type in email_additions.items():
            if name not in email_cols:
                await self.conn.execute(
                    f"ALTER TABLE email_matches ADD COLUMN {name} {col_type}"
                )

        # After columns exist (fresh or migrated)
        await self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_email_matches_message ON email_matches(gmail_message_id)"
        )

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
              id, company, role, source_platform, source_url, apply_url, jd_raw, jd_summary,
              deadline, salary_range, location, remote, stage, fit_score,
              quality_score, match_score, hiring_manager_id, tailored_resume_tex,
              tailored_resume_pdf, cover_note, applied_at, application_receipt_json,
              tailor_draft_json, created_at, last_updated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                lead.id,
                lead.company,
                lead.role,
                lead.source_platform,
                lead.source_url,
                lead.apply_url,
                lead.jd_raw,
                lead.jd_summary,
                lead.deadline.isoformat() if lead.deadline else None,
                lead.salary_range,
                lead.location,
                int(lead.remote),
                lead.stage.value if isinstance(lead.stage, Stage) else lead.stage,
                lead.fit_score,
                lead.quality_score,
                lead.match_score,
                lead.hiring_manager_id,
                lead.tailored_resume_tex,
                lead.tailored_resume_pdf,
                lead.cover_note,
                lead.applied_at.isoformat() if lead.applied_at else None,
                json.dumps(lead.application_receipt) if lead.application_receipt else None,
                json.dumps(lead.tailor_draft) if lead.tailor_draft else None,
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

    async def update_stage(self, lead_id: str, stage: Stage) -> Lead | None:
        now = datetime.now(timezone.utc).isoformat()
        await self.conn.execute(
            "UPDATE leads SET stage = ?, last_updated = ? WHERE id = ?",
            (stage.value, now, lead_id),
        )
        await self.conn.commit()
        return await self.get(lead_id)

    async def record_application(
        self, lead_id: str, receipt: dict[str, Any]
    ) -> Lead | None:
        now = datetime.now(timezone.utc)
        await self.conn.execute(
            """
            UPDATE leads SET
              stage = ?, applied_at = ?, application_receipt_json = ?, last_updated = ?
            WHERE id = ?
            """,
            (
                Stage.APPLIED.value,
                now.isoformat(),
                json.dumps(receipt),
                now.isoformat(),
                lead_id,
            ),
        )
        await self.conn.commit()
        return await self.get(lead_id)

    async def update_hiring_manager_id(self, lead_id: str, hm_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        await self.conn.execute(
            "UPDATE leads SET hiring_manager_id = ?, last_updated = ? WHERE id = ?",
            (hm_id, now, lead_id),
        )
        await self.conn.commit()

    async def update_jd_summary(self, lead_id: str, jd_summary: str) -> Lead | None:
        now = datetime.now(timezone.utc).isoformat()
        await self.conn.execute(
            "UPDATE leads SET jd_summary = ?, last_updated = ? WHERE id = ?",
            (jd_summary, now, lead_id),
        )
        await self.conn.commit()
        return await self.get(lead_id)

    async def update_lead_fields(self, lead_id: str, **fields: Any) -> Lead | None:
        allowed = {
            "apply_url",
            "jd_raw",
            "jd_summary",
            "match_score",
            "fit_score",
            "tailored_resume_tex",
            "tailored_resume_pdf",
            "cover_note",
            "tailor_draft_json",
            "stage",
        }
        updates: dict[str, Any] = {}
        for k, v in fields.items():
            if k not in allowed:
                continue
            if k == "tailor_draft_json":
                updates[k] = json.dumps(v) if isinstance(v, dict) else None
            elif v is not None:
                updates[k] = v
        if not updates:
            return await self.get(lead_id)
        now = datetime.now(timezone.utc).isoformat()
        updates["last_updated"] = now
        cols = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [lead_id]
        await self.conn.execute(f"UPDATE leads SET {cols} WHERE id = ?", values)
        await self.conn.commit()
        return await self.get(lead_id)

    async def upsert_email_match(
        self,
        *,
        lead_id: str,
        gmail_thread_id: str,
        classification: str,
        stage_updated_to: str | None,
        gmail_message_id: str | None = None,
        subject: str | None = None,
        snippet: str | None = None,
        confidence: float | None = None,
        requires_review: bool = False,
    ) -> str:
        match_id = str(uuid.uuid4())
        await self.conn.execute(
            """
            INSERT INTO email_matches (
              id, lead_id, gmail_thread_id, gmail_message_id, classification,
              stage_updated_to, subject, snippet, confidence, requires_review
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match_id,
                lead_id,
                gmail_thread_id,
                gmail_message_id,
                classification,
                stage_updated_to,
                subject,
                snippet,
                confidence,
                1 if requires_review else 0,
            ),
        )
        await self.conn.commit()
        return match_id

    async def email_match_exists(self, gmail_message_id: str) -> bool:
        if not gmail_message_id:
            return False
        cursor = await self.conn.execute(
            "SELECT 1 FROM email_matches WHERE gmail_message_id = ? LIMIT 1",
            (gmail_message_id,),
        )
        row = await cursor.fetchone()
        return row is not None

    async def clear_email_match_review(
        self, match_id: str, *, apply_stage: bool = False
    ) -> dict[str, Any] | None:
        cursor = await self.conn.execute(
            "SELECT * FROM email_matches WHERE id = ?", (match_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        match = dict(row)
        if apply_stage:
            from backend.email.stage_rules import resolve_stage

            stage = resolve_stage(str(match.get("classification") or ""))
            if stage:
                await self.update_stage(match["lead_id"], stage)
                await self.conn.execute(
                    "UPDATE email_matches SET stage_updated_to = ?, requires_review = 0 WHERE id = ?",
                    (stage.value, match_id),
                )
            else:
                await self.conn.execute(
                    "UPDATE email_matches SET requires_review = 0 WHERE id = ?",
                    (match_id,),
                )
        else:
            await self.conn.execute(
                "UPDATE email_matches SET requires_review = 0 WHERE id = ?",
                (match_id,),
            )
        await self.conn.commit()
        cursor = await self.conn.execute(
            "SELECT * FROM email_matches WHERE id = ?", (match_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def get_email_matches(self, lead_id: str) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            "SELECT * FROM email_matches WHERE lead_id = ? ORDER BY matched_at DESC",
            (lead_id,),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def list_email_matches(self) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            "SELECT * FROM email_matches ORDER BY matched_at DESC LIMIT 50"
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def upsert_outreach_draft(
        self,
        *,
        draft_id: str,
        lead_id: str,
        draft_type: str,
        content: str,
    ) -> str:
        await self.conn.execute(
            """
            INSERT INTO outreach_drafts (id, lead_id, draft_type, content)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET content = excluded.content
            """,
            (draft_id, lead_id, draft_type, content),
        )
        await self.conn.commit()
        return draft_id

    async def get_outreach_draft(self, lead_id: str, draft_type: str = "email") -> dict[str, Any] | None:
        cursor = await self.conn.execute(
            """
            SELECT * FROM outreach_drafts
            WHERE lead_id = ? AND draft_type = ?
            ORDER BY created_at DESC LIMIT 1
            """,
            (lead_id, draft_type),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def list_outreach_drafts(self, lead_id: str) -> list[dict[str, Any]]:
        """Latest draft per draft_type for a lead."""
        cursor = await self.conn.execute(
            """
            SELECT o.* FROM outreach_drafts o
            INNER JOIN (
              SELECT draft_type, MAX(created_at) AS max_created
              FROM outreach_drafts
              WHERE lead_id = ?
              GROUP BY draft_type
            ) latest
              ON o.draft_type = latest.draft_type
             AND o.created_at = latest.max_created
             AND o.lead_id = ?
            ORDER BY o.draft_type
            """,
            (lead_id, lead_id),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def update_outreach_draft(self, draft_id: str, content: str) -> dict[str, Any] | None:
        await self.conn.execute(
            "UPDATE outreach_drafts SET content = ? WHERE id = ?",
            (content, draft_id),
        )
        await self.conn.commit()
        cursor = await self.conn.execute(
            "SELECT * FROM outreach_drafts WHERE id = ?", (draft_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def mark_outreach_draft_sent(self, draft_id: str) -> dict[str, Any] | None:
        now = datetime.now(timezone.utc).isoformat()
        await self.conn.execute(
            "UPDATE outreach_drafts SET sent = 1, sent_at = ? WHERE id = ?",
            (now, draft_id),
        )
        await self.conn.commit()
        cursor = await self.conn.execute(
            "SELECT * FROM outreach_drafts WHERE id = ?", (draft_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def list_pending_outreach(self) -> list[dict[str, Any]]:
        cursor = await self.conn.execute(
            """
            SELECT o.*, l.company AS lead_company, l.role AS lead_role, l.stage AS lead_stage
            FROM outreach_drafts o
            JOIN leads l ON l.id = o.lead_id
            WHERE o.sent = 0
              AND o.draft_type IN ('linkedin_dm', 'cold_email', 'recruiter_note')
            ORDER BY o.created_at DESC
            """
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def count_outreach_sent(self) -> int:
        cursor = await self.conn.execute(
            "SELECT COUNT(*) AS n FROM outreach_drafts WHERE sent = 1"
        )
        row = await cursor.fetchone()
        return int(row["n"]) if row else 0

    async def upsert_feed_post(self, post: dict[str, Any]) -> str:
        post_id = post.get("id") or str(uuid.uuid4())
        await self.conn.execute(
            """
            INSERT INTO feed_posts (
              id, source_platform, source_url, author, title, snippet,
              company_guess, role_guess, posted_at, fetched_at, dismissed, lead_id, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_url) DO UPDATE SET
              author = COALESCE(excluded.author, feed_posts.author),
              title = COALESCE(excluded.title, feed_posts.title),
              snippet = COALESCE(excluded.snippet, feed_posts.snippet),
              company_guess = COALESCE(excluded.company_guess, feed_posts.company_guess),
              role_guess = COALESCE(excluded.role_guess, feed_posts.role_guess),
              posted_at = COALESCE(excluded.posted_at, feed_posts.posted_at),
              fetched_at = excluded.fetched_at,
              raw_json = COALESCE(excluded.raw_json, feed_posts.raw_json)
            WHERE feed_posts.dismissed = 0
            """,
            (
                post_id,
                post.get("source_platform") or "unknown",
                post["source_url"],
                post.get("author"),
                post.get("title"),
                post.get("snippet"),
                post.get("company_guess"),
                post.get("role_guess"),
                post.get("posted_at"),
                post.get("fetched_at") or datetime.now(timezone.utc).isoformat(),
                0,
                post.get("lead_id"),
                post.get("raw_json"),
            ),
        )
        await self.conn.commit()
        cursor = await self.conn.execute(
            "SELECT id FROM feed_posts WHERE source_url = ?", (post["source_url"],)
        )
        row = await cursor.fetchone()
        return str(row["id"]) if row else post_id

    async def list_feed_posts(self, *, include_dismissed: bool = False) -> list[dict[str, Any]]:
        if include_dismissed:
            cursor = await self.conn.execute(
                """
                SELECT * FROM feed_posts
                ORDER BY COALESCE(posted_at, fetched_at) DESC
                """
            )
        else:
            cursor = await self.conn.execute(
                """
                SELECT * FROM feed_posts
                WHERE dismissed = 0
                ORDER BY COALESCE(posted_at, fetched_at) DESC
                """
            )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def get_feed_post(self, post_id: str) -> dict[str, Any] | None:
        cursor = await self.conn.execute(
            "SELECT * FROM feed_posts WHERE id = ?", (post_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def dismiss_feed_post(self, post_id: str) -> dict[str, Any] | None:
        await self.conn.execute(
            "UPDATE feed_posts SET dismissed = 1 WHERE id = ?", (post_id,)
        )
        await self.conn.commit()
        return await self.get_feed_post(post_id)

    async def dismiss_stale_feed_posts(self, *, max_age_hours: float = 48) -> int:
        from backend.pipeline.signals_freshness import is_fresh

        posts = await self.list_feed_posts(include_dismissed=False)
        dismissed = 0
        for post in posts:
            if is_fresh(post.get("posted_at"), post.get("fetched_at"), max_age_hours=max_age_hours):
                continue
            await self.dismiss_feed_post(post["id"])
            dismissed += 1
        return dismissed

    async def link_feed_post_lead(self, post_id: str, lead_id: str) -> dict[str, Any] | None:
        await self.conn.execute(
            "UPDATE feed_posts SET lead_id = ? WHERE id = ?", (lead_id, post_id)
        )
        await self.conn.commit()
        return await self.get_feed_post(post_id)

    async def is_feed_url_dismissed(self, source_url: str) -> bool:
        cursor = await self.conn.execute(
            "SELECT dismissed FROM feed_posts WHERE source_url = ? LIMIT 1",
            (source_url,),
        )
        row = await cursor.fetchone()
        return bool(row and row["dismissed"])

    async def get_company_by_name(self, name: str) -> Company | None:
        cursor = await self.conn.execute(
            "SELECT * FROM companies WHERE lower(name) = lower(?) LIMIT 1", (name,)
        )
        row = await cursor.fetchone()
        return self._row_to_company(row) if row else None

    async def upsert_company(self, company: Company) -> str:
        existing = await self.get_company_by_name(company.name)
        researched = (
            company.researched_at or datetime.now(timezone.utc)
        ).isoformat()
        if existing:
            await self.conn.execute(
                """
                UPDATE companies SET
                  funding_stage = ?, tech_stack = ?, team_size = ?, recent_news = ?,
                  glassdoor_score = ?, red_flags = ?, researched_at = ?
                WHERE id = ?
                """,
                (
                    company.funding_stage,
                    json.dumps(company.tech_stack),
                    company.team_size,
                    json.dumps(company.recent_news),
                    company.glassdoor_score,
                    json.dumps(company.red_flags),
                    researched,
                    existing.id,
                ),
            )
            await self.conn.commit()
            return existing.id

        await self.conn.execute(
            """
            INSERT INTO companies (
              id, name, funding_stage, tech_stack, team_size, recent_news,
              glassdoor_score, red_flags, researched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                company.id,
                company.name,
                company.funding_stage,
                json.dumps(company.tech_stack),
                company.team_size,
                json.dumps(company.recent_news),
                company.glassdoor_score,
                json.dumps(company.red_flags),
                researched,
            ),
        )
        await self.conn.commit()
        return company.id

    async def get_hiring_manager(self, hm_id: str) -> HiringManager | None:
        cursor = await self.conn.execute(
            "SELECT * FROM hiring_managers WHERE id = ?", (hm_id,)
        )
        row = await cursor.fetchone()
        return self._row_to_hm(row) if row else None

    async def insert_hiring_manager(self, hm: HiringManager) -> str:
        await self.conn.execute(
            """
            INSERT INTO hiring_managers (
              id, lead_id, name, title, linkedin_url, twitter_url, last_active, found_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                hm.id,
                hm.lead_id,
                hm.name,
                hm.title,
                hm.linkedin_url,
                hm.twitter_url,
                hm.last_active,
                hm.found_at.isoformat() if hm.found_at else None,
            ),
        )
        await self.conn.commit()
        return hm.id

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

        def parse_dt_optional(value: str | None) -> datetime | None:
            if not value:
                return None
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return None

        return Lead(
            id=row["id"],
            company=row["company"],
            role=row["role"],
            source_platform=row["source_platform"] or "",
            source_url=row["source_url"] or "",
            apply_url=row["apply_url"] if "apply_url" in row.keys() else None,
            jd_raw=row["jd_raw"] or "",
            jd_summary=row["jd_summary"],
            deadline=parse_date(row["deadline"]),
            salary_range=row["salary_range"],
            location=row["location"],
            remote=bool(row["remote"]),
            stage=Stage(row["stage"]) if row["stage"] else Stage.SAVED,
            fit_score=row["fit_score"],
            quality_score=row["quality_score"],
            match_score=row["match_score"] if "match_score" in row.keys() else None,
            hiring_manager_id=row["hiring_manager_id"],
            tailored_resume_tex=row["tailored_resume_tex"] if "tailored_resume_tex" in row.keys() else None,
            tailored_resume_pdf=row["tailored_resume_pdf"] if "tailored_resume_pdf" in row.keys() else None,
            cover_note=row["cover_note"] if "cover_note" in row.keys() else None,
            applied_at=parse_dt_optional(row["applied_at"]) if "applied_at" in row.keys() else None,
            application_receipt=_parse_receipt(row),
            tailor_draft=_parse_tailor_draft(row),
            created_at=parse_dt(row["created_at"]),
            last_updated=parse_dt(row["last_updated"]),
        )

    @staticmethod
    def _row_to_company(row: aiosqlite.Row) -> Company:
        def loads(value: str | None, default: list) -> list:
            if not value:
                return default
            try:
                data = json.loads(value)
                return data if isinstance(data, list) else default
            except json.JSONDecodeError:
                return default

        researched = None
        if row["researched_at"]:
            try:
                researched = datetime.fromisoformat(row["researched_at"])
            except ValueError:
                researched = None

        return Company(
            id=row["id"],
            name=row["name"],
            funding_stage=row["funding_stage"],
            tech_stack=loads(row["tech_stack"], []),
            team_size=row["team_size"],
            recent_news=loads(row["recent_news"], []),
            glassdoor_score=row["glassdoor_score"],
            red_flags=loads(row["red_flags"], []),
            researched_at=researched,
        )

    @staticmethod
    def _row_to_hm(row: aiosqlite.Row) -> HiringManager:
        found = datetime.now(timezone.utc)
        if row["found_at"]:
            try:
                found = datetime.fromisoformat(row["found_at"])
            except ValueError:
                pass
        return HiringManager(
            id=row["id"],
            lead_id=row["lead_id"] or "",
            name=row["name"] or "",
            title=row["title"],
            linkedin_url=row["linkedin_url"],
            twitter_url=row["twitter_url"],
            last_active=row["last_active"],
            found_at=found,
        )


def _parse_tailor_draft(row: aiosqlite.Row) -> dict[str, Any] | None:
    if "tailor_draft_json" not in row.keys() or not row["tailor_draft_json"]:
        return None
    try:
        data = json.loads(row["tailor_draft_json"])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _parse_receipt(row: aiosqlite.Row) -> dict[str, Any] | None:
    if "application_receipt_json" not in row.keys() or not row["application_receipt_json"]:
        return None
    try:
        data = json.loads(row["application_receipt_json"])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


async def create_memory_store(schema_path: Path) -> SqliteLeadStore:
    """In-memory SQLite store for tests."""
    store = SqliteLeadStore(":memory:")
    await store.connect()
    await store.migrate(schema_path)
    return store
