from datetime import datetime
from enum import Enum
from typing import Any, Generic, Optional
from pydantic import Field, field_validator
from fastapi import WebSocket

from ..core.base import T, UniqueId
from ..core.utils import datetime_now
from .commands import BaseRequestModel
from .responses import BaseResponse, ErrorResponse


class WebSocketEvent(Enum):
    """Enumeration of WebSocket event types."""

    ERROR = "ERROR"
    ACKNOWLEDGE = "ACKNOWLEDGE"
    CHAT_SEND = "CHAT:SEND"
    CHAT_RECEIVED = "CHAT:RECEIVED"
    CHAT_UPDATE = "CHAT:UPDATE"
    CHAT_SEEN = "CHAT:SEEN"
    USER_HEARTBEAT = "USER:HEARTBEAT"
    CONVERSATION_OPEN = "CONVERSATION:OPEN"
    CONVERSATION_CLOSE = "CONVERSATION:CLOSE"


class WebSocketIncomingEvent(BaseRequestModel, Generic[T]):
    """Model for incoming WebSocket events from clients."""

    __ALLOWED_EVENTS__ = {
        WebSocketEvent.CHAT_SEND,
        WebSocketEvent.CHAT_SEEN,
        WebSocketEvent.CHAT_UPDATE,
        WebSocketEvent.USER_HEARTBEAT,
        WebSocketEvent.CONVERSATION_OPEN,
        WebSocketEvent.CONVERSATION_CLOSE,
    }

    id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier for the event"
    )
    event: WebSocketEvent = Field(..., description="Type of the WebSocket event")
    payload: Optional[T] = Field(default=None, description="Payload data for the event")
    timestamp: datetime = Field(..., description="Event timestamp in UTC")

    @field_validator("event", mode="after")
    @classmethod
    def validate_event(cls, value: WebSocketEvent) -> WebSocketEvent:
        """Validate that the event type is allowed for incoming events."""
        if value not in cls.__ALLOWED_EVENTS__:
            raise ValueError(
                f"Event '{value.value}' is not allowed for incoming events. "
                f"Allowed events: {', '.join(e.value for e in cls.__ALLOWED_EVENTS__)}"
            )
        return value


class WebSocketOutgoingEvent(BaseResponse, Generic[T]):
    """Model for outgoing WebSocket events to clients."""

    __ALLOWED_EVENTS__ = {
        WebSocketEvent.ERROR,
        WebSocketEvent.CHAT_SEND,
        WebSocketEvent.CHAT_RECEIVED,
        WebSocketEvent.CHAT_UPDATE,
        WebSocketEvent.CHAT_SEEN,
        WebSocketEvent.ACKNOWLEDGE,
    }

    id: Optional[UniqueId] = Field(
        default=None, description="Unique identifier for the event"
    )
    event: WebSocketEvent = Field(..., description="Type of the WebSocket event")
    payload: Optional[T] = Field(default=None, description="Payload data for the event")
    timestamp: datetime = Field(
        default_factory=datetime_now,
        description="Event timestamp in UTC",
    )

    @field_validator("event", mode="after")
    @classmethod
    def validate_event(cls, value: WebSocketEvent) -> WebSocketEvent:
        """Validate that the event type is allowed for outgoing events."""
        if value not in cls.__ALLOWED_EVENTS__:
            raise ValueError(
                f"Event '{value.value}' is not allowed for outgoing events. "
                f"Allowed events: {', '.join(e.value for e in cls.__ALLOWED_EVENTS__)}"
            )
        return value

    async def send_async(self, socket: WebSocket) -> None:
        """Send this WebSocket event asynchronously over the given socket."""
        json_data = self.model_dump(by_alias=True, mode="json", exclude_none=True)
        await socket.send_json(json_data)


class WebSocketErrorEvent(WebSocketOutgoingEvent[Any]):
    """Model for WebSocket error events."""

    error: ErrorResponse = Field(..., description="Error details")
    incoming_event: Optional[WebSocketEvent] = Field(
        default=None, description="The event being acknowledged"
    )

    def __init__(self, **data: Any):
        data.setdefault("event", WebSocketEvent.ERROR)
        super().__init__(**data)


class WebSocketAcknowledgeEvent(WebSocketOutgoingEvent[Any]):
    """Model for WebSocket acknowledge events."""

    message: str = Field(default="OK", description="Acknowledgement message")
    incoming_event: Optional[WebSocketEvent] = Field(
        default=None, description="The event being acknowledged"
    )

    def __init__(self, **data: Any):
        data.setdefault("event", WebSocketEvent.ACKNOWLEDGE)
        super().__init__(**data)


class WebSocketHealthResponse(BaseResponse):
    """Model for WebSocket pub/sub listener health status."""

    status: str = Field(..., description="Health status: 'healthy' or 'unhealthy'")
    is_running: bool = Field(..., description="Whether the listener is running")
    is_healthy: bool = Field(..., description="Whether the listener is healthy")
    restart_count: int = Field(
        ..., description="Number of times listener has restarted"
    )
    max_restarts: int = Field(..., description="Maximum allowed restart attempts")
    online_users: int = Field(..., description="Number of unique online users")
    total_connections: int = Field(
        ..., description="Total WebSocket connections across all users"
    )
