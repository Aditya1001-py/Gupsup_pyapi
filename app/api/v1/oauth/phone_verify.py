from typing import Optional
from datetime import datetime, timedelta
from fastapi import HTTPException
from pydantic import Field
from logging import getLogger
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

from ....container import initialize_container, resolve
from ....core.base import BaseCommandHandler, UniqueId
from ....core.config import SmsConfig
from ....core.constants import (
    OTP_LENGHT,
    OTP_RESEND_INTERVAL,
    OTP_EXPIRE_MINUTES,
    PLAY_CONSOLE_TEST_PHONE_OTP,
    PLAY_CONSOLE_TEST_PHONE_NUMBER,
)
from ....core.utils import datetime_now, generate_otp, run_catching_async
from ....data.models.base import RequestEnvironment
from ....data.models.user import User, UserLogin
from ....data.models.verificationotp import VerificationOtp, OtpType, OtpPurpose
from ....data.repository import Repository
from ....helpers.messaging import IMessagingClient
from ....schemas.commands import BaseCommand
from ....schemas.base import CampaignTrackingModel
from ....schemas.context import RequestContext, UserContext
from ....schemas.responses import BaseResponse

_LOGGER = getLogger(__name__)


class PhoneVerifyCommand(BaseCommand):
    """
    Request body schema for authenticating a user via phone number.

    Attributes:
        dialcode (str): The international dialing code (default is "+91").
        phoneNumber (str): The user's phone number (excluding the dial code).
    """

    dialcode: str = Field(
        default="+91", description="International dialing code. Defaults to '+91'."
    )
    phone_number: str = Field(
        ..., description="Phone number of the user (without dial code)."
    )
    referral_code: Optional[str] = Field(
        default=None, description="Referral code used during OTP request, if any."
    )
    campaign: Optional[CampaignTrackingModel] = Field(
        default=None, description="Campaign tracking information."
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


class PhoneVerifyResponse(BaseResponse):
    """
    Represents the response returned upon a successful phone-based sign-in.
    """

    request_id: str = Field(
        ..., description="Unique identifier for the phone sign-in request."
    )
    otp: Optional[str] = Field(
        default=None,
        description="One-time password sent to the user's phone. May be null in production environments.",
    )
    expired_at: datetime = Field(
        ..., description="Timestamp (UTC) indicating when the OTP will expire."
    )
    resend_remains: int = Field(
        default=3, description="Number of allowed OTP resend attempts remaining."
    )
    otp_length: int = Field(
        default=6, description="Length of the one-time password (OTP)."
    )
    otp_resend_interval: int = Field(
        default=30,
        description="Minimum time interval in seconds before the OTP can be resent.",
    )


async def send_opt_sms_task(entity: VerificationOtp, resend: bool = False):
    try:
        container = initialize_container(True)
        messaging = resolve(IMessagingClient, container)
        verification_otp_repo = resolve(Repository[VerificationOtp], container)

        result = await messaging.send_text_message_async(
            template=SmsConfig.Templates.OTP,
            phone_numbers=[str(entity.phone_number)],
            code=entity.otp,
        )

        now = datetime_now()
        entity.otp_send_success = True if result else False
        if not entity.otp_send_logs:
            entity.otp_send_logs = []
        entity.otp_send_logs.append(
            "OTP sent successfully via SMS with reference ID: " + str(result)
        )
        entity.otp_send_reference_id = result
        entity.updated_at = now
        entity.updated_by = resolve(UserContext, container).id

        if resend:
            entity.expired_at = now + timedelta(minutes=OTP_EXPIRE_MINUTES)
            entity.resend_count = (entity.resend_count or 0) + 1

        await verification_otp_repo.update_async(entity)

    except Exception as exc:
        _LOGGER.exception("Failed to send OTP via SMS.")
        error_messages = ["Failed to send OTP message.", str(exc)]

        entity.otp_send_success = False
        if not entity.otp_send_logs:
            entity.otp_send_logs = []

        entity.otp_send_logs.append(" | ".join(error_messages))
        if repo := locals().get("verification_otp_repo"):
            await run_catching_async(repo.update_async, entity)


class PhoneVerifyCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        request_ctx: RequestContext,
        user_repo: Repository[User],
        user_login_repo: Repository[UserLogin],
        verification_otp_repo: Repository[VerificationOtp],
    ) -> None:
        self._request_ctx = request_ctx
        self._user_ctx = UserContext.guest_context()
        self._user_repo = user_repo
        self._user_login_repo = user_login_repo
        self._verification_otp_repo = verification_otp_repo

    def __generate_otp(self, phone_number: str) -> str:
        otp = (
            PLAY_CONSOLE_TEST_PHONE_OTP
            if phone_number == PLAY_CONSOLE_TEST_PHONE_NUMBER
            else generate_otp(OTP_LENGHT)
        )
        return str(otp)[:OTP_LENGHT]

    async def handle(self, command: PhoneVerifyCommand) -> PhoneVerifyResponse:
        try:
            now = datetime_now()
            verification_otp = VerificationOtp(
                _id=UniqueId(),
                type_id=OtpType.PHONE.value,
                purpose_id=OtpPurpose.AUTH.value,
                otp=self.__generate_otp(command.phone_number),
                dialcode=command.dialcode,
                phone_number=command.phone_number,
                request_environment=RequestEnvironment.from_context(self._request_ctx),
                expired_at=(now + timedelta(minutes=OTP_EXPIRE_MINUTES)),
                created_by=self._user_ctx.id,
                referral_code=command.referral_code,
                campaign=command.campaign,
            )

            await self._verification_otp_repo.insert_async(verification_otp)
            self.tasks.add_task(send_opt_sms_task, verification_otp)

            return PhoneVerifyResponse(
                request_id=str(verification_otp.id),
                otp=(
                    verification_otp.otp
                    if not self._request_ctx.is_production
                    else None
                ),
                expired_at=verification_otp.expired_at,
                resend_remains=verification_otp.resend_limit,
                otp_length=OTP_LENGHT,
                otp_resend_interval=OTP_RESEND_INTERVAL,
            )

        except Exception as exc:
            _LOGGER.exception("An error occurred while verifing phone.")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An error occurred while verifing phone. Please try again later.",
                    str(exc),
                ],
            )
