"""Google Calendar channel for ComrAde."""

from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from comrade.channels.base import BaseChannel, ChannelHandler, ChannelMessage, ChannelStatus
from comrade.core.events import EventBus, EventType
from comrade.core.registry import ChannelRegistry

logger = logging.getLogger(__name__)


@ChannelRegistry.register("calendar")
class CalendarChannel(BaseChannel):
    """Google Calendar channel adapter using the Calendar API with OAuth2."""

    channel_id = "calendar"

    def __init__(
        self,
        credentials_path: str = "",
        *,
        token_path: str = "",
        user_id: str = "primary",
        poll_interval: int = 300,  # 5 minutes default
        bus: Optional[EventBus] = None,
    ) -> None:
        self._credentials_path = credentials_path or os.environ.get(
            "GCAL_CREDENTIALS_PATH",
            "",
        )
        self._token_path = token_path or os.environ.get(
            "GCAL_TOKEN_PATH",
            "",
        )
        self._credentials_path = os.path.expanduser(self._credentials_path)
        self._token_path = os.path.expanduser(self._token_path)
        self._user_id = user_id
        self._poll_interval = poll_interval
        self._bus = bus
        self._handlers: List[ChannelHandler] = []
        self._status = ChannelStatus.DISCONNECTED
        self._service: Any = None
        self._listener_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._last_sync: Optional[datetime] = None

    def connect(self, *, poll=True) -> None:
        """Load OAuth2 credentials and build the Calendar API service."""
        if not self._credentials_path and not self._token_path:
            logger.warning("No Calendar credentials configured")
            self._status = ChannelStatus.ERROR
            self._emit_status(self._status)
            return

        self._stop_event.clear()
        self._status = ChannelStatus.CONNECTING
        self._emit_status(self._status)

        try:
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build

            SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

            creds: Any = None
            if self._token_path and os.path.exists(self._token_path):
                creds = Credentials.from_authorized_user_file(
                    self._token_path,
                    SCOPES,
                )

            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    from google.auth.transport.requests import Request
                    creds.refresh(Request())
                elif self._credentials_path and os.path.exists(self._credentials_path):
                    flow = InstalledAppFlow.from_client_secrets_file(
                        self._credentials_path,
                        SCOPES,
                    )
                    creds = flow.run_local_server(port=0)
                else:
                    logger.warning("Calendar credentials not found or invalid")
                    self._status = ChannelStatus.ERROR
                    self._emit_status(self._status)
                    return

                if self._token_path and creds:
                    os.makedirs(os.path.dirname(os.path.abspath(self._token_path)), exist_ok=True)
                    fd = os.open(self._token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    os.chmod(self._token_path, 0o600)
                    with os.fdopen(fd, "w") as token_file:
                        token_file.write(creds.to_json())

            self._service = build("calendar", "v3", credentials=creds)
            self._status = ChannelStatus.CONNECTED
            self._emit_status(self._status)
            logger.info("Calendar channel connected")

            if poll:
                # Start polling thread
                self._listener_thread = threading.Thread(
                    target=self._poll_loop,
                    daemon=True,
                )
                self._listener_thread.start()
        except ImportError:
            logger.warning(
                "Google API libraries not installed; "
                "install with: pip install google-api-python-client google-auth-oauthlib"
            )
            self._status = ChannelStatus.ERROR
            self._emit_status(self._status)
        except Exception:
            logger.debug("Calendar connect failed", exc_info=True)
            self._status = ChannelStatus.ERROR
            self._emit_status(self._status)

    def disconnect(self) -> None:
        """Stop the polling thread and clear the service."""
        self._stop_event.set()
        if self._listener_thread is not None:
            self._listener_thread.join(timeout=5.0)
            self._listener_thread = None
        self._service = None
        self._status = ChannelStatus.DISCONNECTED
        self._emit_status(self._status)

    def send(
        self,
        channel: str,
        content: str,
        *,
        conversation_id: str = "",
        metadata: Dict[str, Any] | None = None,
    ) -> bool:
        """Calendar channel doesn't support sending."""
        return False

    def list_channels(self) -> List[str]:
        """Return available channel identifiers."""
        return ["primary"]

    def on_message(self, handler: ChannelHandler) -> None:
        """Register a callback for incoming calendar events."""
        self._handlers.append(handler)

    def get_upcoming_events(
        self,
        hours_back: int = 24,
        max_results: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get upcoming calendar events."""
        if self._service is None:
            return []

        try:
            now = datetime.utcnow().isoformat() + "Z"
            future = (datetime.utcnow() + timedelta(hours=hours_back)).isoformat() + "Z"

            events_result = (
                self._service.events()
                .list(
                    calendarId=self._user_id,
                    timeMin=now,
                    timeMax=future,
                    maxResults=max_results,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )

            events = events_result.get("items", [])
            formatted = []
            for event in events:
                start = event.get("start", {}).get("dateTime", event.get("start", {}).get("date"))
                end = event.get("end", {}).get("dateTime", event.get("end", {}).get("date"))
                formatted.append({
                    "id": event.get("id"),
                    "summary": event.get("summary", "No title"),
                    "start": start,
                    "end": end,
                    "location": event.get("location", ""),
                    "description": event.get("description", ""),
                })
            return formatted
        except Exception:
            logger.debug("Calendar get events failed", exc_info=True)
            return []

    def _poll_loop(self) -> None:
        """Poll for calendar changes (new events, updates)."""
        while not self._stop_event.is_set():
            try:
                if self._service is None:
                    break

                # For now, just sync upcoming events periodically
                events = self.get_upcoming_events(hours_back=24, max_results=10)
                for event in events:
                    # Emit as channel message for agents to consume
                    cm = ChannelMessage(
                        channel="calendar",
                        sender="Google Calendar",
                        content=f"Event: {event['summary']} at {event['start']}",
                        message_id=event["id"],
                        conversation_id="calendar_events",
                    )
                    for handler in self._handlers:
                        try:
                            handler(cm)
                        except Exception:
                            logger.exception("Calendar handler error")

            except Exception:
                logger.debug("Calendar poll error", exc_info=True)

            self._stop_event.wait(self._poll_interval)


__all__ = ["CalendarChannel"]