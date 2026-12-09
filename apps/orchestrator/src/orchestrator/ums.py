"""Adapter to the Mini UMS API. The agent never touches the database (architecture.md).

Calls are made as the student: their own session token, kept server-side with the voice
session, is sent as the bearer token, so the API's identity checks (rule 1) apply unchanged.
"""

from datetime import date, time
from typing import Any

import httpx


class UmsUnauthorized(Exception):
    """The student's portal session is no longer valid."""


class UmsUnavailable(Exception):
    """The Mini UMS API couldn't be reached or answered with an error."""


class UmsNotFound(Exception):
    """The record asked for doesn't exist for this student (404)."""


class MiniUms:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def _get(self, path: str, token: str, params: dict[str, str] | None = None) -> Any:
        try:
            response = await self._client.get(
                path, params=params, headers={"Authorization": f"Bearer {token}"}
            )
        except httpx.HTTPError as exc:
            raise UmsUnavailable(type(exc).__name__) from exc
        if response.status_code == 401:
            raise UmsUnauthorized
        if response.status_code == 404:
            raise UmsNotFound(path)
        if response.status_code >= 400:
            raise UmsUnavailable(f"HTTP {response.status_code}")
        return response.json()

    async def profile(self, token: str) -> dict[str, Any]:
        result: dict[str, Any] = await self._get("/me", token)
        return result

    async def attendance(self, token: str) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = await self._get("/me/attendance", token)
        return result

    async def menu(self) -> dict[str, Any]:
        """The portal's menu catalogue (public: no student data in it)."""
        try:
            response = await self._client.get("/catalogue/menu")
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise UmsUnavailable(type(exc).__name__) from exc
        result: dict[str, Any] = response.json()
        return result

    async def fees(self, token: str) -> dict[str, Any]:
        result: dict[str, Any] = await self._get("/me/fees", token)
        return result

    async def timetable(self, token: str, on: date, after: time | None) -> dict[str, Any]:
        params = {"date": on.isoformat()}
        if after is not None:
            params["after"] = after.strftime("%H:%M")
        result: dict[str, Any] = await self._get("/me/timetable", token, params)
        return result

    async def exams(self, token: str) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = await self._get("/me/exams", token)
        return result

    async def assignments(self, token: str) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = await self._get(
            "/me/assignments", token, {"status": "pending"}
        )
        return result

    async def ticket(self, token: str, number: str) -> dict[str, Any]:
        result: dict[str, Any] = await self._get(f"/me/tickets/{number}", token)
        return result

    async def latest_ticket(self, token: str) -> dict[str, Any] | None:
        try:
            result: dict[str, Any] = await self._get("/me/tickets/latest", token)
        except UmsNotFound:
            return None
        return result

    async def hostel_leaves(self, token: str) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = await self._get("/me/hostel-leaves", token)
        return result

    async def _post(
        self, path: str, token: str, body: dict[str, Any], key: str | None
    ) -> tuple[int, dict[str, Any]]:
        """POST a write; return (status, body) so the caller can tell created from replayed,
        duplicate or refused. Only transport failures and 5xx raise."""
        headers = {"Authorization": f"Bearer {token}"}
        if key is not None:
            headers["Idempotency-Key"] = key
        try:
            response = await self._client.post(path, json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise UmsUnavailable(type(exc).__name__) from exc
        if response.status_code == 401:
            raise UmsUnauthorized
        if response.status_code >= 500:
            raise UmsUnavailable(f"HTTP {response.status_code}")
        return response.status_code, response.json()

    async def create_ticket(
        self, token: str, body: dict[str, Any], key: str
    ) -> tuple[int, dict[str, Any]]:
        return await self._post("/me/tickets", token, body, key)

    async def add_note(self, token: str, number: str, note: str) -> tuple[int, dict[str, Any]]:
        """The notes API takes no idempotency key: callers must not retry it."""
        return await self._post(f"/me/tickets/{number}/notes", token, {"note": note}, None)

    async def apply_leave(
        self, token: str, body: dict[str, Any], key: str
    ) -> tuple[int, dict[str, Any]]:
        return await self._post("/me/hostel-leaves", token, body, key)

    async def declaration_version(self) -> str:
        try:
            response = await self._client.get("/catalogue/rms")
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise UmsUnavailable(type(exc).__name__) from exc
        version: str = response.json()["declarations"]["version"]
        return version
