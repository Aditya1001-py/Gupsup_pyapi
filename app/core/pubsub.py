from importlib import import_module
from logging import getLogger
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel
from redis.asyncio import Redis
from pickle import dumps as pickle_dumps, loads as pickle_loads, HIGHEST_PROTOCOL


from .config import PubSubConfig


_LOGGER = getLogger(__name__)


class IPubSub(ABC):
    """
    Generic pub/sub interface for message broker implementations.

    Supports multiple message broker backends including:
    - Redis Pub/Sub
    - RabbitMQ
    - Apache Kafka
    - Other message brokers with pub/sub capabilities

    Implementations should handle connection management, error handling,
    and automatic reconnection as needed for the specific broker.
    """

    @abstractmethod
    async def publish(self, channel: str, message: Any) -> int:
        """
        Publish a message to a channel.

        Args:
          channel: Channel/topic name
          message: Message payload (any serializable type: dict, Pydantic model, list, etc.)

        Returns:
          int: Number of subscribers that received the message (if supported by broker)
        """
        raise NotImplementedError()

    @abstractmethod
    async def subscribe(
        self, channels: List[str], callback: Callable[[str, Any], None]
    ) -> None:
        """
        Subscribe to channels and handle incoming messages.

        This method should listen to the specified channels and invoke the callback
        for each received message. Runs indefinitely until unsubscribed or connection closes.

        Used for:
          - Global broadcasts (e.g., ws:broadcast)
          - Direct channel subscriptions

        Args:
          channels: List of channel/topic names to subscribe to
          callback: Async function to handle received messages (channel, message)
        """
        raise NotImplementedError()

    @abstractmethod
    async def unsubscribe(self, channels: List[str]) -> None:
        """
        Unsubscribe from channels.

        Stops receiving messages from the specified channels.

        Args:
          channels: List of channel/topic names to unsubscribe from
        """
        raise NotImplementedError()

    @abstractmethod
    async def psubscribe(
        self, patterns: List[str], callback: Callable[[str, Any], None]
    ) -> None:
        """
        Pattern-subscribe to channels matching wildcards.

        Subscribe to multiple channels using pattern matching (e.g., wildcards).
        Note: Pattern support depends on the message broker implementation.
        Redis supports wildcards (*), RabbitMQ uses topic exchanges with routing keys.

        Used for:
          - User-targeted messages (e.g., ws:user:*)
          - Conversation channels (e.g., ws:conv:*)
          - Dynamic channel subscriptions

        Args:
          patterns: List of channel patterns with wildcards (broker-specific syntax)
          callback: Async function to handle received messages (channel, message)
        """
        raise NotImplementedError()

    @abstractmethod
    async def punsubscribe(self, patterns: List[str]) -> None:
        """
        Unsubscribe from channel patterns.

        Stops receiving messages from channels matching the specified patterns.

        Args:
          patterns: List of channel patterns to unsubscribe from
        """
        raise NotImplementedError()

    @abstractmethod
    async def listen_all(
        self,
        channels: List[str],
        patterns: List[str],
        channel_callback: Callable[[str, Any], None],
        pattern_callback: Callable[[str, Any], None],
    ) -> None:
        """
        Subscribe to both regular channels and patterns with a unified listener.

        This method subscribes to both regular channels and pattern channels,
        then runs a single event loop to handle all incoming messages.
        This prevents the 'readuntil() called while another coroutine is waiting' error.

        Args:
          channels: List of regular channel names to subscribe to
          patterns: List of channel patterns with wildcards
          channel_callback: Async function for regular channel messages (channel, message)
          pattern_callback: Async function for pattern channel messages (channel, message)
        """
        raise NotImplementedError()

    @property
    @abstractmethod
    def restart_limit(self) -> int:
        """
        Get the maximum number of restarts for the pub/sub listener on failure.
        Returns:
            int: Maximum restart attempts
        """
        raise NotImplementedError()

