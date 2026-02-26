from pydantic import Field
from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_429_TOO_MANY_REQUESTS,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....core.base import UniqueId, BaseCommandHandler
from ....core.constants import OTP_LENGHT, OTP_RESEND_INTERVAL
from ....data.models.verificationotp import VerificationOtp
from ....data.repository import Repository
from ....schemas.context import RequestContext
from ....schemas.commands import BaseCommand
from .phone_verify import PhoneVerifyResponse, send_opt_sms_task

_LOGGER = getLogger(__name__)


class PhoneVerifyResendCommand(BaseCommand):
    """
    Request body schema for resending OTP to a registered phone number.

    Attributes:
        dialcode (str): The international dialing code (default is "+91").
        phoneNumber (str): The user's phone number (without the dial code).
        requestId (str): Unique identifier of the previous OTP request.
    """

    dialcode: str = Field(
        default="+91", description="International dialing code. Defaults to '+91'."
    )
    phone_number: str = Field(
        ..., description="Phone number of the user (without dial code)."
    )
    request_id: UniqueId = Field(
        ..., description="Unique identifier of the previous OTP request."
    )

    @property
    def provider_key(self) -> str:
        """
        Returns a unique key by combining the dial code and phone number.

        The dial code is normalized by removing any leading '+' symbol,
        ensuring the result is a plain numeric string.

        Returns:
          str: Normalized concatenation of dial code and phone number.
        """
        return f"{self.dialcode.lstrip('+')}{self.phone_number}"


class PhoneVerifyResendCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        request_ctx: RequestContext,
        verification_otp_repo: Repository[VerificationOtp],
    ) -> None:
        self._request_ctx = request_ctx
        self._verification_otp_repo = verification_otp_repo

    async def handle(self, command: PhoneVerifyResendCommand) -> PhoneVerifyResponse:
        _LOGGER.debug("Handling VerifyPhoneResendCommand: %s", command)
        try:
            entity = await self._verification_otp_repo.get_by_id_async(
                command.request_id
            )
            if not entity or entity.get_provider_key() != command.provider_key:
                _LOGGER.debug(
                    "OTP resend failed: %s | providerKeys:%s",
                    (
                        "verification record not found"
                        if not entity
                        else "provider key mismatch"
                    ),
                    f"E:{entity.get_provider_key() if entity else 'N/A'}|C:{command.provider_key}",
                )
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="No OTP verification record found for the provided mobile number.",
                )

            if entity.resend_count and entity.resend_count >= entity.resend_limit:
                _LOGGER.debug(
                    "OTP resend limit exceeded. MaxAllowed: %d", entity.resend_limit
                )
                raise HTTPException(
                    status_code=HTTP_429_TOO_MANY_REQUESTS,
                    detail=(
                        f"You have reached the maximum number of OTP resend attempts. Please request a new OTP."
                        f"Maximum allowed attempts: {entity.resend_limit}."
                    ),
                )

            _LOGGER.debug(
                f"OTP resend allowed. Resend count = {entity.resend_count or 0}"
            )
            self.tasks.add_task(send_opt_sms_task, entity, True)

            return PhoneVerifyResponse(
                request_id=str(entity.id),
                otp=(entity.otp if not self._request_ctx.is_production else None),
                expired_at=entity.expired_at,
                resend_remains=(entity.resend_limit - (entity.resend_count or 0)),
                otp_length=OTP_LENGHT,
                otp_resend_interval=OTP_RESEND_INTERVAL,
            )

        except HTTPException as http_exc:
            raise http_exc

        except Exception as exc:
            _LOGGER.exception("Error occurred while resending verification OTP.")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "Unable to resend the OTP due to a system error. Please try again later.",
                    str(exc),
                ],
            )
