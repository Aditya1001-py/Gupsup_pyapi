from pydantic import Field
from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_400_BAD_REQUEST,
    HTTP_429_TOO_MANY_REQUESTS,
)

from ....core.base import BaseCommandHandler, UniqueId
from ....core.utils import datetime_now
from ....data.models.base import RequestEnvironment
from ....data.models.user import User
from ....data.models.verificationotp import VerificationOtp
from ....data.repository import Repository
from ....schemas.context import RequestContext
from ....schemas.enums import AuthProvider
from ....schemas.commands import BaseCommand
from ....services.oauth import IOAuthService
from .base import TokenResponse


_LOGGER = getLogger(__name__)


class PhoneVerifySubmitCommand(BaseCommand):
    """
    Request body schema for verifying an OTP sent to a registered phone number.

    Attributes:
        otp (str): One-Time Password sent to the user's phone number.
        dialcode (str): The international dialing code (default is "+91").
        phoneNumber (str): The user's phone number (without the dial code).
        requestId (str): Unique identifier of the previous OTP request.
    """

    otp: str = Field(
        ..., description="One-Time Password sent to the user's phone number."
    )
    request_id: str = Field(
        ..., description="Unique identifier of the previous OTP request."
    )
    dialcode: str = Field(
        default="+91", description="International dialing code. Defaults to '+91'."
    )
    phone_number: str = Field(
        ..., description="Phone number of the user (without dial code)."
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


class PhoneVerifySubmitResponse(TokenResponse):
    """Response schema for successful phone verification, including token data and user identifiers."""

    user_id: str = Field(
        ..., description="Unique identifier of the authenticated user."
    )
    login_id: str = Field(
        ..., description="Unique identifier of the current login session."
    )


class PhoneVerifySubmitCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        oauth: IOAuthService,
        request_ctx: RequestContext,
        user_repo: Repository[User],
        verification_otp_repo: Repository[VerificationOtp],
    ) -> None:
        self._oauth = oauth
        self._request_ctx = request_ctx
        self._user_repo = user_repo
        self._verification_otp_repo = verification_otp_repo

    async def handle(
        self, command: PhoneVerifySubmitCommand
    ) -> PhoneVerifySubmitResponse:
        _LOGGER.debug("Handling VerifyPhoneSubmitCommand: %s", command)

        try:
            entity = await self._verification_otp_repo.get_by_id_async(
                command.request_id
            )

            if not entity or entity.get_provider_key() != command.provider_key:
                _LOGGER.debug(
                    "OTP verification failed: %s | providerKeys: %s",
                    "invalid request id" if not entity else "provider key mismatch",
                    f"E:{entity.get_provider_key() if entity else 'N/A'}|C:{command.provider_key}",
                )
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="No OTP verification record found for the provided mobile number.",
                )

            if entity.is_banned:
                _LOGGER.debug(
                    "OTP verification banned | Attempts: %s",
                    entity.verify_attempts,
                )
                raise HTTPException(
                    status_code=HTTP_429_TOO_MANY_REQUESTS,
                    detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
                )

            if entity.is_verified:
                _LOGGER.debug("OTP already verified at %s", entity.verified_at)
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="This OTP has already been verified.",
                )

            now = datetime_now()
            if entity.expired_at < now:
                _LOGGER.debug(
                    "OTP expired | ExpireAt: %s | CurrentTime: %s",
                    entity.expired_at,
                    now,
                )
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail=f"The OTP has expired. OTP was valid until {entity.expired_at}.",
                )

            if entity.otp != command.otp:
                _LOGGER.debug(
                    "OTP mismatch | Expected: %s | Provided: %s",
                    entity.otp,
                    command.otp,
                )
                entity.verify_attempts = (entity.verify_attempts or 0) + 1
                entity.updated_at = now
                entity.updated_by = entity.created_by
                await self._verification_otp_repo.update_async(entity)
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail="The OTP you entered is incorrect.",
                )

            entity.verified_at = now
            entity.verify_attempts = (entity.verify_attempts or 0) + 1
            entity.verify_environment = RequestEnvironment.from_context(
                self._request_ctx
            )
            entity.updated_at = now
            entity.updated_by = entity.created_by
            await self._verification_otp_repo.update_async(entity)
            login_exists = await self._oauth.get_login_async(
                provider=AuthProvider.DEFAULT, provider_key=command.provider_key
            )
            if not login_exists:
                user_doc = await self._user_repo.get_async_collection().find_one(
                    {User.F.PHONE_NUMBER: command.phone_number, User.F.DELETED: False},
                    {User.F.ID: 1},
                )

                if user_doc and (user_id := user_doc.get(User.F.ID)):
                    login_id = await self._oauth.add_login_async(
                        user_id=UniqueId(user_id),
                        provider=AuthProvider.DEFAULT,
                        provider_key=command.provider_key,
                    )
                else:
                    user_id, login_id = await self._oauth.signup_async(
                        provider=AuthProvider.DEFAULT,
                        provider_key=command.provider_key,
                        name="Guest User",
                        dialcode=command.dialcode,
                        phone_number=command.phone_number,
                        referral_code=entity.referral_code,
                        campaign=entity.campaign,
                        check_provider=False,
                    )
                    await self._wallet_service.create_wallet_async(user_id, user_id)
            else:
                login_id, user_id = login_exists

            authtoken, token = await self._oauth.create_authtoken_async(
                user_id=user_id, login_id=login_id
            )

            return PhoneVerifySubmitResponse(
                token=token,
                token_expires_at=authtoken.token_expires_at,
                refresh_token=authtoken.refresh_token,
                refresh_token_expires_at=authtoken.refresh_token_expires_at,
                user_id=str(user_id),
                login_id=str(login_id),
            )

        except HTTPException:
            raise

        except Exception as exc:
            _LOGGER.exception("Error occurred while verifying OTP.")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An error occurred while verifying the OTP. Please try again later.",
                    str(exc),
                ],
            )
