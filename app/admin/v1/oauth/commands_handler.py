from bson import ObjectId
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from starlette.status import (
    HTTP_423_LOCKED,
    HTTP_404_NOT_FOUND,
    HTTP_400_BAD_REQUEST,
    HTTP_429_TOO_MANY_REQUESTS,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from ....core.logging import get_logger
from ....core.base import BaseCommandHandler, UniqueId
from ....core.utils import datetime_now, from_utc, generate_otp, run_catching_async
from ....core.constants import (
    OTP_LENGHT,
    OTP_EXPIRE_MINUTES,
    OTP_RESEND_INTERVAL,
    ADMIN_ACCESS_ROLE_ID,
    MAX_LOGIN_FAILED_ACCESS,
)
from ....core.config import SmsConfig
from ....services.oauth import IOAuthService
from ....services.schemas.oauth import JwtPayload
from ....data.models.authtoken import AuthToken
from ....data.models.base import RemoteEnvironment
from ....data.models.verificationotp import VerificationOtp, OtpPurpose, OtpType
from ....data.models.user import (
    UserLogin,
    User,
    UserRole,
)
from ....schemas.context import RequestContext, UserContext
from ....core.utils import GenericResult
from ....schemas.enums import AuthProvider
from ....data.repository import Repository
from ....helpers.messaging import IMessagingClient
from ....container import initialize_container, resolve
from ....services.oauth import IOAuthService
from .commands import (
    VerifyPhoneCommand,
    VerifyPhoneResendCommand,
    VerifyPhoneSubmitCommand,
    RefreshTokenCommand,
)
from .responses import VerifyPhoneResponse, TokenResponse, SigninResponse


_LOGGER = get_logger(__name__)


async def _send_opt_sms_task(entity: VerificationOtp, resend: bool = False):
    try:
        container = initialize_container(True)
        messaging = resolve(IMessagingClient, container)

        result = await messaging.send_text_message_async(
            template=SmsConfig.Templates.OTP,
            phone_numbers=[str(entity.phone_number)],
            code=entity.otp,
        )

        dtnow = datetime_now()
        entity.otp_send_success = result.succeeded
        if not entity.otp_send_logs:
            entity.otp_send_logs = []
        entity.otp_send_logs.extend(result.messages or [])
        entity.otp_send_reference_id = result.data
        entity.modified_at = dtnow
        entity.modified_by = resolve(UserContext, container).identity

        if resend:
            entity.expired_at = dtnow + timedelta(minutes=OTP_EXPIRE_MINUTES)
            entity.resend_count = (entity.resend_count or 0) + 1

        verification_otp_repo = resolve(Repository[VerificationOtp], container)

        await verification_otp_repo.update_async(entity)

    except Exception as exc:
        _LOGGER.exception("Failed to send OTP via SMS.")
        error_messages = ["Failed to send OTP message.", str(exc)]

        if not entity.otp_send_logs:
            entity.otp_send_logs = []

        entity.otp_send_logs.extend(error_messages)

        if repo := locals().get("verification_otp_repo"):
            await run_catching_async(repo.update_async, entity)


class VerifyPhoneCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        request_ctx: RequestContext,
        user_repo: Repository[User],
        user_login_repo: Repository[UserLogin],
        verification_otp_repo: Repository[VerificationOtp],
    ) -> None:
        self._request_ctx = request_ctx
        self._user_repo = user_repo
        self._user_login_repo = user_login_repo
        self._verification_otp_repo = verification_otp_repo

    async def handle(self, command: VerifyPhoneCommand) -> VerifyPhoneResponse:
        try:

            pipeline = [
                {
                    "$match": {
                        UserLogin.Fields.DELETED: False,
                        UserLogin.Fields.IS_ACTIVE: True,
                        UserLogin.Fields.PROVIDER_KEY: command.provider_key,
                        UserLogin.Fields.PROVIDER_ID: AuthProvider.DEFAULT.value,
                    }
                },
                {
                    "$lookup": {
                        "from": UserRole.__collection__,
                        "localField": UserLogin.Fields.USER_ID,
                        "foreignField": UserRole.Fields.USER_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    UserRole.Fields.DELETED: False,
                                    UserRole.Fields.ROLE_ID: ADMIN_ACCESS_ROLE_ID,
                                }
                            },
                            {"$project": {UserRole.Fields.ID: 1}},
                        ],
                        "as": "accessRole",
                    }
                },
                {
                    "$unwind": {
                        "path": "$accessRole",
                        "preserveNullAndEmptyArrays": False,
                    }
                },
                {
                    "$lookup": {
                        "from": User.__collection__,
                        "localField": UserLogin.Fields.USER_ID,
                        "foreignField": User.Fields.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    User.Fields.DELETED: False,
                                    User.Fields.IS_ACTIVE: True,
                                }
                            },
                            {
                                "$project": {
                                    User.Fields.ID: 1,
                                    User.Fields.LOCKOUT_END_AT: 1,
                                    User.Fields.LOCKOUT_ENABLED: 1,
                                    User.Fields.ACCESS_FAILED_COUNT: 1,
                                }
                            },
                        ],
                        "as": "user",
                    }
                },
                {"$unwind": {"path": "$user", "preserveNullAndEmptyArrays": False}},
            ]

            _LOGGER.debug("Executing aggregation pipeline: %s", pipeline)
            cursor = self._user_login_repo.get_async_collection().aggregate(pipeline)
            entity = next(iter(await cursor.to_list()), None)
            if not entity:
                raise HTTPException(
                    status_code=HTTP_404_NOT_FOUND,
                    detail="No user found with the provided mobile number.",
                )

            if not (user := entity.get("user", {})):
                raise ValueError("User data is missing or invalid.")

            dtnow = datetime_now()
            if user.get(User.Fields.LOCKOUT_ENABLED, False):
                lockout_end_at = user.get(User.Fields.LOCKOUT_END_AT)
                if lockout_end_at and lockout_end_at > dtnow:
                    raise HTTPException(
                        status_code=HTTP_423_LOCKED,
                        detail=(
                            f"Your account has been temporarily locked due to multiple failed login attempts. "
                            + f"Access will be restored after: {from_utc(lockout_end_at)}."
                        ),
                    )

                _LOGGER.debug("Lockout End: %s | CurrentNow: %s", lockout_end_at, dtnow)

            user_id = user.get(User.Fields.ID)
            access_failed_count = user.get(User.Fields.ACCESS_FAILED_COUNT, 0)
            if access_failed_count >= MAX_LOGIN_FAILED_ACCESS:
                lockout_end_at = dtnow + timedelta(minutes=1)
                await self._user_repo.get_async_collection().update_one(
                    {User.Fields.ID: user_id},
                    {
                        "$set": {
                            User.Fields.LOCKOUT_ENABLED: True,
                            User.Fields.ACCESS_FAILED_COUNT: 0,
                            User.Fields.LOCKOUT_END_AT: lockout_end_at,
                            User.Fields.MODIFIED_AT: dtnow,
                            User.Fields.MODIFIED_BY: user_id,
                        },
                    },
                )

                raise HTTPException(
                    status_code=HTTP_423_LOCKED,
                    detail=(
                        f"Your account has been temporarily locked due to multiple failed login attempts. "
                        + f"Access will be restored after: {from_utc(lockout_end_at)}."
                    ),
                )

            verification_otp = VerificationOtp(
                _id=UniqueId(ObjectId()),
                type_id=OtpType.PHONE.value,
                purpose_id=OtpPurpose.AUTH.value,
                otp=generate_otp(OTP_LENGHT),
                dialcode=command.dialcode,
                phone_number=command.phone_number,
                request_environment=RemoteEnvironment.from_context(self._request_ctx),
                expired_at=(dtnow + timedelta(minutes=OTP_EXPIRE_MINUTES)),
                user_id=user_id,
                login_id=entity.get(UserLogin.Fields.ID),
                created_by=user_id,
            )

            await self._verification_otp_repo.insert_async(verification_otp)
            self.tasks.add_task(_send_opt_sms_task, verification_otp)
            await self._user_repo.get_async_collection().update_one(
                {User.Fields.ID: user_id},
                {
                    "$set": {
                        User.Fields.MODIFIED_AT: dtnow,
                        User.Fields.MODIFIED_BY: user_id,
                        User.Fields.LOCKOUT_ENABLED: False,
                        User.Fields.ACCESS_FAILED_COUNT: access_failed_count + 1,
                    },
                    "$unset": {User.Fields.LOCKOUT_END_AT: ""},
                },
            )

            return VerifyPhoneResponse(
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

        except HTTPException as http_exc:
            raise http_exc

        except Exception as exc:
            _LOGGER.exception("An error occurred while verifing phone.")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(
                    "An error occurred while verifing phone. Please try again later."
                    + str(exc),
                ),
            )


class VerifyPhoneResendCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        request_ctx: RequestContext,
        verification_otp_repo: Repository[VerificationOtp],
    ) -> None:
        self._request_ctx = request_ctx
        self._verification_otp_repo = verification_otp_repo

    async def handle(self, command: VerifyPhoneResendCommand) -> VerifyPhoneResponse:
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

            self.tasks.add_task(_send_opt_sms_task, entity, True)

            # Return success response
            return VerifyPhoneResponse(
                request_id=UniqueId(entity.id),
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
                detail=(
                    "Unable to resend the OTP due to a system error. Please try again later."
                    + str(exc)
                ),
            )


class VerifyPhoneSubmitCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        oauth: IOAuthService,
        request_ctx: RequestContext,
        verification_otp_repo: Repository[VerificationOtp],
    ) -> None:
        self._oauth = oauth
        self._request_ctx = request_ctx
        self._verification_otp_repo = verification_otp_repo

    async def handle(
        self, command: VerifyPhoneSubmitCommand
    ) -> GenericResult[SigninResponse]:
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
                return GenericResult.fail(
                    ["No OTP verification record found for the provided mobile number."]
                )

            dtnow = datetime_now()
            if entity.expired_at < dtnow:
                _LOGGER.debug(
                    "OTP expired | ExpireAt: %s | CurrentTime: %s",
                    entity.expired_at,
                    dtnow,
                )
                return GenericResult.fail(
                    [
                        "The OTP has expired. Please request a new OTP to continue.",
                        f"OTP was valid until: {entity.expired_at}.",
                    ]
                )

            if entity.otp != command.otp:
                _LOGGER.debug(
                    "OTP mismatch | Expected: %s | Provided: %s",
                    entity.otp,
                    command.otp,
                )
                return GenericResult.fail(
                    ["The OTP you entered is incorrect. Please try again."]
                )

            user_id = UniqueId(entity.user_id)
            login_id = UniqueId(entity.login_id)

            token_result = await self._oauth.create_authtoken_async(
                user_id=UniqueId(user_id), login_id=UniqueId(login_id)
            )

            if not token_result.succeeded or not token_result.data:
                return GenericResult.fail(token_result.messages)

            authtoken, token = token_result.data

            return GenericResult(
                succeeded=True,
                data=SigninResponse(
                    token=token,
                    user_id=user_id,
                    login_id=login_id,
                    token_expired_at=authtoken.token_expired_at,
                    refresh_token=authtoken.refresh_token,
                    refresh_token_expired_at=authtoken.refresh_token_expired_at,
                ),
            )

        except Exception as exc:
            _LOGGER.exception("Error occurred while verifying OTP.")
            return GenericResult.fail(
                [
                    "A system error occurred while verifying the OTP. Please try again later.",
                    str(exc),
                ]
            )


class RefreshTokenCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        oauth_service: IOAuthService,
        authtoken_repo: Repository[AuthToken],
    ) -> None:
        self._oauth_service = oauth_service
        self._authtoken_repo = authtoken_repo

    async def handle(
        self, command: RefreshTokenCommand
    ) -> GenericResult[TokenResponse]:
        """
        Handles refreshing the OAuth token.

        Args:
          command (RefreshTokenCommand): The command containing the current token.

        Returns:
          GenericResult[TokenResponse]: The result with the new token details or an error message.
        """
        try:
            # Decode the JWT token without verifying expiration
            is_valid_token, token_payload = self._oauth_service.decode_jwt_token(
                token=command.token, verify_exp=False
            )

            if not is_valid_token or not isinstance(token_payload, JwtPayload):
                return GenericResult.fail(
                    [
                        "JWT token validation failed. Ensure the token is correct and valid.",
                        str(token_payload),
                    ]
                )

            # Fetch the auth token from the repository
            authtoken = await self._authtoken_repo.get_by_id_async(
                token_payload.token_id, False
            )
            if not authtoken or not authtoken.is_active:
                return GenericResult.fail(
                    ["Invalid token. No matching token found in the system."]
                )

            # Validate the user associated with the token
            if authtoken.user_id != token_payload.user_id:
                return GenericResult.fail(
                    ["Invalid token. The user does not match. Please log in again."]
                )

            # Check token status and expiration
            datetime_now = datetime.now(timezone.utc)
            if datetime_now > authtoken.refresh_token_expired_at:
                return GenericResult.fail(
                    ["Your token is either inactive or expired. Please log in again."]
                )

            await self._authtoken_repo.get_async_collection().update_one(
                {AuthToken.Fields.ID: authtoken.id},
                {
                    "$set": {
                        AuthToken.Fields.MODIFIED_AT: datetime_now,
                        AuthToken.Fields.IS_ACTIVE: False,
                    }
                },
            )

            token_result = await self._oauth_service.create_authtoken_async(
                user_id=UniqueId(token_payload.user_id),
                login_id=UniqueId(authtoken.login_id),
                parent_id=UniqueId(authtoken.id),
            )
            if not token_result.succeeded or not token_result.data:
                return GenericResult.fail(token_result.messages)

            authtoken, token = token_result.data

            # Return the updated token response
            return GenericResult(
                succeeded=True,
                data=TokenResponse(
                    token=token,
                    token_expired_at=authtoken.token_expired_at,
                    refresh_token=authtoken.refresh_token,
                    refresh_token_expired_at=authtoken.refresh_token_expired_at,
                ),
            )

        except Exception as e:
            return GenericResult.fail(
                [
                    "An error occurred while refreshing the token. Please try again later.",
                    str(e),
                ]
            )
