from logging import getLogger
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional, Awaitable, Union
from firebase_admin import (
    credentials,
    messaging,
    initialize_app,
    _apps as firebase_apps,
)

from ..core.config import FirebaseConfig, AppConfig
from .models.firebase import SendResult


_LOGGER = getLogger(__name__)


class FirebaseError(Exception):
    """
    Firebase service exception.

    Attributes:
        messages: List of error messages.
        details: Additional error context.
    """

    def __init__(
        self,
        message: Union[str, List[str]] = "Firebase service error",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Initialize the FirebaseError instance.

        Args:
            message (Union[str, List[str]]): Error message or list of messages.
            details (Optional[Dict[str, Any]]): Additional error context.
        """
        self.messages = [message] if isinstance(message, str) else list(message)
        self.details = details or {}
        super().__init__(", ".join(self.messages))

    def __str__(self) -> str:
        """Return a human-readable string representation of the error."""
        error_str = "; ".join(self.messages)
        if self.details:
            return f"{error_str} | Details: {self.details}"
        return error_str


class IFirebase(ABC):
    """Firebase Cloud Messaging service interface."""

    @abstractmethod
    async def send_all(
        self,
        tokens: List[str],
        payload: Dict[str, str],
        on_batch_complete: Optional[
            Callable[[Dict[str, SendResult], int, List[str]], Awaitable[None]]
        ] = None,
    ) -> None:
        """
        Send notifications to multiple devices in batches.

        Args:
            tokens: FCM device tokens.
            payload: Notification data (title, body, custom fields).
            on_batch_complete: Callback receiving (response_map, start_index, errors).

        Raises:
            FirebaseError: If sending fails.
        """
        raise NotImplementedError()

    @abstractmethod
    async def send_batch(
        self, tokens: List[str], payload: Dict[str, str]
    ) -> Dict[str, SendResult]:
        """
        Send notifications to a single batch of devices.

        Args:
            tokens: FCM device tokens (max batch_size).
            payload: Notification data.

        Returns:
            Token to SendResult mapping.

        Raises:
            FirebaseError: If sending fails.
        """
        raise NotImplementedError()


class Firebase(IFirebase):
    """Firebase Cloud Messaging service implementation."""

    def __init__(self, config: FirebaseConfig, app_config: AppConfig) -> None:
        """
        Initialize Firebase service.

        Args:
            config: Firebase configuration.
            app_config: Application configuration.

        Raises:
            FirebaseError: If initialization fails.
        """
        self.__config = config
        self.__dry_run = app_config.is_production is False
        self.__initialized()

    async def send_all(
        self,
        tokens: List[str],
        payload: Dict[str, str],
        on_batch_complete: Optional[
            Callable[[Dict[str, SendResult], int, List[str]], Awaitable[None]]
        ] = None,
    ) -> None:
        """
        Send notifications to multiple devices in batches.

        Args:
            tokens: FCM device tokens.
            payload: Notification data (title, body, custom fields).
            on_batch_complete: Callback receiving (response_map, start_index, errors).
        """
        if not tokens:
            return

        _LOGGER.info("Sending notifications to %d devices", len(tokens))

        batch_size = self.__config.batch_size
        total_batches = (len(tokens) + batch_size - 1) // batch_size

        for i in range(0, len(tokens), batch_size):
            batch_tokens = tokens[i : i + batch_size]
            batch_number = (i // batch_size) + 1
            batch_errors: List[str] = []
            batch_response: Dict[str, SendResult] = {}

            _LOGGER.debug(
                "Batch %d/%d: %d devices",
                batch_number,
                total_batches,
                len(batch_tokens),
            )

            try:
                batch_response = await self.send_batch(batch_tokens, payload)
            except FirebaseError as ex:
                error_msg = str(ex)
                batch_errors.append(error_msg)
                _LOGGER.error("Batch %d failed: %s", batch_number, error_msg)

                # Mark all tokens in this batch as failed
                for token in batch_tokens:
                    batch_response[token] = SendResult(
                        success=False,
                        message_id=None,
                        is_permanent_failure=False,
                        exception=error_msg,
                    )

            finally:
                # Always call the async callback if provided
                if on_batch_complete:
                    try:
                        await on_batch_complete(batch_response, i, batch_errors)
                    except Exception as callback_ex:
                        _LOGGER.exception(
                            "Batch completion callback failed: %s", str(callback_ex)
                        )

        _LOGGER.info("Completed sending notifications to %d devices", len(tokens))

    async def send_batch(
        self, tokens: List[str], payload: Dict[str, str]
    ) -> Dict[str, SendResult]:
        """
        Send notifications to a single batch using Firebase multicast.

        Args:
            tokens: FCM device tokens (max batch_size).
            payload: Notification data.

        Returns:
            Token to SendResult mapping with delivery status.

        Raises:
            FirebaseError: If sending fails.
        """
        if not tokens:
            return

        tokens_count = len(tokens)
        message = messaging.MulticastMessage(
            tokens=tokens,
            data=payload,
            notification=messaging.Notification(
                title=payload.get("title", "Notification"),
                body=payload.get("body", payload.get("description", "")),
            ),
        )

        try:
            result = messaging.send_each_for_multicast(message, dry_run=self.__dry_run)

            response_map: Dict[str, SendResult] = {}
            for idx, response in enumerate(result.responses):
                if idx >= tokens_count:
                    break

                result = SendResult(
                    success=response.success,
                    message_id=response.message_id if response.success else None,
                    is_permanent_failure=(
                        self.__is_token_permanently_invalid(response.exception)
                        if not response.success
                        else None
                    ),
                    exception=str(response.exception) if not response.success else None,
                )
                response_map[tokens[idx]] = result

            return response_map
        except Exception as ex:
            _LOGGER.exception("Firebase batch send failed: %s", str(ex))
            raise FirebaseError(
                "Failed to send batch notifications via Firebase",
                details={
                    "exception": str(ex),
                    "payload": payload,
                    "tokens_count": len(tokens),
                },
            )

    def __is_token_permanently_invalid(self, exception: Optional[Exception]) -> bool:
        """
        Check if FCM error indicates permanently invalid token.

        Args:
            exception: FCM response exception.

        Returns:
            True if token should be removed.
        """
        if exception is None:
            return False

        if isinstance(exception, messaging.UnregisteredError):
            return True

        if isinstance(exception, messaging.SenderIdMismatchError):
            return True

        error_msg = str(exception).lower()
        permanent_errors = [
            "unregistered",
            "registration-token-not-registered",
            "invalid-registration-token",
            "mismatched-credential",
        ]

        return any(err in error_msg for err in permanent_errors)

    def __initialized(self) -> None:
        """Initialize Firebase Admin SDK."""

        try:
            if not firebase_apps:
                cred = credentials.Certificate(self.__config.service_json_path)
                initialize_app(cred, {"projectId": self.__config.project_id})
                _LOGGER.info(
                    "Firebase initialized successfully. [Project ID: %s]",
                    self.__config.project_id,
                )

            _LOGGER.debug("Firebase Admin SDK initialized")
        except Exception as ex:
            _LOGGER.exception("Firebase initialization failed: %s", str(ex))
            raise FirebaseError(
                "Failed to initialize Firebase Admin SDK",
                details={"exception": str(ex), "config": self.__config.model_dump()},
            )
