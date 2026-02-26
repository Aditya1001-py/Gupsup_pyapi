from typing import Dict, Optional, Set
from fastapi import WebSocket, WebSocketDisconnect
from logging import getLogger
from asyncio import create_task, Task

from .core.base import UniqueId
from .core.pubsub import IPubSub
from .schemas.websockets import WebSocketOutgoingEvent, WebSocketHealthResponse

_LOGGER = getLogger(__name__)


USER_CHANNEL_PREFIX = "ws:user:"
BROADCAST_CHANNEL = "ws:broadcast"


class WebSocketConnectionManager:
    """
    Manages WebSocket connections and pub/sub for multi-instance support.

    Design:
    - One pattern subscription: ws:user:*
    - One direct subscription: ws:broadcast
    - Targeted fan-out by user channel
    - No pub/sub for errors
    """

    __instance: Optional["WebSocketConnectionManager"] = None

    @classmethod
    def initialize(cls, pubsub: IPubSub) -> None:
        """Set the singleton instance."""
        cls.__instance = cls(pubsub)

    @classmethod
    def get_instance(cls) -> "WebSocketConnectionManager":
        """Get the singleton instance."""
        if cls.__instance is None:
            raise RuntimeError("WebSocketConnectionManager not initialized")
        return cls.__instance

    def __init__(self, pubsub: IPubSub):
        self.__pubsub = pubsub
        self.__connections: Dict[str, Set[WebSocket]] = {}
        self.__listener_task: Optional[Task] = None
        self.__listener_running = False
        self.__restart_count = 0

    def start_pubsub_listener(self):
        """Start background pub/sub listeners (must be called when event loop is running)."""

        if not self.__listener_task:
            self.__listener_task = create_task(self.__listen_pubsub_with_restart())

    def stop_pubsub_listener(self):
        """Stop background pub/sub listeners."""

        self.__listener_running = False
        if self.__listener_task:
            self.__listener_task.cancel()
            self.__listener_task = None

    def is_listener_healthy(self) -> bool:
        """Check if the pub/sub listener is running and healthy."""

        return (
            self.__listener_task is not None
            and not self.__listener_task.done()
            and self.__listener_running
        )

    def get_listener_stats(self) -> WebSocketHealthResponse:
        """Get pub/sub listener statistics for monitoring."""

        is_healthy = self.is_listener_healthy()
        return WebSocketHealthResponse(
            status="healthy" if is_healthy else "unhealthy",
            is_running=self.__listener_running,
            is_healthy=is_healthy,
            restart_count=self.__restart_count,
            max_restarts=self.__pubsub.restart_limit,
            online_users=len(self.__connections),
            total_connections=sum(
                len(sockets) for sockets in self.__connections.values()
            ),
        )

    async def __listen_pubsub_with_restart(self):
        """Wrapper that automatically restarts the listener if it crashes."""
        from asyncio import sleep

        self.__listener_running = True
        self.__restart_count = 0

        while self.__listener_running:
            try:
                _LOGGER.info(
                    "Starting pub/sub listener (attempt %d)", self.__restart_count + 1
                )
                await self.__listen_pubsub()
                # If we reach here, listener exited normally
                _LOGGER.warning("Pub/sub listener exited normally")
                break

            except Exception as e:
                self.__restart_count += 1
                _LOGGER.exception(
                    "Pub/sub listener crashed (restart attempt %d/%d): %s",
                    self.__restart_count,
                    self.__pubsub.restart_limit,
                    str(e),
                )

                if self.__restart_count >= self.__pubsub.restart_limit:
                    _LOGGER.critical(
                        "Pub/sub listener failed after %d restart attempts. Manual intervention required.",
                        self.__pubsub.restart_limit,
                    )
                    self.__listener_running = False
                    break

                # Exponential backoff: 1s, 2s, 4s, 8s, ..., max 60s
                backoff = min(2 ** (self.__restart_count - 1), 60)
                _LOGGER.info("Restarting listener in %d seconds...", backoff)
                await sleep(backoff)

            # Reset restart counter on successful run
            if self.__restart_count > 0 and self.__listener_running:
                _LOGGER.info(
                    "Listener recovered successfully, resetting restart counter"
                )
                self.__restart_count = 0

        _LOGGER.info("Pub/sub listener stopped")

    def __get_user_channel(self, user_id: UniqueId) -> str:
        """Return pub/sub channel name for a user."""
        return f"{USER_CHANNEL_PREFIX}{user_id}"

    async def __listen_pubsub(self):
        """
        Background task to listen to pub/sub messages.

        Subscriptions:
          - PSUBSCRIBE ws:user:*      -> targeted user messages
          - SUBSCRIBE  ws:broadcast  -> global broadcasts
        """

        async def handle_user_event(channel: str, data: WebSocketOutgoingEvent):
            """
            Handle user-targeted messages.

            channel: ws:user:{user_id}
            """
            try:
                userid = channel.split(":")[-1]
                await self.send_to_user(UniqueId(userid), data)
            except Exception as e:
                _LOGGER.exception(f"User event handling error: {str(e)}")

        async def handle_broadcast(channel: str, data: WebSocketOutgoingEvent):
            """
            Handle broadcast messages for all connected users.
            """
            try:
                for user_id in list(self.__connections.keys()):
                    await self.send_to_user(UniqueId(user_id), data)
            except Exception as e:
                _LOGGER.exception(f"Broadcast event handling error: {str(e)}")

        try:
            # Use the unified listener to subscribe to both patterns and channels
            await self.__pubsub.listen_all(
                channels=[BROADCAST_CHANNEL],
                patterns=[f"{USER_CHANNEL_PREFIX}*"],
                channel_callback=handle_broadcast,
                pattern_callback=handle_user_event,
            )

        except Exception as e:
            _LOGGER.exception(f"Pub/Sub listener failed: {str(e)}")
            # Re-raise to trigger restart in wrapper
            raise

    async def connect(self, socket: WebSocket, user_id: UniqueId):
        """
        Accept WebSocket connection and register it.

        - Authentication must already be validated before calling this.
        """
        await socket.accept()

        user_id_str = str(user_id)
        if user_id_str not in self.__connections:
            self.__connections[user_id_str] = set()

        self.__connections[user_id_str].add(socket)
        _LOGGER.debug(
            "User %s connected - Connections: %d",
            user_id_str,
            len(self.__connections[user_id_str]),
        )

    async def disconnect(self, socket: WebSocket, user_id: UniqueId):
        """Remove WebSocket connection and clean up."""

        user_id_str = str(user_id)
        if user_id_str in self.__connections:
            self.__connections[user_id_str].discard(socket)

            if not self.__connections[user_id_str]:
                del self.__connections[user_id_str]

        _LOGGER.debug(
            "User %s disconnected - Connections: %d",
            user_id_str,
            len(self.__connections.get(user_id_str, [])),
        )

    async def send_to_user(
        self, user_id: UniqueId, event: WebSocketOutgoingEvent
    ) -> None:
        """
        Send event to all WebSocket connections of a user (local instance only).

        NOTE: This is called internally by pub/sub listener.
        For application code, use publish_to_user() instead.
        """
        userid = str(user_id)
        connections = self.__connections.get(userid, set())
        _LOGGER.debug("Connections for user %s: %d", userid, len(connections))
        if not connections:
            return

        disconnected = set()
        for connection in connections:
            try:
                json_data = event.model_dump(
                    by_alias=True, mode="json", exclude_none=True
                )
                await connection.send_json(json_data)
            except WebSocketDisconnect:
                disconnected.add(connection)
            except Exception as e:
                _LOGGER.exception(f"Error sending to user {userid}: {str(e)}")
                disconnected.add(connection)

        for conn in disconnected:
            await self.disconnect(conn, user_id)

    async def publish_to_user(self, user_id: UniqueId, event: WebSocketOutgoingEvent):
        """
        Publish event to pub/sub for a specific user.

        This fans out to ALL server instances (including current one).
        Each instance will deliver to its local connections via pub/sub listener.

        ⚠️  Always use this method (not send_to_user directly) to ensure
            multi-instance delivery. The pub/sub listener will call send_to_user().
        """
        try:
            channel = self.__get_user_channel(user_id)
            await self.__pubsub.publish(channel, event)
        except Exception as e:
            _LOGGER.error(f"Pub/Sub publish failed for user {user_id}: {str(e)}")

    async def publish_broadcast(self, event: WebSocketOutgoingEvent):
        """
        Publish a global broadcast message.
        """
        try:
            await self.__pubsub.publish(BROADCAST_CHANNEL, event)
        except Exception as e:
            _LOGGER.error(f"Pub/Sub broadcast failed: {str(e)}")

    def is_user_online(self, user_id: UniqueId) -> bool:
        """Check if user is connected on this instance."""
        return str(user_id) in self.__connections

    def get_online_count(self) -> int:
        """Return number of unique users connected to this instance."""
        return len(self.__connections)
