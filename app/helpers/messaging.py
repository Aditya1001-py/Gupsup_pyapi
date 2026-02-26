from logging import getLogger
from urllib.parse import quote
from abc import ABC, abstractmethod
from typing import List, Optional
from httpx import Client, AsyncClient, Response
from ..core.config import SmsConfig

_LOGGER = getLogger(__name__)


class MessagingError(Exception):
    """Custom exception for messaging operations."""

    def __init__(self, message: str, details: Optional[str] = None):
        self.message = message
        self.details = details
        super().__init__(self.message)

    def __str__(self):
        if self.details:
            return f"{self.message} Details: {self.details}"
        return self.message


class IMessagingClient(ABC):

    @abstractmethod
    def send_text_message(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> str:
        """
        Sends a text message using the given template to one or more phone numbers.

        Args:
          template: The message template string with placeholders.
          phone_numbers: A list of recipient phone numbers.
          **kwargs: Key-value pairs to fill in the template placeholders.

        Returns:
          str: Message ID of the sent SMS.

        Raises:
          MessagingError: If message sending fails.
        """
        raise NotImplementedError()

    @abstractmethod
    async def send_text_message_async(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> str:
        """
        Asynchronously sends a text message using the given template to one or more phone numbers.

        Args:
          template: The message template string with placeholders.
          phone_numbers: A list of recipient phone numbers.
          **kwargs: Key-value pairs to fill in the template placeholders.

        Returns:
          str: Message ID of the sent SMS.

        Raises:
          MessagingError: If message sending fails.
        """
        raise NotImplementedError()


class MessagingClient(IMessagingClient):

    def __init__(
        self, client: Client, async_client: AsyncClient, sms_settings: SmsConfig
    ) -> None:
        self._client = client
        self._async_client = async_client
        self._sms_settings = sms_settings

    def __build_send_url(self, template: str, numbers: List[str], **kwargs: str) -> str:
        message = SmsConfig.Templates.render(template, **kwargs)
        encoded_message = quote(message)
        encoded_numbers = quote(",".join(numbers))

        parts = [
            self._sms_settings.url.rstrip("/"),  # Avoid accidental double slashes
            f"/sendSMS?username={quote(self._sms_settings.user_name)}",
            f"&message={encoded_message}",
            f"&sendername={quote(self._sms_settings.sender_name)}",
            "&smstype=TRANS",
            f"&numbers={encoded_numbers}",
            f"&apikey={self._sms_settings.api_key}",
        ]
        final_url = "".join(parts)
        _LOGGER.debug("SMS send build URL: %s", final_url)
        return final_url

    def __handle_send_response(self, response: Response) -> str:
        msgid: Optional[str] = None
        invalid_numbers: Optional[str] = None

        try:
            data = response.json()
            for item in data:
                if "msgid" in item:
                    msgid = item["msgid"].strip() or None
                elif "invalidnumber" in item:
                    invalid_numbers = item["invalidnumber"]
        except Exception as e:
            raise MessagingError("Invalid response format", str(e)) from e

        if msgid:
            if invalid_numbers:
                _LOGGER.warning(
                    "Message sent successfully but some numbers were invalid: %s",
                    invalid_numbers,
                )
            return msgid

        error_message = "Message sending failed. No valid message ID returned."
        if invalid_numbers:
            error_message += f" Invalid numbers: {invalid_numbers}"
        raise MessagingError(error_message)

    def send_text_message(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> str:
        try:
            url = self.__build_send_url(template, phone_numbers, **kwargs)
            response = self._client.get(url)
            response.raise_for_status()
            return self.__handle_send_response(response)
        except Exception as exc:
            raise MessagingError("Failed to send SMS", str(exc)) from exc

    async def send_text_message_async(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> str:
        try:
            url = self.__build_send_url(template, phone_numbers, **kwargs)
            response = await self._async_client.get(url)
            response.raise_for_status()
            return self.__handle_send_response(response)
        except Exception as exc:
            raise MessagingError("Failed to send SMS", str(exc)) from exc
