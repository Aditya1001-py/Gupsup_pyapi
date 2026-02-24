from abc import ABC, abstractmethod
from bson import ObjectId
from google.api.auth_pb2 import AuthProvider
from jose import jwt, ExpiredSignatureError, JWTError
from typing import List, Optional, Tuple, Union
from datetime import datetime, timezone, timedelta

from ..core.base import UniqueId
from ..data.repository import Repository
from ..data.models.base import RemoteEnvironment, ExtendedAttributeType
from ..data.models.user import (
    User,
    UserClaim,
    UserLogin,
    UserRole,
    UserExtendedAttribute,
)
from ..data.models.appsetting import AppSetting, AppSettingKeys
from ..data.models.claim import Claim
from ..data.models.authtoken import AuthToken
from ..data.models.role import Role, RoleClaim
from ..core.logging import get_logger
from ..core.config import JWTConfig, Settings
from ..core.utils import generate_str, ensure_valid_id
from ..core.utils import GenericResult
from ..schemas.context import RequestContext, UserContext
from ..core.constants import SUBSCRIBER_ROLE_ID
from ..core.cache import CacheKey, ICacheStore
from .locker import ILockerService, LOCK_KEY_PREFIXES
from .schemas.oauth import (
    JwtPayload,
    GoogleCredentialResult,
    GetLoginResult,
    LoginResult,
    SignupResult,
)

from abc import ABC, abstractmethod
from typing import Optional, Tuple, Union, List


_LOGGER = get_logger(__name__)


