from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher

from codebook_bot.config import Settings
from codebook_bot.database import Database
from codebook_bot.handlers import BotHandlers
from codebook_bot.repositories import (
    JoinRequestRepository,
    ProjectRepository,
    UserRepository,
)
from codebook_bot.services.github_service import GitHubService
from codebook_bot.services.project_service import ProjectService


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


async def run_polling() -> None:
    configure_logging()
    settings = Settings.from_env()

    db = Database(settings.sqlite_path)
    await db.init()

    users = UserRepository(db)
    projects = ProjectRepository(db)
    join_requests = JoinRequestRepository(db)

    github = GitHubService(
        token=settings.github_token,
        org=settings.github_org,
        visibility=settings.github_repo_visibility,
    )
    project_service = ProjectService(
        users=users,
        projects=projects,
        join_requests=join_requests,
        github=github,
    )

    handlers = BotHandlers(
        users=users,
        projects=projects,
        service=project_service,
        admin_ids=settings.admin_ids,
    )

    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    dp.include_router(handlers.build_router())

    await dp.start_polling(bot)


def run() -> None:
    asyncio.run(run_polling())
