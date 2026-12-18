"""One-click actions from `.desk/desk.yaml` (R13): list them, fill `{input}`, ask once when
`needs_approval`, then send the prompt as a turn in the project's chat."""

from __future__ import annotations

import logging
from typing import Any, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from product_desk.agent_session import SessionBusy
from product_desk.config import ActionSpec, DeskConfigError
from product_desk.projects import ProjectError, ProjectRegistry

logger = logging.getLogger(__name__)

INPUT = "{input}"
MAX_INPUT = 4000                                       # characters of typed text an action accepts


class ActionError(ValueError):
    """An action that can't be sent as asked; `status` is the HTTP code the page gets."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


class ActionOut(BaseModel):
    id: int
    label: str
    prompt: str
    needs_input: bool
    needs_approval: bool


class RunAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project: str
    label: str                                         # must still match: desk.yaml may have changed meanwhile
    input: str = ""
    confirmed: bool = False


class ActionSent(BaseModel):
    label: str
    prompt: str


class ActionRunner:
    """The actions of one project, as desk.yaml lists them; ids are list positions."""

    def __init__(self, actions: List[ActionSpec]) -> None:
        self.actions = list(actions)

    def listing(self) -> List[ActionOut]:
        return [ActionOut(id=i, label=a.label, prompt=a.prompt, needs_input=INPUT in a.prompt,
                          needs_approval=a.needs_approval) for i, a in enumerate(self.actions)]

    def prompt(self, action_id: int, label: str, user_input: str = "", confirmed: bool = False) -> str:
        """The prompt to send, or ActionError: unknown / changed action, missing input, not yet confirmed."""
        if not 0 <= action_id < len(self.actions) or self.actions[action_id].label != label:
            raise ActionError("the project's actions changed; reload the page", 409)
        action = self.actions[action_id]
        text = user_input.strip()
        if INPUT in action.prompt:
            if not text:
                raise ActionError(f"{action.label}: type the text it needs first")
            if len(text) > MAX_INPUT:
                raise ActionError(f"{action.label}: the text is longer than {MAX_INPUT} characters")
        if action.needs_approval and not confirmed:
            raise ActionError(f"{action.label} asks before it runs; confirm it on the page", 409)
        # Plain replace, not str.format: prompts may hold other braces.
        return action.prompt.replace(INPUT, text).strip()

    async def run(self, session: Any, action_id: int, label: str, user_input: str = "",
                  confirmed: bool = False) -> str:
        """Send the action's prompt as a chat turn; the turn's events reach the page over its socket."""
        prompt = self.prompt(action_id, label, user_input, confirmed)
        logger.info("action %r: sending %r", label, prompt)
        await session.send(prompt)
        return prompt


def actions_router(registry: ProjectRegistry) -> APIRouter:
    """`GET /api/actions?project=` and `POST /api/actions/{id}`; the app includes this router."""
    router = APIRouter()

    def runner_for(pid: str) -> ActionRunner:
        """Re-read desk.yaml each time, as the navigator does, so an edited list shows on the next load."""
        try:
            return ActionRunner(registry.reload(pid).config.actions)
        except ProjectError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except DeskConfigError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/api/actions")
    def list_actions(project: str) -> List[ActionOut]:
        return runner_for(project).listing()

    @router.post("/api/actions/{action_id}")
    async def run_action(action_id: int, body: RunAction) -> ActionSent:
        runner = runner_for(body.project)
        try:
            session = registry.session_for(body.project)
            prompt = await runner.run(session, action_id, body.label, body.input, body.confirmed)
        except ActionError as exc:
            raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
        except SessionBusy as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ProjectError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return ActionSent(label=body.label, prompt=prompt)

    return router