class LocalPubSub(IPubSub):
    """
    In-memory pub/sub implementation for single-instance deployments.

    Provides pub/sub functionality without requiring Redis or external message broker.
    Messages are only delivered to subscribers within the same process.
    NOT suitable for multi-instance deployments.
    """

    def __init__(self):
        """Initialize local pub/sub with empty subscriber registry."""
        self.__subscribers: Dict[str, List[Callable[[str, Any], None]]] = {}
        self.__pattern_subscribers: Dict[str, List[Callable[[str, Any], None]]] = {}
        _LOGGER.info("LocalPubSub initialized for single-instance mode")

    async def publish(self, channel: str, message: Any) -> int:
        """
        Publish message to channel subscribers in current process.

        Args:
            channel: Channel name
            message: Message payload

        Returns:
            Number of callbacks invoked
        """
        count = 0

        # Direct channel subscribers
        if channel in self.__subscribers:
            for callback in self.__subscribers[channel]:
                try:
                    await callback(channel, message)
                    count += 1
                except Exception as e:
                    _LOGGER.exception(
                        "Error in subscriber callback for channel %s: %s", channel, e
                    )

        # Pattern subscribers
        for pattern, callbacks in self.__pattern_subscribers.items():
            # Simple wildcard matching (convert * to .* for regex)
            import re

            regex_pattern = pattern.replace("*", ".*")
            if re.match(f"^{regex_pattern}$", channel):
                for callback in callbacks:
                    try:
                        await callback(channel, message)
                        count += 1
                    except Exception as e:
                        _LOGGER.exception(
                            "Error in pattern subscriber callback for %s: %s",
                            pattern,
                            e,
                        )

        return count

    async def subscribe(
        self, channels: List[str], callback: Callable[[str, Any], None]
    ) -> None:
        """
        Subscribe to specific channels.

        Args:
            channels: List of channel names
            callback: Function to call when message received
        """
        for channel in channels:
            if channel not in self.__subscribers:
                self.__subscribers[channel] = []
            self.__subscribers[channel].append(callback)
            _LOGGER.debug("Subscribed to channel: %s", channel)

    async def unsubscribe(self, channels: List[str]) -> None:
        """
        Unsubscribe from channels (removes all callbacks).

        Args:
            channels: List of channel names
        """
        for channel in channels:
            if channel in self.__subscribers:
                del self.__subscribers[channel]
                _LOGGER.debug("Unsubscribed from channel: %s", channel)

    async def psubscribe(
        self, patterns: List[str], callback: Callable[[str, Any], None]
    ) -> None:
        """
        Pattern-subscribe using wildcards.

        Args:
            patterns: List of patterns with * wildcards
            callback: Function to call when message received
        """
        for pattern in patterns:
            if pattern not in self.__pattern_subscribers:
                self.__pattern_subscribers[pattern] = []
            self.__pattern_subscribers[pattern].append(callback)
            _LOGGER.debug("Pattern-subscribed to: %s", pattern)

    async def punsubscribe(self, patterns: List[str]) -> None:
        """
        Unsubscribe from patterns.

        Args:
            patterns: List of patterns to unsubscribe
        """
        for pattern in patterns:
            if pattern in self.__pattern_subscribers:
                del self.__pattern_subscribers[pattern]
                _LOGGER.debug("Pattern-unsubscribed from: %s", pattern)

    async def listen_all(
        self,
        channels: List[str],
        patterns: List[str],
        channel_callback: Callable[[str, Any], None],
        pattern_callback: Callable[[str, Any], None],
    ) -> None:
        """
        Subscribe to both regular channels and patterns.

        Note: For LocalPubSub, this just registers callbacks.
        There's no event loop needed since messages are dispatched directly in publish().

        Args:
          channels: List of regular channel names
          patterns: List of channel patterns with wildcards
          channel_callback: Async function for regular channel messages
          pattern_callback: Async function for pattern channel messages
        """
        await self.subscribe(channels, channel_callback)
        await self.psubscribe(patterns, pattern_callback)
        _LOGGER.info(
            f"LocalPubSub registered: channels={channels}, patterns={patterns}"
        )

    @property
    def restart_limit(self) -> int:
        """
        Get the maximum number of restarts for the pub/sub listener on failure.
        For LocalPubSub, this is not applicable, so return 0.

        Returns:
            int: Maximum restart attempts
        """
        return 0