class IOAuthService(ABC):
    """
    Interface for OAuth service providing authentication, JWT handling,
    user login/signup, and credential retrieval for OAuth providers.
    """

    @abstractmethod
    def decode_jwt_token(
        self, token: str, verify_exp: bool = True
    ) -> Tuple[bool, Union[JwtPayload, str]]:
        """
        Decode and optionally verify a JWT token.

        Args:
          token (str): The JWT token string.
          verify_exp (bool): Whether to verify token expiration. Default is True.

        Returns:
          Tuple[bool, Union[JwtPayload, str]]: (is_valid, payload or error message)
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_google_credential(self) -> GenericResult[GoogleCredentialResult]:
        """
        Retrieve OAuth credentials for Google login.

        Returns:
          GenericResult containing GoogleCredentialResult.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_login_async(
        self, provider: AuthProvider, provider_key: str
    ) -> GenericResult[GetLoginResult]:
        """
        Fetch login info by provider and provider key.

        Args:
          provider (AuthProvider): The OAuth provider.
          provider_key (str): The unique key associated with the provider.

        Returns:
          GenericResult containing GetLoginResult.
        """
        raise NotImplementedError()

    @abstractmethod
    async def create_authtoken_async(
        self, user_id: UniqueId, login_id: UniqueId, parent_id: Optional[UniqueId] = None
    ) -> GenericResult[Tuple[AuthToken, str]]:
        """
        Generate an auth token and refresh token for a user.

        Args:
          user_id (str): The unique user ID.
          login_id (str): The login record ID.
          parent_id (Optional[str]): Optional parent ID for account hierarchy.

        Returns:
          GenericResult containing (AuthToken, refresh_token).
        """
        raise NotImplementedError()

    @abstractmethod
    async def login_async(
        self, login_id: UniqueId, user_id: UniqueId
    ) -> GenericResult[LoginResult]:
        """
        Perform login using existing login ID and user ID.

        Args:
          login_id (str): The login record ID.
          user_id (str): The user ID.

        Returns:
          GenericResult containing LoginResult.
        """
        raise NotImplementedError()

    @abstractmethod
    async def signup_async(
        self,
        provider: AuthProvider,
        provider_key: str,
        name: Optional[str] = None,
        email_id: Optional[str] = None,
        email_verified: bool = False,
        dialcode: Optional[str] = None,
        phone_number: Optional[str] = None,
        username: Optional[str] = None,
        referral_code: Optional[str] = None,
        check_provider: bool = True,
    ) -> GenericResult[SignupResult]:
        """
        Register a new user via OAuth or phone/email-based signup.

        Args:
          provider (AuthProvider): The provider used (e.g., Google, Internal).
          provider_key (str): Unique ID from provider or phone/email.
          name (Optional[str]): Full name of the user.
          email_id (Optional[str]): Email address.
          email_verified (bool): Whether the email is verified.
          dialcode (Optional[str]): Dialing code for phone.
          phone_number (Optional[str]): User's phone number.
          username (Optional[str]): Optional username.
          referral_code (Optional[str]): Referral code if applicable.
          check_provider (bool): Whether to validate provider uniqueness.

        Returns:
          GenericResult containing SignupResult.
        """
        raise NotImplementedError()

    @abstractmethod
    async def validate_jwt_async(self, token: str) -> GenericResult[UserContext]:
        """
        Validate a JWT token and return the associated UserContext.

        Args:
          token (str): JWT access token.

        Returns:
          GenericResult containing UserContext if valid.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_claims_async(self, user_id: UniqueId) -> GenericResult[List[str]]:
        """
        Retrieve all claims/permissions assigned to a user.

        Args:
          user_id (str): The user's ID.

        Returns:
          GenericResult containing a list of permission strings.
        """
        raise NotImplementedError()


class OAuthService(IOAuthService):

    def __init__(
        self,
        settings: Settings,
        jwt_config: JWTConfig,
        request_ctx: RequestContext,
        lock_service: ILockerService,
        cache_store: ICacheStore,
        user_repo: Repository[User],
        setting_repo: Repository[AppSetting],
        authtoken_repo: Repository[AuthToken],
        userlogin_repo: Repository[UserLogin],
        userrole_repo: Repository[UserRole],
        user_attribute_repo: Repository[UserExtendedAttribute],
    ) -> None:

        self._settings = settings
        self._jwt_config = jwt_config
        self._request_ctx = request_ctx
        self._lock_service = lock_service
        self._cache_store = cache_store
        self._setting_repo = setting_repo
        self._user_repo = user_repo
        self._authtoken_repo = authtoken_repo
        self._userlogin_repo = userlogin_repo
        self._userrole_repo = userrole_repo
        self._user_attribute_repo = user_attribute_repo

    # region Utilities

    def _encode_jwt_token(self, payload: JwtPayload) -> str:
        """
        Encodes a payload into a JWT token.

        This method generates a signed JWT token by encoding the provided payload.
        The payload is converted into a dictionary before encoding and is signed using
        the configured secret key and algorithm.

        Args:
          payload (JwtPayload):
            The payload containing claims to be included in the JWT.

        Returns:
          str: A signed JWT token string.

        Raises:
          Exception: If encoding fails due to invalid payload or configuration issues.

        Notes:
          - The `JwtPayload` object must provide a `to_dict` method for serialization.
          - Relies on `self._app_config.jwt_secret` and `self._app_config.jwt_algorithm`
            for token signing.
        """
        return jwt.encode(
            claims=payload.to_dict(),
            key=self._jwt_config.secret,
            algorithm=self._jwt_config.algorithm,
        )

    async def _get_current_user(
        self, user_id: UniqueId, login_id: UniqueId
    ) -> GenericResult[UserContext]:
        """Retrieves the current user from cache or database based on the provided user ID."""
        if not user_id:
            return GenericResult.fail(
                ["User ID is required to retrieve user information."]
            )

        if not login_id:
            return GenericResult.fail(
                ["Login ID is required to retrieve user information."]
            )

        try:
            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{User.__name__}:byid:{{0}}:context",
                    prefixes=[
                        f"{User.__name__}:byid:{{0}}:",
                        f"{User.__name__}:byid:{{0}}:context",
                    ],
                ),
                user_id,
            )

            # Attempt to retrieve user from cache
            if not (current_user := await self._cache_store.get_async(cache_key)):
                user = await self._user_repo.get_by_id_async(user_id, False)
                userlogin = await self._userlogin_repo.get_by_id_async(login_id, False)

                # Ensure that user and userlogin exist and are active
                if not (user and user.is_active and userlogin and userlogin.is_active):
                    raise ValueError("The user account is inactive or does not exist.")

                current_user = UserContext(
                    id=user_id,
                    login_id=login_id,
                    username=user.username,
                    provider=userlogin.provider,
                    provider_key=userlogin.provider_key,
                    first_name=user.first_name,
                    last_name=user.last_name,
                    dialcode=user.dialcode,
                    phone_number=user.phone_number,
                    email_id=user.email_id,
                )
                current_user.display_name = user.display_name
                await self._cache_store.set_async(cache_key, current_user)

            return GenericResult(succeeded=True, data=current_user)

        except Exception as e:
            _LOGGER.exception("An error occurred while retrieving user details.")
            return GenericResult.fail(
                ["An error occurred while retrieving user details.", str(e)]
            )

    # endregion

    # region Methods

    def decode_jwt_token(
        self, token: str, verify_exp: bool = True
    ) -> Tuple[bool, Union[JwtPayload, str]]:
        """
        Decodes a JWT token and optionally verifies its expiration.

        This method attempts to decode a provided JWT using the configured secret
        and algorithm. If successful, it validates the token and maps the payload
        into a JwtPayload object. The function also handles common exceptions
        like expiration or invalid tokens.

        Args:
          token (str): The JWT string to decode and validate.
          verify_exp (bool, optional):
            Whether to verify the token's expiration (`exp`) claim.
            Defaults to True.

        Returns:
          Tuple[bool, Union[JwtPayload, str]]:
            - bool: Indicates whether the token is valid.
            - Union[JwtPayload, str]:
              - On success: A JwtPayload object containing the decoded token data.
              - On failure: An error message explaining why validation failed.

        Exceptions Handled:
          - ExpiredSignatureError: The token's expiration time has passed.
          - JWTError: The token's signature is invalid or the token is malformed.
          - Exception: Any other unexpected error encountered during decoding.
        """
        try:
            decoded_payload = jwt.decode(
                token=token,
                key=self._jwt_config.secret,
                algorithms=[self._jwt_config.algorithm],
                options={"verify_exp": verify_exp},
            )
            payload = JwtPayload.from_dict(decoded_payload)
            _LOGGER.debug("Parsed JwtPayload: %s", payload.to_dict())

            return True, payload

        except ExpiredSignatureError:
            _LOGGER.warning("JWT token has expired.")
            return False, "The token has expired. Please log in again to continue."

        except JWTError as jwt_error:
            _LOGGER.warning("Invalid JWT token: %s", str(jwt_error))
            return (
                False,
                "The token provided is invalid. Ensure you are using a valid token.",
            )

        except Exception as exc:
            _LOGGER.exception("Unexpected error while decoding JWT token.")
            return (
                False,
                f"An unexpected error occurred while validating the token: {str(exc)}",
            )

    async def get_google_credential(self) -> GenericResult[GoogleCredentialResult]:
        """
        Retrieves Google OAuth credentials from the settings repository.

        This method queries the settings collection to retrieve active and non-deleted
        Google OAuth-related configuration settings. It maps the retrieved settings
        to a `GoogleCredentialResult` object, ensuring all necessary credentials, such
        as the web client ID, are present.

        Returns:
          GenericResult[GoogleCredentialResult]: A result object containing the Google credentials
          if the operation is successful. The `data` field includes a `GoogleCredentialResult`
          object with the credentials.

        Raises:
          ValueError:
            If no web client ID is found in the retrieved settings.
          Exception:
            If an error occurs while retrieving or processing the settings.

        Notes:
          - Settings are filtered by group (`AppSettingKeys.GoogleOAuth._GROUP`),
            active state (`IS_ACTIVE=True`), and deletion status (`DELETED=False`).
          - The method requires the following keys to function correctly:
            - `AppSettingKeys.GoogleOAuth.WEB_CLIENT_ID`
            - `AppSettingKeys.GoogleOAuth.ANDROID_CLIENT_ID`
            - `AppSettingKeys.GoogleOAuth.REQUEST_SCOPE` (optional, appends values).
          - The `GoogleCredentialResult` object must provide properties such as
            `web_client_id`, `android_client_id`, and `request_scope` for mapping.
        """
        try:
            cursor = self._setting_repo.get_async_collection().find(
                {
                    AppSetting.Fields.SETTING_GROUP: AppSettingKeys.GoogleOAuth._GROUP,
                    AppSetting.Fields.DELETED: False,
                    AppSetting.Fields.IS_ACTIVE: True,
                },
                {
                    AppSetting.Fields.ID: 1,
                    AppSetting.Fields.SETTING_KEY: 1,
                    AppSetting.Fields.SETTING_VALUE: 1,
                    AppSetting.Fields.ENVIRONMENT_TYPE_ID: 1,
                },
            )
            entities = await cursor.to_list(None)
            credential = GoogleCredentialResult()

            for ent in entities:
                setting_key = ent.get(AppSetting.Fields.SETTING_KEY)
                setting_value = ent.get(AppSetting.Fields.SETTING_VALUE, "").strip()

                match setting_key:
                    case AppSettingKeys.GoogleOAuth.WEB_CLIENT_ID:
                        credential.web_client_id = setting_value
                    case AppSettingKeys.GoogleOAuth.ANDROID_CLIENT_ID:
                        credential.android_client_id = setting_value
                    case AppSettingKeys.GoogleOAuth.REQUEST_SCOPE if setting_value:
                        credential.request_scope.append(setting_value)

            if not credential.web_client_id:
                raise ValueError(
                    "Web client ID is missing in the settings. Please configure it."
                )

            return GenericResult(succeeded=True, data=credential)

        except Exception as e:
            return GenericResult.fail(
                ["An error occurred while fetching Google OAuth credentials.", str(e)]
            )

    async def get_login_async(
        self, provider: AuthProvider, provider_key: str
    ) -> GenericResult[GetLoginResult]:
        """
        Retrieves the login information for a user based on the provided authentication provider and provider key.

        This method queries the database to find the user's login details for the specified
        authentication provider (e.g., Google, Facebook) using the provider's unique key.
        If a matching user is found, it returns the user ID and login ID. If no matching user
        is found, it returns a result indicating the login information is unavailable.

        Args:
          provider (AuthProvider): The authentication provider (e.g., Google, Facebook).
          provider_key (str): The unique key associated with the provider (e.g., the user's Google ID).

        Returns:
          GenericResult[GetLoginResult]: A result containing the login details if available, or a failure message.
        """

        try:

            if not provider or not provider_key:
                raise ValueError(
                    "AuthProvider and ProviderKey are required and cannot be empty. Please provide valid inputs."
                )

            entity = await self._userlogin_repo.get_async_collection().find_one(
                {
                    UserLogin.Fields.PROVIDER_ID: provider.value,
                    UserLogin.Fields.PROVIDER_KEY: provider_key,
                    UserLogin.Fields.DELETED: False,
                    UserLogin.Fields.IS_ACTIVE: True,
                },
                {UserLogin.Fields.ID: 1, UserLogin.Fields.USER_ID: 1},
            )
            result = GetLoginResult()
            if not entity:
                return GenericResult(succeeded=True, data=result)

            result.user_id = entity.get(UserLogin.Fields.USER_ID)
            result.login_id = entity.get(UserLogin.Fields.ID)
            result.is_available = True

            return GenericResult(succeeded=True, data=result)

        except Exception as e:
            return GenericResult.fail(
                [
                    "An unexpected error occurred while retrieving user login data. Please try again later.",
                    str(e),
                ]
            )

    async def create_authtoken_async(
        self, user_id: str, login_id: str, parent_id: Optional[str] = None
    ) -> GenericResult[Tuple[AuthToken, str]]:
        """
        Creates a new authentication token for a user.

        Args:
          user_id (str): Unique identifier of the user.
          login_id (str): Identifier for the login session.
          parent_id (Optional[str], optional): Parent token ID, if applicable.

        Returns:
          GenericResult[Tuple[AuthToken, str]]: A result object containing:
            - AuthToken: The created authentication token.
            - str: The generated JWT token.
            On failure, returns an error message.
        """

        try:
            token_id = str(ObjectId())
            payload = JwtPayload(
                user_id=user_id,
                token_id=token_id,
                expiry=self._jwt_settings.token_expiry
            )
            token = self._encode_jwt_token(payload=payload)

            datetime_now = datetime.now(timezone.utc)
            refresh_token_expiry = datetime_now + self._jwt_settings.refresh_token_expiry
            authtoken = AuthToken(
                id=token_id,  # type: ignore
                user_id=user_id,
                login_id=login_id,
                parent_id=parent_id,
                token_expired_at=payload.exp,
                refresh_token=generate_str(48),
                refresh_token_expired_at=refresh_token_expiry,
                remote_environment=RemoteEnvironment.from_context(self._request_ctx),
                created_at=datetime_now,
            )
            await self._authtoken_repo.insert_async(entity=authtoken)

            return GenericResult(succeeded=True, data=(authtoken, token))

        except Exception as e:
            return GenericResult.fail(
                [
                    "Failed to create authentication token. Please try again later.",
                    str(e),
                ]
            )

    async def login_async(
        self, login_id: str, user_id: str
    ) -> GenericResult[LoginResult]:
        """
        Authenticates the user and generates a JWT token and refresh token for a successful login.

        This method attempts to authenticate the user by verifying the provided user ID, ensuring that the
        user account is active, and generating a JWT token for the session. If successful, it returns the
        login tokens including the JWT token, refresh token, and their respective expiration times.

        Args:
          login_id (str): The login identifier for the user (e.g., email or username).
          user_id (str): The unique user ID associated with the user trying to log in.

        Returns:
          GenericResult[LoginResult]: A result containing the login details including the token and expiration times
            if successful, or an error message if login fails.
        """
        ensure_valid_id(login_id, "LoginId")
        ensure_valid_id(user_id, "UserId")

        try:

            user = await self._user_repo.get_by_id_async(
                id=user_id, include_deleted=False
            )
            if not user:
                return GenericResult.fail(
                    [
                        f"No user found with the provided user ID[{user_id}]. Please check the ID and try again."
                    ]
                )

            if not user.is_active:
                return GenericResult.fail(
                    [
                        "Your account is currently inactive. Please contact support for assistance."
                    ]
                )

            token_result = await self.create_authtoken_async(user_id, login_id)
            if not token_result.succeeded or token_result.data is None:
                return GenericResult.fail(token_result.messages)

            authtoken, token = token_result.data

            return GenericResult(
                succeeded=True,
                data=LoginResult(
                    token=token,
                    token_expired_at=authtoken.token_expired_at,
                    refresh_token=authtoken.refresh_token,
                    refresh_token_expired_at=authtoken.refresh_token_expired_at,
                ),
            )

        except Exception as e:
            return GenericResult.fail(
                [
                    "An unexpected error occurred during the login process. Please try again later.",
                    str(e),
                ]
            )

    async def signup_async(
        self,
        provider: AuthProvider,
        provider_key: str,
        name: Optional[str] = None,
        email_id: Optional[str] = None,
        email_verified: bool = False,
        dialcode: Optional[str] = None,
        phone_number: Optional[str] = None,
        username: Optional[str] = None,
        referral_code: Optional[str] = None,
        check_provider: bool = True,
    ) -> GenericResult[SignupResult]:
        """
        Asynchronously handles the user signup process by validating the provided provider information, checking for
        the existence of the user, and creating new user data if validation passes.

        Args:
          provider (AuthProvider): The authentication provider used for the signup (e.g., Google, Facebook, etc.).
          provider_key (str): The unique identifier for the user from the authentication provider.
          name (Optional[str]): The user's full name (first and last).
          email_id (Optional[str]): The user's email address.
          email_verified (bool): Whether the email has been verified (default is False).
          dialcode (Optional[str]): The dialing code for the phone number.
          phone_number (Optional[str]): The user's phone number.
          username (Optional[str]): The desired username for the user.
          referral_code (Optional[str]): A referral code used during signup.
          check_provider (bool): Flag to check if the user already exists for the given provider (default is True).

        Returns:
          GenericResult[SignupResult]: A result object indicating the success or failure of the signup process.
            If successful, it contains the user_id and login_id. If failed, it contains error messages.

        Raises:
          Exception: If an error occurs during the signup process, a generic error message is returned.

        Steps:
          1. Check if the user already exists for the given provider (if `check_provider` is True).
          2. Lock the signup process to avoid race conditions using unique lock keys.
          3. Build query conditions to check for the existence of user data (email, phone, or username).
          4. Query the database to check if any identifiers (email, phone, username) already exist.
          5. If any identifiers exist, return error messages.
          6. If no identifiers exist, proceed to create the user, user role, login, and extended attributes.
          7. Insert user data into the repository in an atomic operation, ensuring data integrity.
          8. Return a `GenericResult` indicating the outcome of the signup process.
        """

        # Check if the user already exists for the given provider
        if check_provider:
            login_result = await self.get_login_async(
                provider=provider, provider_key=provider_key
            )
            if not login_result.succeeded or login_result.data is None:
                return GenericResult(succeeded=False, messages=login_result.messages)

            if login_result.data.is_available:
                return GenericResult(
                    succeeded=False,
                    messages=[
                        f"User with login provider key:{provider_key} already exists."
                    ],
                )

        # Lock key for signup process to avoid race conditions
        lock_key_prefix = LOCK_KEY_PREFIXES.get("signup", "signup:{}:{}")
        lock_keys = [lock_key_prefix.format(f"{provider.name}", provider_key)]

        # Build query conditions based on available data (email/phone)
        query_conditions = []
        if check_provider and email_id:
            query_conditions.append({User.Fields.EMAIL_ID: {"$eq": email_id}})
            lock_keys.append(lock_key_prefix.format("email", email_id))
        if check_provider and phone_number:
            query_conditions.append({User.Fields.PHONE_NUMBER: {"$eq": phone_number}})
            lock_keys.append(lock_key_prefix.format("phone", phone_number))
        if check_provider and username:
            query_conditions.append({User.Fields.USERNAME: {"$eq": username}})
            lock_keys.append(lock_key_prefix.format("username", username))

        try:
            # Query the user database to check if any of the identifiers already exist
            if query_conditions:
                cursor = self._user_repo.get_async_collection().find(
                    {"$or": query_conditions, User.Fields.DELETED: False},
                    {
                        User.Fields.ID: 1,
                        User.Fields.USERNAME: 1,
                        User.Fields.EMAIL_ID: 1,
                        User.Fields.PHONE_NUMBER: 1,
                    },
                )
                result = await cursor.to_list(
                    length=3
                )  # Limit to a small number of results
                if result:
                    errors = []
                    for user in result:
                        if user.get(User.Fields.EMAIL_ID) == email_id:
                            errors.append("Email already exists.")
                        if user.get(User.Fields.USERNAME) == username:
                            errors.append("Username already exists.")
                        if user.get(User.Fields.PHONE_NUMBER) == phone_number:
                            errors.append("Phone number already exists.")
                    if errors:
                        return GenericResult(succeeded=False, messages=errors)

            greeting_template_config = self._settings.default_greeting_template
            if not greeting_template_config:
                cursor = self._setting_repo.get_async_collection().find(
                    {
                        AppSetting.Fields.IS_ACTIVE: True,
                        AppSetting.Fields.DELETED: False,
                        AppSetting.Fields.SETTING_KEY: AppSettingKeys.DEFAULT_GREETINGS_TEMPLATE,
                    },
                    {AppSetting.Fields.SETTING_VALUE: 1},
                )
                setting_entity = next(iter(await cursor.to_list()), None)
                if not setting_entity:
                    return GenericResult.fail(
                        [
                            "No default greetings have been configured in the application settings."
                        ]
                    )
                json_value = setting_entity.get(AppSetting.Fields.SETTING_VALUE)
                if not json_value or not json_value.strip():
                    return GenericResult.fail(
                        [
                            "Invalid or empty greeting configuration in application settings."
                        ]
                    )
                greeting_template_config = json_value
                self._settings.set_default_greeting_template(json_value)

            # Proceed with user creation if all checks pass
            user_id = str(ObjectId())
            name_array = (name or "").split(" ")
            usermodel = User(
                _id=user_id,
                username=username or str(ObjectId()),
                first_name=name_array[0],
                last_name=" ".join(name_array[1:]) if len(name_array) > 1 else None,
                display_name=str(name),
                email_id=email_id,
                dialcode=dialcode,
                phone_number=phone_number,
                created_by=user_id,
                security_stamp=str(ObjectId()),
            )

            # Assign user role and login details
            userrole = UserRole(
                _id=str(ObjectId()),
                user_id=user_id,
                role_id=SUBSCRIBER_ROLE_ID,
                created_by=user_id,
                is_read_only=True,
            )

            userlogin = UserLogin(
                _id=str(ObjectId()),
                user_id=user_id,
                provider_id=provider.value,
                provider_key=provider_key,
                terms_ip=self._request_ctx.ip_address,
                created_by=user_id,
                remote_environment=RemoteEnvironment.from_context(self._request_ctx),
            )

            # Extended attributes (like email verification)
            attributes = [
                UserExtendedAttribute(
                    _id=str(ObjectId()),
                    type_id=ExtendedAttributeType.Boolean.value,
                    entity_id=user_id,
                    key=UserExtendedAttribute.Keys.IS_SIGNUP_COMPLETED,
                    boolean=False,
                    is_readonly=True,
                ),
                UserExtendedAttribute(
                    _id=str(ObjectId()),
                    type_id=ExtendedAttributeType.Json.value,
                    entity_id=user_id,
                    key=UserExtendedAttribute.Keys.GREETING_TEMPLATE_CONFIG,
                    Json=greeting_template_config,
                    is_readonly=True,
                ),
            ]

            if email_id:
                attributes.append(
                    UserExtendedAttribute(
                        _id=str(ObjectId()),
                        type_id=ExtendedAttributeType.Boolean.value,
                        entity_id=user_id,
                        key=UserExtendedAttribute.Keys.IS_PRIMARY_EMAIL_VERIFIED,
                        boolean=email_verified,
                        is_readonly=True,
                    )
                )

            if referral_code:
                attributes.append(
                    UserExtendedAttribute(
                        _id=str(ObjectId()),
                        type_id=ExtendedAttributeType.Text.value,
                        entity_id=user_id,
                        key=UserExtendedAttribute.Keys.SIGNUP_REFERRAL_CODE,
                        text=referral_code,
                        is_readonly=True,
                    )
                )

            # Use lock service to ensure atomicity
            async with await self._lock_service.acquire_multiple(lock_keys):
                await self._user_repo.insert_async(entity=usermodel)
                await self._userrole_repo.insert_async(entity=userrole)
                await self._userlogin_repo.insert_async(entity=userlogin)
                await self._user_attribute_repo.insert_bulk_async(entities=attributes)

            return GenericResult(
                succeeded=True,
                data=SignupResult(user_id=user_id, login_id=str(userlogin.id)),
            )
        except Exception as e:
            # Clean up in case of error
            if user_id := locals().get("user_id"):
                await self._user_repo.delete_by_id_async(user_id, True)
            if (userrole := locals().get("userrole")) and isinstance(
                userrole, UserRole
            ):
                await self._userrole_repo.delete_by_id_async(str(userrole.id), True)

            if (userlogin := locals().get("userlogin")) and isinstance(
                userrole, UserLogin
            ):
                await self._userlogin_repo.delete_by_id_async(userlogin.id, True)

            if (attributes := locals().get("attributes")) and isinstance(
                attributes, list
            ):
                await self._user_attribute_repo.delete_by_ids_async(
                    ids=[
                        t.id
                        for t in attributes
                        if isinstance(t, UserExtendedAttribute) and t.id
                    ],
                    ignore_soft_delete=True,
                )

            return GenericResult.fail(
                [
                    "An error occurred during the signup process. Please try again later.",
                    str(e),
                ]
            )

    async def validate_jwt_async(self, token: str) -> GenericResult[UserContext]:
        """
        Validates a JWT (JSON Web Token) and retrieves the current user associated with it.

        Args:
          token (str): The JWT to validate. Must be a non-empty string.

        Returns:
          GenericResult[CurrentUser]:
            - A successful result (`succeeded=True`) containing the `CurrentUser` object
              if the token is valid and the user exists.
            - A failure result (`succeeded=False`) with error messages if validation fails,
              the token is expired, or any other issues occur.

        Steps:
          1. **Token Validation**:
            - Ensures the provided token is not empty.
            - Decodes the token using the `decode_jwt_token` method, extracting payload information.
            - Fails immediately if decoding fails.

          2. **Cache Lookup**:
            - Constructs a cache key based on the user ID and token ID from the payload.
            - Attempts to retrieve the token's metadata (e.g., login ID, expiration) from the cache.

          3. **Database Fallback**:
            - If the token metadata is not cached:
              - Fetches the corresponding `AuthToken` document from the database.
              - Verifies that the token exists and is active.
              - Caches the token metadata for future requests.

          4. **Expiration Check**:
            - Compares the token's expiration time with the current time.
            - Fails if the token has expired.

          5. **Retrieve Current User**:
            - Uses the payload's user ID and the cached login ID to fetch the current user's details.
            - Fails if the user cannot be retrieved.

          6. **Error Handling**:
            - Catches and reports exceptions that occur during the process.
        """

        if not token:
            return GenericResult.fail(["JWT token is missing or empty."])

        success, payload = self.decode_jwt_token(token)
        if not success or not isinstance(payload, JwtPayload):
            return GenericResult.fail([str(payload)])

        try:

            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{User.__name__}:byid:{{0}}:tokens:{{1}}",
                    prefixes=[
                        f"{User.__name__}:byid:{{0}}:",
                        f"{User.__name__}:byid:{{0}}:tokens:",
                    ],
                ),
                payload.user_id,
                payload.token_id,
            )

            if not (cache_data := await self._cache_store.get_async(cache_key)):
                authtoken = await self._authtoken_repo.get_by_id_async(
                    payload.token_id, False
                )
                if not authtoken or not authtoken.is_active:
                    raise ValueError(
                        "Invalid token. No matching token found in the system."
                    )

                cache_data = (authtoken.login_id, authtoken.token_expired_at)
                await self._cache_store.set_async(cache_key, cache_data)

            login_id, token_expired = cache_data
            if token_expired < datetime.now(timezone.utc):
                return GenericResult.fail(["Token has expired. Please log in again."])

            result = await self._get_current_user(payload.user_id, login_id)
            if not result.succeeded:
                return GenericResult.fail(result.messages)

            return GenericResult(succeeded=True, data=result.data)

        except Exception as e:
            _LOGGER.exception("An error occurred while validating the token")
            return GenericResult.fail(
                ["An error occurred while validating the token", str(e)]
            )

    async def get_claims_async(self, user_id: str) -> GenericResult[List[str]]:
        """
        Retrieves a list of claims associated with a user, combining claims derived from roles
        and individual user claims. The function utilizes caching to optimize performance
        and reduce database lookups for repeat queries.

        Args:
          user_id (str):  The unique identifier for the user. If not provided,
                          the function will return an error result.

        Returns:
          GenericResult[List[str]]:
            - A successful result (`succeeded=True`) with a list of claim values
              if claims are found.
            - A failure result (`succeeded=False`) with an error message if the
              user ID is invalid, no claims are found, or an error occurs.

        Steps:
          1. **Cache Lookup**:
            - Attempts to retrieve cached claims using the user ID.
            - If found, returns the cached claims immediately.

          2. **Database Query**:
            - Uses a MongoDB aggregation pipeline to:
              - Match the `UserRole` documents for the provided user ID.
              - Validate the associated `Role` documents.
              - Retrieve `RoleClaim` documents linked to the validated roles.
              - Retrieve individual `UserClaim` documents for the user.
              - Combine and deduplicate all claim IDs.
              - Lookup the actual claim details (e.g., claim value) from the `Claim` collection.

          3. **Cache Results**:
            - Stores the fetched claims in the cache for future use.

          4. **Error Handling**:
            - Catches and reports any exceptions that occur during the process.
        """

        if not user_id:
            return GenericResult.fail(["User ID must be provided."])

        try:
            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{User.__name__}:byid:{{0}}:claims",
                    prefixes=[
                        f"{User.__name__}:byid:{{0}}:",
                        f"{User.__name__}:byid:{{0}}:claims",
                    ],
                ),
                user_id,
            )

            claims = await self._cache_store.get_async(cache_key)
            if claims is not None:
                _LOGGER.debug("Cache hit for key: %s", cache_key.key)
                return GenericResult(succeeded=True, data=claims)

            pipeline = [
                # Step 1: Match UserRole by user_id
                {
                    "$match": {
                        UserRole.Fields.USER_ID: user_id,
                        UserRole.Fields.DELETED: False,
                    }
                },
                # Step 2: Lookup and validate Role documents
                {
                    "$lookup": {
                        "from": Role.__collection__,
                        "localField": UserRole.Fields.ROLE_ID,
                        "foreignField": Role.Fields.ID,
                        "pipeline": [
                            {
                                "$match": {
                                    Role.Fields.DELETED: False,
                                    Role.Fields.IS_ACTIVE: True,
                                }
                            }
                        ],
                        "as": "validRoles",
                    }
                },
                # Step 3: Filter only valid roles (ensure the join found matches)
                {
                    "$match": {
                        "validRoles": {
                            "$ne": []
                        }  # Ensure that validRoles array is not empty
                    }
                },
                # Step 4: Lookup RoleClaims for Role IDs
                {
                    "$lookup": {
                        "from": RoleClaim.__collection__,
                        "localField": UserRole.Fields.ROLE_ID,
                        "foreignField": RoleClaim.Fields.ROLE_ID,
                        "pipeline": [
                            {"$match": {RoleClaim.Fields.DELETED: False}},
                            {"$project": {RoleClaim.Fields.CLAIM_ID: 1}},
                        ],
                        "as": "roleClaims",
                    }
                },
                # Step 5: Unwind RoleClaims
                {
                    "$unwind": {
                        "path": "$roleClaims",
                        "preserveNullAndEmptyArrays": False,
                    }
                },
                {"$project": {"claimId": f"$roleClaims.{RoleClaim.Fields.CLAIM_ID}"}},
                # Step 6: Union with UserClaims
                {
                    "$unionWith": {
                        "coll": UserClaim.__collection__,
                        "pipeline": [
                            {
                                "$match": {
                                    UserClaim.Fields.USER_ID: user_id,
                                    UserClaim.Fields.DELETED: False,
                                }
                            },
                            {"$project": {"claimId": f"${UserClaim.Fields.CLAIM_ID}"}},
                        ],
                    }
                },
                # Step 7: Group all claim IDs into a single array
                {"$group": {"_id": None, "claimIds": {"$addToSet": "$claimId"}}},
                # Step 8: Lookup Claim Details from Claims collection
                {
                    "$lookup": {
                        "from": Claim.__collection__,
                        "let": {"claimIds": f"$claimIds"},
                        "pipeline": [
                            {
                                "$match": {
                                    Claim.Fields.DELETED: False,
                                    Claim.Fields.IS_ACTIVE: True,
                                    "$expr": {
                                        "$in": [
                                            f"${Claim.Fields.ID}",
                                            "$$claimIds",
                                        ]
                                    },
                                }
                            },
                            {"$project": {Claim.Fields.ID: 1, Claim.Fields.VALUE: 1}},
                        ],
                        "as": "claims",
                    }
                },
                # Step 9: Unwind claims into individual documents
                {"$unwind": {"path": "$claims", "preserveNullAndEmptyArrays": False}},
                {
                    "$project": {
                        Claim.Fields.ID: f"$claims.{Claim.Fields.ID}",
                        Claim.Fields.VALUE: f"$claims.{Claim.Fields.VALUE}",
                    }
                },
            ]
            _LOGGER.debug("Claims Pipeline: %s", pipeline)
            cursor = self._userrole_repo.get_async_collection().aggregate(pipeline)
            result = await cursor.to_list(None)

            # Extract claim values from the result
            claims = [x.get(Claim.Fields.VALUE) for x in result]
            await self._cache_store.set_async(cache_key, claims)

            return GenericResult(succeeded=True, data=claims)

        except Exception as e:
            _LOGGER.exception("An error occurred while retrieving claims")
            return GenericResult.fail(
                ["An error occurred while retrieving claims", str(e)]
            )

    # endregion
