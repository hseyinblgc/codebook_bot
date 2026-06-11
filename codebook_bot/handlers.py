from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from codebook_bot.exceptions import DomainError
from codebook_bot.keyboards import (
    join_project_keyboard,
    join_request_owner_keyboard,
    project_admin_keyboard,
)
from codebook_bot.repositories import ProjectRepository, UserRepository
from codebook_bot.services.project_service import ProjectService
from codebook_bot.states import (
    JoinRequestStates,
    ProfileStates,
    ProjectCreationStates,
)


class BotHandlers:
    def __init__(
        self,
        users: UserRepository,
        projects: ProjectRepository,
        service: ProjectService,
        admin_ids: set[int],
    ) -> None:
        self._users = users
        self._projects = projects
        self._service = service
        self._admin_ids = admin_ids

    def build_router(self) -> Router:
        router = Router(name="main-router")

        router.message.register(self.start, Command("start"))
        router.message.register(self.help, Command("help"))
        router.message.register(self.set_github, Command("setgithub"))
        router.message.register(
            self.set_github_value,
            ProfileStates.waiting_github_username,
        )

        router.message.register(self.new_project, Command("newproject"))
        router.message.register(
            self.capture_project_name,
            ProjectCreationStates.waiting_name,
        )
        router.message.register(
            self.capture_project_description,
            ProjectCreationStates.waiting_description,
        )
        router.message.register(
            self.capture_project_details,
            ProjectCreationStates.waiting_details,
        )

        router.message.register(self.projects, Command("projects"))
        router.callback_query.register(
            self.join_project,
            F.data.startswith("join:"),
        )
        router.message.register(
            self.capture_join_note,
            JoinRequestStates.waiting_intro_note,
        )

        router.callback_query.register(
            self.project_admin_review,
            F.data.startswith("project:"),
        )
        router.callback_query.register(
            self.join_request_owner_review,
            F.data.startswith("joinreq:"),
        )

        # Keep this guard as last message handler.
        # This allows state/command handlers to run first.
        router.message.register(self.reject_non_text, ~F.text)

        return router

    async def start(self, message: Message) -> None:
        await self._users.upsert_user(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            full_name=message.from_user.full_name,
        )
        await message.answer(
            "Merhaba. Ben acik kaynak proje eslestirme botuyum.\n"
            "Komutlar icin /help yazabilirsin."
        )

    async def help(self, message: Message) -> None:
        await message.answer(
            "/start - Kayit ol\n"
            "/setgithub - GitHub kullanici adini ayarla\n"
            "/newproject - Yeni proje olustur\n"
            "/projects - Onayli projeleri listele"
        )

    async def set_github(self, message: Message, state: FSMContext) -> None:
        await state.set_state(ProfileStates.waiting_github_username)
        await message.answer("GitHub kullanici adini yaz (ornek: octocat):")

    async def set_github_value(
        self,
        message: Message,
        state: FSMContext,
    ) -> None:
        if not message.text:
            await message.answer(
                "Lutfen sadece metin olarak GitHub kullanici adini gonder."
            )
            return

        github_username = message.text.strip().lstrip("@")
        if not github_username or " " in github_username:
            await message.answer(
                "Gecersiz GitHub kullanici adi. Tek kelime olmali."
            )
            return

        await self._users.upsert_user(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            full_name=message.from_user.full_name,
        )
        await self._users.set_github_username(
            message.from_user.id,
            github_username,
        )
        await state.clear()
        await message.answer(
            f"GitHub kullanici adin kaydedildi: {github_username}"
        )

    async def new_project(self, message: Message, state: FSMContext) -> None:
        await state.set_state(ProjectCreationStates.waiting_name)
        await message.answer("Proje adini yaz:")

    async def capture_project_name(
        self,
        message: Message,
        state: FSMContext,
    ) -> None:
        if not message.text:
            await message.answer("Lutfen proje adini metin olarak gonder.")
            return

        await state.update_data(project_name=message.text.strip())
        await state.set_state(ProjectCreationStates.waiting_description)
        await message.answer("Kisa proje aciklamasini yaz:")

    async def capture_project_description(
        self,
        message: Message,
        state: FSMContext,
    ) -> None:
        if not message.text:
            await message.answer("Lutfen aciklamayi metin olarak gonder.")
            return

        await state.update_data(project_description=message.text.strip())
        await state.set_state(ProjectCreationStates.waiting_details)
        await message.answer(
            "Proje detaylarini yaz (teknoloji, hedef, beklenen katilimci vb.):"
        )

    async def capture_project_details(
        self,
        message: Message,
        state: FSMContext,
    ) -> None:
        if not message.text:
            await message.answer("Lutfen detaylari metin olarak gonder.")
            return

        data = await state.get_data()
        await state.clear()

        project_name = data.get("project_name", "").strip()
        project_description = data.get("project_description", "").strip()
        project_details = message.text.strip()

        if not project_name or not project_description or not project_details:
            await message.answer(
                "Proje bilgileri eksik. /newproject ile tekrar dene."
            )
            return

        try:
            project_id = await self._service.create_project(
                telegram_id=message.from_user.id,
                project_name=project_name,
                description=project_description,
                details=project_details,
            )
        except DomainError as exc:
            await message.answer(str(exc))
            return

        await message.answer("Projen kaydedildi ve admin onayina gonderildi.")

        admin_message = (
            f"Yeni proje onayi bekliyor.\n"
            f"ID: {project_id}\n"
            f"Ad: {project_name}\n"
            f"Aciklama: {project_description}\n"
            f"Detay: {project_details}\n"
            f"Sahip TG ID: {message.from_user.id}"
        )

        for admin_id in self._admin_ids:
            await message.bot.send_message(
                chat_id=admin_id,
                text=admin_message,
                reply_markup=project_admin_keyboard(project_id),
            )

    async def projects(self, message: Message) -> None:
        projects = await self._projects.list_approved()
        if not projects:
            await message.answer("Henuz onayli proje yok.")
            return

        for project in projects:
            await message.answer(
                f"Proje #{project.id}\n"
                f"Ad: {project.name}\n"
                f"Aciklama: {project.description}\n"
                f"Detay: {project.details}\n"
                f"Repo: {project.github_repo_url or '-'}",
                reply_markup=join_project_keyboard(project.id),
            )

    async def join_project(
        self,
        callback: CallbackQuery,
        state: FSMContext,
    ) -> None:
        if callback.data is None:
            await callback.answer("Hatali veri", show_alert=True)
            return
        if callback.message is None:
            await callback.answer("Mesaj bulunamadi", show_alert=True)
            return

        parts = callback.data.split(":")
        if len(parts) != 2:
            await callback.answer("Hatali istek", show_alert=True)
            return

        try:
            project_id = int(parts[1])
        except ValueError:
            await callback.answer("Hatali proje ID", show_alert=True)
            return

        await state.set_state(JoinRequestStates.waiting_intro_note)
        await state.update_data(project_id=project_id)
        await callback.message.answer(
            "Kendini tanitan kisa bir not yaz. "
            "Bu not proje sahibine iletilecek."
        )
        await callback.answer()

    async def capture_join_note(
        self,
        message: Message,
        state: FSMContext,
    ) -> None:
        if not message.text:
            await message.answer("Lutfen notu metin olarak gonder.")
            return

        data = await state.get_data()
        await state.clear()

        project_id = data.get("project_id")
        if not project_id:
            await message.answer(
                "Proje secimi bulunamadi. /projects ile tekrar dene."
            )
            return

        try:
            join_request_id = await self._service.create_join_request(
                project_id=int(project_id),
                applicant_telegram_id=message.from_user.id,
                intro_note=message.text.strip(),
            )
            project = await self._projects.get_project(int(project_id))
        except DomainError as exc:
            await message.answer(str(exc))
            return

        await message.answer("Katilim talebin proje sahibine iletildi.")
        await message.bot.send_message(
            chat_id=project.owner_telegram_id,
            text=(
                f"Projenize yeni katilim talebi var.\n"
                f"Talep ID: {join_request_id}\n"
                f"Proje: {project.name}\n"
                f"Basvuran TG ID: {message.from_user.id}\n"
                f"Not: {message.text.strip()}"
            ),
            reply_markup=join_request_owner_keyboard(join_request_id),
        )

    async def project_admin_review(self, callback: CallbackQuery) -> None:
        if callback.from_user.id not in self._admin_ids:
            await callback.answer(
                "Bu islem sadece adminler icin",
                show_alert=True,
            )
            return

        if callback.data is None:
            await callback.answer("Hatali veri", show_alert=True)
            return
        if callback.message is None:
            await callback.answer("Mesaj bulunamadi", show_alert=True)
            return

        try:
            _, project_id_raw, action = callback.data.split(":", maxsplit=2)
            project_id = int(project_id_raw)
        except ValueError:
            await callback.answer("Hatali callback", show_alert=True)
            return

        try:
            project = await self._projects.get_project(project_id)

            if action == "approve":
                repo_name, repo_url = await self._service.approve_project(
                    project_id
                )
                await callback.message.answer(
                    f"Proje onaylandi. Repo: {repo_name}\n{repo_url}"
                )
                await callback.message.bot.send_message(
                    chat_id=project.owner_telegram_id,
                    text=(
                        f"Projen admin tarafindan onaylandi.\n"
                        f"Repo: {repo_url}"
                    ),
                )
            elif action == "reject":
                await self._service.reject_project(project_id)
                await callback.message.answer("Proje reddedildi.")
                await callback.message.bot.send_message(
                    chat_id=project.owner_telegram_id,
                    text="Projen admin tarafindan reddedildi.",
                )
            else:
                await callback.answer("Bilinmeyen islem", show_alert=True)
                return
        except DomainError as exc:
            await callback.message.answer(str(exc))

        await callback.answer()

    async def join_request_owner_review(self, callback: CallbackQuery) -> None:
        if callback.data is None:
            await callback.answer("Hatali veri", show_alert=True)
            return
        if callback.message is None:
            await callback.answer("Mesaj bulunamadi", show_alert=True)
            return

        try:
            _, request_id_raw, action = callback.data.split(":", maxsplit=2)
            request_id = int(request_id_raw)
        except ValueError:
            await callback.answer("Hatali callback", show_alert=True)
            return

        if action not in {"approve", "reject"}:
            await callback.answer("Bilinmeyen islem", show_alert=True)
            return

        try:
            request = await self._service.get_join_request(request_id)
            decision = await self._service.review_join_request(
                join_request_id=request_id,
                owner_telegram_id=callback.from_user.id,
                approve=action == "approve",
            )
        except DomainError as exc:
            await callback.message.answer(str(exc))
            await callback.answer()
            return

        if decision == "approved":
            await callback.message.answer(
                "Katilim talebi onaylandi ve GitHub'a eklendi."
            )
            await callback.message.bot.send_message(
                chat_id=request.applicant_telegram_id,
                text="Katilim talebin onaylandi. Projeye eklendin.",
            )
        else:
            await callback.message.answer("Katilim talebi reddedildi.")
            await callback.message.bot.send_message(
                chat_id=request.applicant_telegram_id,
                text="Katilim talebin reddedildi.",
            )

        await callback.answer()

    async def reject_non_text(self, message: Message) -> None:
        await message.answer("Sadece text formatinda mesaj destekleniyor.")
