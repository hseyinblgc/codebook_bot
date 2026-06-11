from __future__ import annotations

from dataclasses import dataclass

from codebook_bot.database import Database
from codebook_bot.exceptions import NotFoundError, ValidationError


@dataclass(slots=True)
class UserRecord:
    id: int
    telegram_id: int
    username: str | None
    full_name: str | None
    github_username: str | None


@dataclass(slots=True)
class ProjectRecord:
    id: int
    owner_user_id: int
    owner_telegram_id: int
    owner_github_username: str | None
    name: str
    description: str
    details: str
    status: str
    github_repo_name: str | None
    github_repo_url: str | None


@dataclass(slots=True)
class JoinRequestRecord:
    id: int
    project_id: int
    applicant_user_id: int
    applicant_telegram_id: int
    applicant_github_username: str | None
    intro_note: str
    status: str


class UserRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def upsert_user(
        self,
        telegram_id: int,
        username: str | None,
        full_name: str | None,
    ) -> None:
        await self._db.execute(
            """
            INSERT INTO users (telegram_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(telegram_id)
            DO UPDATE SET
                username=excluded.username,
                full_name=excluded.full_name
            """,
            (telegram_id, username, full_name),
        )

    async def set_github_username(
        self,
        telegram_id: int,
        github_username: str,
    ) -> None:
        await self._db.execute(
            "UPDATE users SET github_username = ? WHERE telegram_id = ?",
            (github_username, telegram_id),
        )

    async def get_by_telegram_id(self, telegram_id: int) -> UserRecord | None:
        row = await self._db.fetchone(
            (
                "SELECT id, telegram_id, username, full_name, github_username "
                "FROM users WHERE telegram_id = ?"
            ),
            (telegram_id,),
        )
        if row is None:
            return None
        return UserRecord(
            id=row["id"],
            telegram_id=row["telegram_id"],
            username=row["username"],
            full_name=row["full_name"],
            github_username=row["github_username"],
        )


class ProjectRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def create_project(
        self,
        owner_user_id: int,
        name: str,
        description: str,
        details: str,
    ) -> int:
        return await self._db.execute(
            """
            INSERT INTO projects (owner_user_id, name, description, details)
            VALUES (?, ?, ?, ?)
            """,
            (owner_user_id, name, description, details),
        )

    async def list_approved(self) -> list[ProjectRecord]:
        rows = await self._db.fetchall(
            """
            SELECT p.id, p.owner_user_id, u.telegram_id AS owner_telegram_id,
                   u.github_username AS owner_github_username,
                   p.name, p.description, p.details, p.status,
                   p.github_repo_name, p.github_repo_url
            FROM projects p
            JOIN users u ON u.id = p.owner_user_id
            WHERE p.status = 'approved'
            ORDER BY p.created_at DESC
            """
        )
        return [self._row_to_project(row) for row in rows]

    async def get_project(self, project_id: int) -> ProjectRecord:
        row = await self._db.fetchone(
            """
            SELECT p.id, p.owner_user_id, u.telegram_id AS owner_telegram_id,
                   u.github_username AS owner_github_username,
                   p.name, p.description, p.details, p.status,
                   p.github_repo_name, p.github_repo_url
            FROM projects p
            JOIN users u ON u.id = p.owner_user_id
            WHERE p.id = ?
            """,
            (project_id,),
        )
        if row is None:
            raise NotFoundError("Proje bulunamadi")
        return self._row_to_project(row)

    async def set_status(
        self,
        project_id: int,
        status: str,
        github_repo_name: str | None = None,
        github_repo_url: str | None = None,
    ) -> None:
        await self._db.execute(
            """
            UPDATE projects
            SET status = ?,
                github_repo_name = COALESCE(?, github_repo_name),
                github_repo_url = COALESCE(?, github_repo_url),
                approved_at = CASE
                    WHEN ? = 'approved' THEN CURRENT_TIMESTAMP
                    ELSE approved_at
                END
            WHERE id = ?
            """,
            (status, github_repo_name, github_repo_url, status, project_id),
        )

    async def add_member(self, project_id: int, user_id: int) -> None:
        await self._db.execute(
            """
            INSERT OR IGNORE INTO project_members (project_id, user_id)
            VALUES (?, ?)
            """,
            (project_id, user_id),
        )

    def _row_to_project(self, row) -> ProjectRecord:
        return ProjectRecord(
            id=row["id"],
            owner_user_id=row["owner_user_id"],
            owner_telegram_id=row["owner_telegram_id"],
            owner_github_username=row["owner_github_username"],
            name=row["name"],
            description=row["description"],
            details=row["details"],
            status=row["status"],
            github_repo_name=row["github_repo_name"],
            github_repo_url=row["github_repo_url"],
        )


class JoinRequestRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def create_request(
        self,
        project_id: int,
        applicant_user_id: int,
        intro_note: str,
    ) -> int:
        existing = await self._db.fetchone(
            """
            SELECT id FROM join_requests
                        WHERE project_id = ?
                            AND applicant_user_id = ?
                            AND status = 'pending'
            """,
            (project_id, applicant_user_id),
        )
        if existing is not None:
            raise ValidationError(
                "Bu proje icin zaten bekleyen bir "
                "katilim talebin var"
            )

        return await self._db.execute(
            """
            INSERT INTO join_requests (
                project_id,
                applicant_user_id,
                intro_note
            )
            VALUES (?, ?, ?)
            """,
            (project_id, applicant_user_id, intro_note),
        )

    async def get_request(self, request_id: int) -> JoinRequestRecord:
        row = await self._db.fetchone(
            """
            SELECT jr.id, jr.project_id, jr.applicant_user_id,
                   u.telegram_id AS applicant_telegram_id,
                   u.github_username AS applicant_github_username,
                   jr.intro_note, jr.status
            FROM join_requests jr
            JOIN users u ON u.id = jr.applicant_user_id
            WHERE jr.id = ?
            """,
            (request_id,),
        )
        if row is None:
            raise NotFoundError("Katilim talebi bulunamadi")

        return JoinRequestRecord(
            id=row["id"],
            project_id=row["project_id"],
            applicant_user_id=row["applicant_user_id"],
            applicant_telegram_id=row["applicant_telegram_id"],
            applicant_github_username=row["applicant_github_username"],
            intro_note=row["intro_note"],
            status=row["status"],
        )

    async def set_status(self, request_id: int, status: str) -> None:
        await self._db.execute(
            """
            UPDATE join_requests
            SET status = ?,
                reviewed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, request_id),
        )