class RedisPubSub(IPubSub):
    """
    Redis pub/sub implementation for real-time messaging across instances.

    Uses Redis Pub/Sub to publish and subscribe to messages for real-time
    communication between different application instances.
    """

    def __init__(self, config: PubSubConfig):
        """
        Initialize Redis pub/sub with a Redis client.

        Args:
            config: PubSub configuration with Redis settings
        """
        if config.redis is None or config.redis.url is None:
            _LOGGER.exception("Redis configuration is missing for RedisPubSub")
            raise ValueError("Redis configuration is required for RedisPubSub")

        self.__redis: Redis = Redis.from_url(
            str(config.redis.url),
            db=config.redis.db or 0,
            decode_responses=False,
        )
        self.__pubsub = self.__redis.pubsub()
        self.__subscribed_channels: set[str] = set()
        self.__config = config
        _LOGGER.info("PubSubService initialized with Redis")

    def __preprocess(self, obj: Any) -> Any:
        if isinstance(obj, BaseModel):
            return {
                "__t__": "pydantic",
                "c": obj.__class__.__qualname__,
                "m": obj.__class__.__module__,
                "d": obj.model_dump(by_alias=False, exclude_none=True),
            }
        if isinstance(obj, dict):
            return {k: self.__preprocess(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.__preprocess(v) for v in obj]
        return obj

    def __postprocess(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            if obj.get("__t__") == "pydantic":
                module = import_module(obj["m"])
                cls = getattr(module, obj["c"])
                return cls.model_validate(obj["d"])
            return {k: self.__postprocess(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.__postprocess(v) for v in obj]
        return obj

    def __serialize(self, value: Any) -> bytes:
        try:
            processed = self.__preprocess(value)
            return pickle_dumps(processed, protocol=HIGHEST_PROTOCOL)
        except Exception:
            _LOGGER.exception("Serialization failed.")
            return pickle_dumps(value)

    def __deserialize(self, value: Optional[bytes]) -> Any:
        try:
            if not value:
                return None
            raw = pickle_loads(value)
            return self.__postprocess(raw)
        except Exception:
            _LOGGER.exception("Deserialization failed.")
            return pickle_loads(value) if value else None

    async def publish(self, channel: str, message: Any) -> int:
        """
        Publish a message to a Redis channel.

        Args:
          channel: Redis channel name
          message: Message payload (any serializable type: dict, Pydantic model, list, etc.)

        Returns:
          int: Number of subscribers that received the message
        """
        try:
            payload = self.__serialize(message)
            subscribers = await self.__redis.publish(channel, payload)
            _LOGGER.debug(
                "Published to channel '%s' - %d subscribers received",
                channel,
                subscribers,
            )
            return subscribers
        except Exception as e:
            _LOGGER.exception(f"Failed to publish to channel '{channel}': {str(e)}")
            raise

    async def subscribe(
        self, channels: List[str], callback: Callable[[str, Any], None]
    ) -> None:
        """
        Subscribe to Redis channels and handle incoming messages.

        Args:
          channels: List of channel names to subscribe to
          callback: Async function to handle received messages
        """
        try:
            await self.__pubsub.subscribe(*channels)
            self.__subscribed_channels.update(channels)
            _LOGGER.info(f"Subscribed to channels: {', '.join(channels)}")

            # Listen for messages indefinitely
            async for message in self.__pubsub.listen():
                if message["type"] != "message":
                    continue

                channel = message["channel"]
                if isinstance(channel, bytes):
                    channel = channel.decode("utf-8")
                try:
                    data = self.__deserialize(message["data"])
                    await callback(channel, data)
                except Exception:
                    _LOGGER.exception(
                        "Error processing message from channel: %s", channel
                    )

        except Exception as e:
            _LOGGER.exception(f"Subscribe error: {str(e)}")
            raise

    async def unsubscribe(self, channels: List[str]) -> None:
        """
        Unsubscribe from Redis channels.

        Args:
          channels: List of channel names to unsubscribe from
        """
        try:
            await self.__pubsub.unsubscribe(*channels)
            self.__subscribed_channels.difference_update(channels)
            _LOGGER.info(f"Unsubscribed from channels: {', '.join(channels)}")
        except Exception as e:
            _LOGGER.exception(f"Unsubscribe error: {str(e)}")
            raise

    async def psubscribe(
        self, patterns: List[str], callback: Callable[[str, Any], None]
    ) -> None:
        """
        Pattern-subscribe to Redis channels matching wildcards.

        Args:
          patterns: List of channel patterns with wildcards (e.g., ws:user:*)
          callback: Async function to handle received messages
        """
        try:
            await self.__pubsub.psubscribe(*patterns)
            self.__subscribed_channels.update(patterns)
            _LOGGER.info(f"Pattern-subscribed to: {', '.join(patterns)}")

            # Listen for messages indefinitely
            async for message in self.__pubsub.listen():
                if message["type"] != "pmessage":
                    continue

                channel = message["channel"]
                if isinstance(channel, bytes):
                    channel = channel.decode("utf-8")
                try:
                    data = self.__deserialize(message["data"])
                    await callback(channel, data)
                except Exception:
                    _LOGGER.exception(
                        "Error processing pattern message from channel: %s", channel
                    )

        except Exception as e:
            _LOGGER.exception(f"Pattern-subscribe error: {str(e)}")
            raise

    async def punsubscribe(self, patterns: List[str]) -> None:
        """
        Unsubscribe from Redis channel patterns.

        Args:
          patterns: List of channel patterns to unsubscribe from
        """
        try:
            await self.__pubsub.punsubscribe(*patterns)
            self.__subscribed_channels.difference_update(patterns)
            _LOGGER.info(f"Pattern-unsubscribed from: {', '.join(patterns)}")
        except Exception as e:
            _LOGGER.exception(f"Pattern-unsubscribe error: {str(e)}")
            raise

    async def listen_all(
        self,
        channels: List[str],
        patterns: List[str],
        channel_callback: Callable[[str, Any], None],
        pattern_callback: Callable[[str, Any], None],
    ) -> None:
        """
        Subscribe to both regular channels and patterns with a unified listener.

        This is the recommended way to subscribe to multiple channels/patterns
        to avoid concurrent read issues with Redis pub/sub.

        Args:
          channels: List of regular channel names
          patterns: List of channel patterns with wildcards
          channel_callback: Async function for regular channel messages
          pattern_callback: Async function for pattern channel messages
        """
        try:
            # Subscribe to both types
            if patterns:
                await self.__pubsub.psubscribe(*patterns)
                self.__subscribed_channels.update(patterns)
                _LOGGER.info(f"Pattern-subscribed to: {', '.join(patterns)}")

            if channels:
                await self.__pubsub.subscribe(*channels)
                self.__subscribed_channels.update(channels)
                _LOGGER.info(f"Subscribed to channels: {', '.join(channels)}")

            # Single unified listener loop
            async for message in self.__pubsub.listen():
                try:
                    msg_type = message["type"]
                    
                    if msg_type == "pmessage":
                        # Pattern message
                        channel = message["channel"]
                        if isinstance(channel, bytes):
                            channel = channel.decode("utf-8")
                        data = self.__deserialize(message["data"])
                        await pattern_callback(channel, data)
                    
                    elif msg_type == "message":
                        # Regular channel message
                        channel = message["channel"]
                        if isinstance(channel, bytes):
                            channel = channel.decode("utf-8")
                        data = self.__deserialize(message["data"])
                        await channel_callback(channel, data)
                
                except Exception as e:
                    _LOGGER.exception(f"Error processing message: {str(e)}")

        except Exception as e:
            _LOGGER.exception(f"Unified listener error: {str(e)}")
            raise

    async def close(self) -> None:
        """
        Close pub/sub and Redis connections.

        Unsubscribes from all channels and closes connections gracefully.
        """
        try:
            if self.__subscribed_channels:
                await self.__pubsub.unsubscribe(*self.__subscribed_channels)
            await self.__pubsub.close()
            await self.__redis.close()
            _LOGGER.info("RedisPubSub connections closed")
        except Exception as e:
            _LOGGER.exception(f"Error closing connections: {str(e)}")

    @property
    def restart_limit(self) -> int:
        """
        Get the maximum number of restarts for the pub/sub listener on failure.

        Returns:
            int: Maximum restart attempts
        """
        return self.__config.max_restarts_limit