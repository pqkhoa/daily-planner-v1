from __future__ import annotations

import os
from datetime import datetime
from typing import Any

import requests


class OutlookGraphClient:
    """
    Beginner-friendly wrapper around Microsoft Graph calendar endpoints.
    For V1 we read/write calendar when a valid bearer token is available.
    """

    base_url = "https://graph.microsoft.com/v1.0"

    def __init__(self, access_token: str | None = None) -> None:
        self.access_token = access_token or os.getenv("MS_GRAPH_ACCESS_TOKEN")

    @property
    def enabled(self) -> bool:
        return bool(self.access_token)

    def _headers(self) -> dict[str, str]:
        if not self.access_token:
            raise RuntimeError("Missing MS_GRAPH_ACCESS_TOKEN")
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def get_events(self, start_iso: str, end_iso: str) -> list[dict[str, Any]]:
        if not self.enabled:
            return []
        url = f"{self.base_url}/me/calendarView"
        params = {
            "startDateTime": start_iso,
            "endDateTime": end_iso,
            "$select": "subject,start,end",
            "$orderby": "start/dateTime",
        }
        response = requests.get(url, headers=self._headers(), params=params, timeout=15)
        response.raise_for_status()
        return response.json().get("value", [])

    def create_task_block_event(
        self,
        title: str,
        start_dt: datetime,
        end_dt: datetime,
        timezone: str = "Pacific Standard Time",
    ) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        url = f"{self.base_url}/me/events"
        payload = {
            "subject": f"[Deep Work] {title}",
            "start": {"dateTime": start_dt.isoformat(), "timeZone": timezone},
            "end": {"dateTime": end_dt.isoformat(), "timeZone": timezone},
            "categories": ["Blue category"],
        }
        response = requests.post(url, headers=self._headers(), json=payload, timeout=15)
        response.raise_for_status()
        return response.json()


def parse_graph_datetime(value: str) -> datetime:
    # Graph may return trailing Z; fromisoformat expects +00:00.
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is not None:
        return parsed.astimezone().replace(tzinfo=None)
    return parsed
