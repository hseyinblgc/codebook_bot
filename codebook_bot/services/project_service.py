from __future__ import annotations

from codebook_bot.exceptions import PermissionError, ValidationError
from codebook_bot.repositories import (
    JoinRequestRepository,
    ProjectRepository,
    UserRepository,
)
from codebook_bot.services.github_service import GitHubService
from codebook_bot.utils import slugify_repo_name


class ProjectService:
    def __init__(
        self,
        users: UserRepository,
        projects: ProjectRepository,
        join_requests: JoinRequestRepository,
        github: GitHubService,
    ) -> None:
        self._users = users
        self._projects = projects
        self._join_requests = join_requests
        self._github = github

    async def get_join_request(self, join_request_id: int):
        return await self._join_requests.get_request(join_request_id)

    async def create_project(
        self,
        telegram_id: int,
        project_name: str,
        description: str,
        details: str,
    ) -> int:
        user = await self._users.get_by_telegram_id(telegram_id)
        if user is None:
            raise ValidationError(
                "Kullanici kaydi bulunamadi. /start ile tekrar dene"
            )

        return await self._projects.create_project(
            owner_user_id=user.id,
            name=project_name,
            description=description,
            details=details,
        )

    async def approve_project(self, project_id: int) -> tuple[str, str]:
        project = await self._projects.get_project(project_id)
        if project.status != "pending":
            raise ValidationError("Bu proje zaten islemlenmis")

        repo_name = f"{slugify_repo_name(project.name)}-{project.id}"
        repo = await self._github.create_repo(
            repo_name=repo_name,
            description=project.description,
        )
        await self._projects.set_status(
            project_id=project_id,
            status="approved",
            github_repo_name=repo.name,
            github_repo_url=repo.html_url,
        )

        return repo.name, repo.html_url

    async def reject_project(self, project_id: int) -> None:
        project = await self._projects.get_project(project_id)
        if project.status != "pending":
            raise ValidationError("Bu proje zaten islemlenmis")
        await self._projects.set_status(
            project_id=project_id,
            status="rejected",
        )

    async def create_join_request(
        self,
        project_id: int,
        applicant_telegram_id: int,
        intro_note: str,
    ) -> int:
        project = await self._projects.get_project(project_id)
        if project.status != "approved":
            raise ValidationError(
                "Sadece onayli projelere katilim talebi gonderebilirsin"
            )

        applicant = await self._users.get_by_telegram_id(applicant_telegram_id)
        if applicant is None:
            raise ValidationError(
                "Kullanici kaydi bulunamadi. /start ile tekrar dene"
            )
        if applicant.github_username is None:
            raise ValidationError(
                "Katilim icin once /setgithub ile "
                "GitHub kullanici adini tanimla"
            )
        if project.owner_user_id == applicant.id:
            raise ValidationError(
                "Kendi projen icin katilim talebi gonderemezsin"
            )

        return await self._join_requests.create_request(
            project_id=project_id,
            applicant_user_id=applicant.id,
            intro_note=intro_note,
        )

    async def review_join_request(
        self,
        join_request_id: int,
        owner_telegram_id: int,
        approve: bool,
    ) -> str:
        request = await self._join_requests.get_request(join_request_id)
        if request.status != "pending":
            raise ValidationError("Bu katilim talebi zaten islemlenmis")

        project = await self._projects.get_project(request.project_id)
        if project.owner_telegram_id != owner_telegram_id:
            raise PermissionError(
                "Bu talebi sadece proje sahibi onaylayabilir"
            )

        if not approve:
            await self._join_requests.set_status(join_request_id, "rejected")
            return "rejected"

        if not project.github_repo_name:
            raise ValidationError("Proje reposu bulunamadi")
        if not request.applicant_github_username:
            raise ValidationError(
                "Basvuran kullanicinin GitHub kullanici adi yok"
            )

        await self._github.add_collaborator(
            repo_name=project.github_repo_name,
            github_username=request.applicant_github_username,
        )
        await self._join_requests.set_status(join_request_id, "approved")
        await self._projects.add_member(
            project_id=project.id,
            user_id=request.applicant_user_id,
        )
        return "approved"
