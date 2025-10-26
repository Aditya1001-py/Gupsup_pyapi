from urllib.parse import quote
from abc import ABC, abstractmethod
from typing import List, Optional
from httpx import Client, AsyncClient, Response

from ..core.config import SmsSettings
from ..core.logging import get_logger
from ..dtos.common import GenericResult, GenericResult


_LOGGER = get_logger(__name__)


class IMessagingClient(ABC):

    @abstractmethod
    def send_text_message(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> GenericResult[str]:
        """
        Sends a text message using the given template to one or more phone numbers.

        Args:
          template: The message template string with placeholders.
          phone_numbers: A list of recipient phone numbers.
          **kwargs: Key-value pairs to fill in the template placeholders.

        Returns:
          A GenericResult containing the message ID or error.
        """
        raise NotImplementedError()

    @abstractmethod
    async def send_text_message_async(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> GenericResult[str]:
        """
        Asynchronously sends a text message using the given template to one or more phone numbers.

        Args:
          template: The message template string with placeholders.
          phone_numbers: A list of recipient phone numbers.
          **kwargs: Key-value pairs to fill in the template placeholders.

        Returns:
          A GenericResult containing the message ID or error.
        """
        raise NotImplementedError()


class MessagingClient(IMessagingClient):

    def __init__(
        self, client: Client, async_client: AsyncClient, sms_settings: SmsSettings
    ) -> None:
        self._client = client
        self._async_client = async_client
        self._sms_settings = sms_settings

    def _build_send_url(self, template: str, numbers: List[str], **kwargs: str) -> str:
        message = SmsSettings.Templates.render(template, **kwargs)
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

    def _handle_send_response(self, response: Response) -> GenericResult[str]:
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
            return GenericResult.fail(["Invalid response format", str(e)])

        if msgid:
            message = "Message sent successfully."
            if invalid_numbers:
                message += (
                    f" However, the following numbers were invalid: {invalid_numbers}"
                )
            return GenericResult(succeeded=True, messages=[message], data=msgid)

        message = "Message sending failed. No valid message ID returned."
        if invalid_numbers:
            message += f" Invalid numbers: {invalid_numbers}"
        return GenericResult.fail([message])

    def send_text_message(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> GenericResult[str]:
        try:
            url = self._build_send_url(template, phone_numbers, **kwargs)
            response = self._client.get(url)
            response.raise_for_status()
            return self._handle_send_response(response)
        except Exception as exc:
            _LOGGER.exception("Failed to send SMS.")
            return GenericResult.fail(["Failed to send SMS.", str(exc)])

    async def send_text_message_async(
        self, template: str, phone_numbers: List[str], **kwargs: str
    ) -> GenericResult[str]:
        try:
            url = self._build_send_url(template, phone_numbers, **kwargs)
            response = await self._async_client.get(url)
            response.raise_for_status()
            return self._handle_send_response(response)
        except Exception as exc:
            _LOGGER.exception("Failed to send SMS.")
            return GenericResult.fail(["Failed to send SMS.", str(exc)])
