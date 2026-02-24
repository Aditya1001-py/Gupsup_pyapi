from abc import ABC, abstractmethod
from typing import Optional, Dict
from uuid import uuid4
from mixpanel import Mixpanel

from ..core.base import UniqueId
from ..core.logging import get_logger
from ..core.config import Settings

_LOGGER = get_logger(__name__)


class MixpanelEvents:
    SIGNUP_INITIALIZED = "signup_initialized"

    ENROLLMENT_ADDED = "enrollment_added"
    ENROLLMENT_MODIFIED = "enrollment_modified"

    SUBSCRIPTION_ACTIVATED = "subscription_activated"
    SUBSCRIPTION_PAUSED = "subscription_paused"
    SUBSCRIPTION_RESUMED = "subscription_resumed"
    SUBSCRIPTION_CHARGED = "subscription_charged"
    SUBSCRIPTION_CHARGED_FAILED = "subscription_charge_failed"
    SUBSCRIPTION_CLOSED = "subscription_closed"


class IMixpanelClient(ABC):

    @property
    @abstractmethod
    def enabled(self) -> bool:
        raise NotImplementedError()

    @abstractmethod
    def get_client(self) -> Mixpanel:
        """
        Returns the underlying Mixpanel client instance.

        Returns:
          Mixpanel: The raw Mixpanel SDK client used for direct operations.
        """
        raise NotImplementedError()

    @abstractmethod
    def initialize(self, device_id: Optional[UniqueId] = None) -> None:
        """
        Initialize the client with a device ID. If no device ID is provided, a new UUID should be generated.

        Args:
          device_id (Optional[str]): A unique identifier for the device.
        """
        raise NotImplementedError()

    @abstractmethod
    def identify(self, user_id: UniqueId) -> None:
        """
        Set the user ID to associate future events with a specific user.

        Args:
          user_id (str): A unique identifier for the user.
        """
        raise NotImplementedError()

    @abstractmethod
    def track(self, event: str, properties: Optional[Dict] = None) -> None:
        """
        Track an event with optional properties.
        If no user ID is identified, the event should be associated with the device ID.

        Args:
          event (str): The name of the event to track.
          properties (Optional[Dict]): Additional event properties.
        """
        raise NotImplementedError()

    @abstractmethod
    def set_user_profile(self, user_id: UniqueId, properties: Dict) -> None:
        """
        Set or update properties for a user profile in Mixpanel.

        Args:
          user_id (str): The ID of the user whose profile is being updated.
          properties (Dict): Key-value pairs representing user properties.
        """
        raise NotImplementedError()

    @abstractmethod
    def add_transaction(
        self, user_id: UniqueId, amount: float, properties: Optional[Dict] = None
    ) -> None:
        raise NotImplementedError()


class MixpanelClient(IMixpanelClient):
    def __init__(self, settings: Settings):
        self.client = Mixpanel(settings.mixpanel_token)
        self.device_id: Optional[UniqueId] = None
        self.user_id: Optional[UniqueId] = None
        self._enabled = settings.mixpanel_enabled

    @property
    def enabled(self) -> bool:
        return self._enabled

    def get_client(self):
        return self.client

    def initialize(self, device_id: Optional[UniqueId] = None) -> None:
        if not self.enabled:
            return

        self.device_id = device_id or str(uuid4())
        _LOGGER.info(f"Mixpanel device_id set to: {self.device_id}")

    def identify(self, user_id: str) -> None:
        if not self.enabled:
            return

        self.user_id = user_id
        if not self.device_id:
            self.initialize()

        self.client.alias(user_id, self.device_id)
        _LOGGER.info(
            f"Identified user_id: {self.user_id} with device_id: {self.device_id}"
        )

    def track(self, event: str, properties: Optional[Dict] = None) -> None:
        if not self.enabled:
            return

        if not self.device_id:
            self.initialize()
        props = properties.copy() if properties else {}

        if self.user_id:
            props["$user_id"] = self.user_id
        if self.device_id:
            props["$device_id"] = self.device_id

        distinct_id = self.user_id or self.device_id
        _LOGGER.debug(
            f"Tracking event '{event}' for '{distinct_id}' with properties: {props}"
        )
        self.client.track(distinct_id, event, props)

    def set_user_profile(self, user_id: UniqueId, properties: Dict) -> None:
        if not self.enabled or not properties or not user_id:
            return

        _LOGGER.debug(f"Setting profile for user '{user_id}': {properties}")
        self.client.people_set(user_id, properties)

    def add_transaction(
        self, user_id: str, amount: float, properties: Optional[Dict] = None
    ) -> None:
        if not self.enabled:
            return

        if properties is None:
            properties = {}

        properties.update({"type": "PURCHASED" if amount > 0 else "REFUND"})
        self.client.people_track_charge(user_id, amount, properties)
