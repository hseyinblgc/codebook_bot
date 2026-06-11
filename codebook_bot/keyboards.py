from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def project_admin_keyboard(project_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Onayla",
                    callback_data=f"project:{project_id}:approve",
                ),
                InlineKeyboardButton(
                    text="Reddet",
                    callback_data=f"project:{project_id}:reject",
                ),
            ]
        ]
    )


def join_project_keyboard(project_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Katil",
                    callback_data=f"join:{project_id}",
                )
            ]
        ]
    )


def join_request_owner_keyboard(join_request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Katilimi Onayla",
                    callback_data=f"joinreq:{join_request_id}:approve",
                ),
                InlineKeyboardButton(
                    text="Katilimi Reddet",
                    callback_data=f"joinreq:{join_request_id}:reject",
                ),
            ]
        ]
    )
