from aiogram.fsm.state import State, StatesGroup


class ProjectCreationStates(StatesGroup):
    waiting_name = State()
    waiting_description = State()
    waiting_details = State()


class JoinRequestStates(StatesGroup):
    waiting_intro_note = State()


class ProfileStates(StatesGroup):
    waiting_github_username = State()
