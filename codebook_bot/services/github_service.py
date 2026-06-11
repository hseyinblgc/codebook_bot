from __future__ import annotations

from dataclasses import dataclass

import httpx

from codebook_bot.exceptions import ExternalServiceError


@dataclass(slots=True)
class GitHubRepoInfo:
    name: str
    html_url: str


class GitHubService:
    def __init__(self, token: str, org: str, visibility: str) -> None:
        self._token = token
        self._org = org
        self._visibility = visibility
        self._base_url = "https://api.github.com"

    @property
    def org(self) -> str:
        return self._org

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def create_repo(
        self,
        repo_name: str,
        description: str,
    ) -> GitHubRepoInfo:
        payload = {
            "name": repo_name,
            "description": description,
            "private": self._visibility == "private",
            "auto_init": True,
            "license_template": "agpl-3.0",
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._base_url}/orgs/{self._org}/repos",
                headers=self._headers(),
                json=payload,
            )

        if response.status_code not in {200, 201}:
            raise ExternalServiceError(
                "GitHub repo olusturma hatasi: "
                f"{response.status_code} - {response.text}"
            )

        data = response.json()
        return GitHubRepoInfo(name=data["name"], html_url=data["html_url"])

    async def add_collaborator(
        self,
        repo_name: str,
        github_username: str,
    ) -> None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.put(
                (
                    f"{self._base_url}/repos/{self._org}/{repo_name}/"
                    f"collaborators/{github_username}"
                ),
                headers=self._headers(),
                json={"permission": "push"},
            )

        if response.status_code not in {201, 204}:
            raise ExternalServiceError(
                "GitHub kullanici ekleme hatasi: "
                f"{response.status_code} - {response.text}"
            )
