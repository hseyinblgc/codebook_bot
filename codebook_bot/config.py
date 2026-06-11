from __future__ import annotations

from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(slots=True)
class Settings:
    telegram_bot_token: str
    admin_ids: set[int]
    github_token: str
    github_org: str
    sqlite_path: str = "codebook_bot.db"
    github_repo_visibility: str = "public"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()

        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        admin_ids_raw = os.getenv("ADMIN_IDS", "").strip()
        github_token = os.getenv("GITHUB_TOKEN", "").strip()
        github_org = os.getenv("GITHUB_ORG", "").strip()
        sqlite_path = os.getenv("SQLITE_PATH", "codebook_bot.db").strip()
        repo_visibility = (
            os.getenv("GITHUB_REPO_VISIBILITY", "public").strip().lower()
        )

        if not token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN bos olamaz")
        if not admin_ids_raw:
            raise RuntimeError("ADMIN_IDS bos olamaz")
        if not github_token:
            raise RuntimeError("GITHUB_TOKEN bos olamaz")
        if not github_org:
            raise RuntimeError("GITHUB_ORG bos olamaz")
        if repo_visibility not in {"public", "private"}:
            raise RuntimeError(
                "GITHUB_REPO_VISIBILITY public veya private olmali"
            )

        admin_ids: set[int] = set()
        for value in admin_ids_raw.split(","):
            value = value.strip()
            if not value:
                continue
            admin_ids.add(int(value))

        if not admin_ids:
            raise RuntimeError("En az bir admin ID gerekli")

        return cls(
            telegram_bot_token=token,
            admin_ids=admin_ids,
            github_token=github_token,
            github_org=github_org,
            sqlite_path=sqlite_path,
            github_repo_visibility=repo_visibility,
        )
