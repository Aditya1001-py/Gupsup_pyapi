from datetime import datetime
from logging import getLogger
from abc import ABC, abstractmethod
from bson import ObjectId
from jose import jwt, ExpiredSignatureError, JWTError
from typing import List, Optional, Tuple, Union, cast
from ..core.base import UniqueId
from ..data.repository import Repository
from ..data.models.base import RequestEnvironment, ExtendedAttributeType
from ..data.models.user import (
    User,
    UserClaim,
    AuthProvider,
    UserLogin,
    UserRole,
    UserSignupStage,
    UserExtendedAttribute,
)
from ..data.models.setting import Setting
from ..data.models.claim import Claim
from ..data.models.authtoken import AuthToken
from ..data.models.role import Role, RoleClaim
from ..data.models.apikey import ApiKey
from ..data.models.expert import Expert, ExpertOnboardingStage
from ..data.models.wallet import Wallet
from ..core.config import JWTConfig, AppConfig
from ..core.utils import generate_str, datetime_now
from ..schemas.context import UserContext, RequestContext
from ..schemas.base import CampaignTrackingModel
from ..core.constants import SUBSCRIBER_ROLE_ID
from ..core.cache import CacheKey, ICacheStore
from .locker import ILockerService, LOCK_KEY_PREFIXES
from ..services.schemas.oauth import (
    JwtPayload,
    GoogleCredentialResult,
    LoginResult,
)


_LOGGER = getLogger(__name__)


class OAuthError(Exception):
    """
    Exception raised for OAuth-related errors.

    Supports a single error message or a list of messages for detailed reporting.

    Attributes:
      messages (list[str]): List of error messages.
    """

    def __init__(self, message: Union[str, List[str]] = "OAuth authentication error"):
        """
        Initialize the OAuthError instance.

        Args:
          message (Union[str, List[str]]): Error message or list of messages.
        """
        # Normalize message to a list
        self.messages = [message] if isinstance(message, str) else list(message)
        super().__init__(", ".join(self.messages))

    def __str__(self) -> str:
        """
        Return a human-readable string representation of the error.
        """
        return "; ".join(self.messages)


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
    async def get_google_credential_async(
        self, settings: Optional[List[Setting]] = None
    ) -> GoogleCredentialResult:
        """
        Retrieve OAuth credentials for Google login.

        Returns:
          GoogleCredentialResult with OAuth configuration.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_login_async(
        self, provider: AuthProvider, provider_key: str
    ) -> Optional[Tuple[UniqueId, UniqueId]]:
        """
        Fetch login info by provider and provider key.

        Args:
          provider (AuthProvider): The OAuth provider.
          provider_key (str): The unique key associated with the provider.

        Returns:
          Tuple of (login_id, user_id) as UniqueId values.
        """
        raise NotImplementedError()

    @abstractmethod
    async def add_login_async(
        self,
        user_id: UniqueId,
        provider: AuthProvider,
        provider_key: str,
        provider_external_id: Optional[str] = None,
    ) -> UniqueId:
        """
        Add a new login record for a user.

        Args:
          user_id (UniqueId): The unique user ID.
          provider (AuthProvider): The OAuth provider.
          provider_key (str): The unique key associated with the provider.
          provider_external_id (Optional[str]): External ID from the provider.
        Returns:
            UniqueId of the newly created login record.
        """
        raise NotImplementedError()

    @abstractmethod
    async def create_authtoken_async(
        self,
        user_id: UniqueId,
        login_id: UniqueId,
        parent_id: Optional[UniqueId] = None,
    ) -> Tuple[AuthToken, str]:
        """
        Generate an auth token and refresh token for a user.

        Args:
          user_id (UniqueId): The unique user ID.
          login_id (UniqueId): The login record ID.
          parent_id (Optional[UniqueId]): Optional parent ID for account hierarchy.

        Returns:
          Tuple of (AuthToken, refresh_token).
        """
        raise NotImplementedError()

    @abstractmethod
    async def login_async(self, login_id: UniqueId, user_id: UniqueId) -> LoginResult:
        """
        Perform login using existing login ID and user ID.

        Args:
          login_id (UniqueId): The login record ID.
          user_id (UniqueId): The user ID.

        Returns:
          LoginResult with authentication tokens.
        """
        raise NotImplementedError()

    @abstractmethod
    async def signup_async(
        self,
        provider: AuthProvider,
        provider_key: str,
        provider_external_id: Optional[str] = None,
        name: Optional[str] = None,
        email_id: Optional[str] = None,
        email_verified: bool = False,
        dialcode: Optional[str] = None,
        phone_number: Optional[str] = None,
        username: Optional[str] = None,
        referral_code: Optional[str] = None,
        campaign: Optional[CampaignTrackingModel] = None,
        check_provider: bool = True,
        signup_stage: UserSignupStage = UserSignupStage.STARTED,
    ) -> Tuple[UniqueId, UniqueId]:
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
          signup_stage (UserSignupStage): Current stage of signup process.

        Returns:
          Tuple of (user_id, login_id) as UniqueId values.
        """
        raise NotImplementedError()

    @abstractmethod
    async def validate_jwt_async(self, token: str) -> UserContext:
        """
        Validate a JWT token and return the associated UserContext.

        Args:
          token (str): JWT access token.

        Returns:
          UserContext if token is valid.

        Raises:
          Exception: If token is invalid or expired.
        """
        raise NotImplementedError()

    @abstractmethod
    async def validate_apikey_async(self, key_id: str, key_secret: str) -> UserContext:
        """
        Validate an API key ID and secret, then return the associated UserContext.

        Args:
          key_id (str): The API key identifier.
          key_secret (str): The API key secret.

        Returns:
          UserContext if API key is valid and active.

        Raises:
          OAuthError: If API key is invalid, expired, or user is inactive.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_claims_async(self, user_id: UniqueId) -> List[str]:
        """
        Retrieve all claims/permissions assigned to a user.

        Args:
          user_id (UniqueId): The user's ID.

        Returns:
          List of permission strings.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_user_context_async(
        self,
        user_id: UniqueId,
        login_id: Optional[UniqueId] = None,
    ) -> UserContext:
        """
        Retrieve user context information using efficient database pipeline.

        Args:
          user_id (UniqueId): The user's unique identifier.
          login_id (Optional[UniqueId]): The login session identifier.

        Returns:
          UserContext: Complete user context with authentication details.

        Raises:
          Exception: If user is not found, inactive, or data retrieval fails.
        """
        raise NotImplementedError()


class OAuthService(IOAuthService):

    def __init__(
        self,
        app_config: AppConfig,
        jwt_config: JWTConfig,
        request_ctx: RequestContext,
        lock_service: ILockerService,
        cache_store: ICacheStore,
        user_repo: Repository[User],
        setting_repo: Repository[Setting],
        authtoken_repo: Repository[AuthToken],
        userlogin_repo: Repository[UserLogin],
        apikey_repo: Repository[ApiKey],
        userrole_repo: Repository[UserRole],
        user_attribute_repo: Repository[UserExtendedAttribute],
        expert_repo: Repository[Expert],
    ) -> None:

        self._app_config = app_config
        self._jwt_config = jwt_config
        self._request_ctx = request_ctx
        self._lock_service = lock_service
        self._cache_store = cache_store
        self._setting_repo = setting_repo
        self._user_repo = user_repo
        self._authtoken_repo = authtoken_repo
        self._userlogin_repo = userlogin_repo
        self._apikey_repo = apikey_repo
        self._userrole_repo = userrole_repo
        self._user_attribute_repo = user_attribute_repo
        self._expert_repo = expert_repo

    # region Utilities

    def _encode_jwt_token(self, payload: JwtPayload) -> str:
        """"""
        return jwt.encode(
            claims=payload.to_dict(),
            key=self._jwt_config.secret,
            algorithm=self._jwt_config.algorithm,
        )

    # endregion

    # region Methods

    def decode_jwt_token(
        self, token: str, verify_exp: bool = True
    ) -> Tuple[bool, Union[JwtPayload, str]]:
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

    async def get_user_context_async(
        self,
        user_id: UniqueId,
        login_id: Optional[UniqueId] = None,
    ) -> UserContext:
        cache_key_prefix = f"{User.__name__}:byid:{{0}}:"
        context_cache_key = self._cache_store.prepare_key(
            CacheKey(
                key=f"{User.__name__}:byid:{{0}}:context",
                prefixes=[cache_key_prefix],
            ),
            str(user_id),
        )

        # Retrieve user context from cache or database
        if not (context := await self._cache_store.get_async(context_cache_key)):
            user = await self._user_repo.get_by_id_async(user_id, False)
            if not user:
                raise OAuthError(f"User with ID '{user_id}' not found.")
            if not user.is_active:
                raise OAuthError(
                    "User account is inactive. Please contact support for assistance."
                )

            expert_id: Optional[UniqueId] = None
            try:
                expert = await self._expert_repo.get_async_collection().find_one(
                    {
                        Expert.F.DELETED: False,
                        Expert.F.IS_ACTIVE: True,
                        Expert.F.USER_ID: user.id,
                        Expert.F.IS_BLOCKED: False,
                        Expert.F.ONBOARDING_STAGE_ID: ExpertOnboardingStage.COMPLETED.value,
                    },
                    {Expert.F.ID: 1},
                )
                expert_id = UniqueId(expert.get(Expert.F.ID)) if expert else None
            except Exception as exc:
                _LOGGER.exception(
                    f"Error fetching expert data for user ID '{user_id}': {str(exc)}"
                )

            context = UserContext(
                {
                    "id": user.id,
                    "username": user.username,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "email_id": user.email_id,
                    "dialcode": user.dialcode,
                    "phone_number": user.phone_number,
                    "expert_id": expert_id,
                }
            )
            context.display_name = user.display_name
            await self._cache_store.set_async(context_cache_key, context)

        if login_id is None:
            context.login_id = None
            context.provider = None
            context.provider_key = None
            return context

        login_cache_key = self._cache_store.prepare_key(
            CacheKey(
                key=f"{User.__name__}:byid:{{0}}:logins:{{1}}",
                prefixes=[
                    cache_key_prefix,
                    f"{User.__name__}:byid:{{0}}:logins:",
                ],
            ),
            str(user_id),
            str(login_id),
        )

        # Retrieve login info from cache or database
        if not (login := await self._cache_store.get_async(login_cache_key)):
            userlogin = await self._userlogin_repo.get_by_id_async(login_id, False)
            if not userlogin:
                raise OAuthError(f"Login session with ID '{login_id}' not found.")
            if not userlogin.is_active:
                raise OAuthError("Login session is inactive. Please log in again.")

            login = {
                "provider": userlogin.provider_id,
                "provider_key": userlogin.provider_key,
            }
            await self._cache_store.set_async(login_cache_key, login)

        context.login_id = login_id
        context.provider = login.get("provider")
        context.provider_key = login.get("provider_key")
        return context

    async def get_google_credential_async(
        self, settings: Optional[List[Setting]] = None
    ) -> GoogleCredentialResult:
        _settings = settings or []
        if not _settings:
            _settings = await self._setting_repo.find_async(
                {
                    Setting.F.DELETED: False,
                    Setting.F.IS_ACTIVE: True,
                    Setting.F.GROUP: Setting.Keys.GoogleOAuth._GROUP,
                }
            )

        if not _settings:
            raise OAuthError(
                "Google OAuth credentials are not configured in application settings."
            )

        credential = GoogleCredentialResult()
        for it in _settings:
            if it.group != Setting.Keys.GoogleOAuth._GROUP:
                continue

            if it.key == Setting.Keys.GoogleOAuth.CLIENT_ID:
                if not (client_id := str(it.value)):
                    continue

                credential.client_ids.append((it.platform, client_id))
            elif it.key == Setting.Keys.GoogleOAuth.REQUEST_SCOPE:
                if not (scope := str(it.value)):
                    continue

                credential.scopes.append(scope)

        return credential

    async def get_login_async(
        self, provider: AuthProvider, provider_key: str
    ) -> Optional[Tuple[UniqueId, UniqueId]]:
        if not provider or not provider_key:
            raise OAuthError(
                "AuthProvider and ProviderKey are required and cannot be empty. Please provide valid inputs."
            )

        entity = await self._userlogin_repo.get_async_collection().find_one(
            {
                UserLogin.F.DELETED: False,
                UserLogin.F.IS_ACTIVE: True,
                UserLogin.F.PROVIDER_ID: provider.value,
                UserLogin.F.PROVIDER_KEY: provider_key,
            },
            {UserLogin.F.ID: 1, UserLogin.F.USER_ID: 1},
        )

        if entity is None:
            return None

        return (
            ObjectId(entity.get(UserLogin.F.ID)),
            ObjectId(entity.get(UserLogin.F.USER_ID)),
        )

    async def add_login_async(
        self,
        user_id: UniqueId,
        provider: AuthProvider,
        provider_key: str,
        provider_external_id: Optional[str] = None,
    ) -> UniqueId:
        userlogin = UserLogin(
            _id=UniqueId(),
            user_id=user_id,
            provider_id=provider.value,
            provider_key=provider_key,
            provider_external_id=provider_external_id,
            terms_ip=self._request_ctx.ip_address,
            created_by=user_id,
            request_environment=RequestEnvironment.from_context(self._request_ctx),
        )
        await self._userlogin_repo.insert_async(userlogin)
        return userlogin.id

    async def create_authtoken_async(
        self,
        user_id: UniqueId,
        login_id: UniqueId,
        parent_id: Optional[UniqueId] = None,
    ) -> Tuple[AuthToken, str]:
        token_id = ObjectId()
        payload = JwtPayload(
            token_id=str(token_id),
            user_id=str(user_id),
            expiry=self._jwt_config.token_expiry,
        )

        token = self._encode_jwt_token(payload)

        authtoken = AuthToken(
            _id=token_id,
            user_id=user_id,
            login_id=login_id,
            parent_id=parent_id,
            token_expires_at=payload.exp,
            refresh_token=generate_str(48),
            refresh_token_expires_at=(
                payload.iat + self._jwt_config.refresh_token_expiry
            ),
            request_environment=RequestEnvironment.from_context(self._request_ctx),
            created_at=payload.iat,
        )
        await self._authtoken_repo.insert_async(authtoken)
        return (authtoken, token)

    async def login_async(self, login_id: UniqueId, user_id: UniqueId) -> LoginResult:
        """"""

        user = await self._user_repo.get_by_id_async(user_id, False)
        if user is None or not isinstance(user, User):
            raise OAuthError(
                f"No user found with the provided user ID[{user_id}]. Please check the ID and try again."
            )

        if not user.is_active:
            raise OAuthError(
                "Your account is currently inactive. Please contact support for assistance."
            )

        authtoken, token = await self.create_authtoken_async(user_id, login_id)

        # We can fire events here for login success

        return LoginResult(
            token=token,
            token_expires_at=authtoken.token_expires_at,
            refresh_token=authtoken.refresh_token,
            refresh_token_expires_at=authtoken.refresh_token_expires_at,
        )

    async def signup_async(
        self,
        provider: AuthProvider,
        provider_key: str,
        provider_external_id: Optional[str] = None,
        name: Optional[str] = None,
        email_id: Optional[str] = None,
        email_verified: bool = False,
        dialcode: Optional[str] = None,
        phone_number: Optional[str] = None,
        username: Optional[str] = None,
        referral_code: Optional[str] = None,
        campaign: Optional[CampaignTrackingModel] = None,
        check_provider: bool = True,
        signup_stage: UserSignupStage = UserSignupStage.STARTED,
    ) -> Tuple[UniqueId, UniqueId]:

        # Check if the user already exists for the given provider
        if check_provider:
            login_result = await self.get_login_async(provider, provider_key)
            if login_result:
                raise OAuthError(
                    f"User with login provider key:{provider_key} already exists."
                )

        # Lock key for signup process to avoid race conditions
        lock_key_prefix = LOCK_KEY_PREFIXES.get("signup", "signup:{}:{}")
        lock_keys = [lock_key_prefix.format(provider.name, provider_key)]

        # Build query conditions based on available data (email/phone)
        query_conditions = []
        if check_provider and email_id:
            query_conditions.append({User.F.EMAIL_ID: {"$eq": email_id}})
            lock_keys.append(
                LOCK_KEY_PREFIXES.get("email", "email:{}").format(email_id)
            )
        if check_provider and phone_number:
            query_conditions.append({User.F.PHONE_NUMBER: {"$eq": phone_number}})
            lock_keys.append(
                LOCK_KEY_PREFIXES.get("phone", "phone:{}").format(phone_number)
            )
        if check_provider and username:
            query_conditions.append({User.F.USERNAME: {"$eq": username}})
            lock_keys.append(lock_key_prefix.format("username", username))

        # Query the user database to check if any of the identifiers already exist
        if query_conditions:
            cursor = self._user_repo.get_async_collection().find(
                {"$or": query_conditions, User.F.DELETED: False},
                {
                    User.F.ID: 1,
                    User.F.USERNAME: 1,
                    User.F.EMAIL_ID: 1,
                    User.F.PHONE_NUMBER: 1,
                },
            )

            if entities := await cursor.to_list(length=3):
                errors = [
                    msg
                    for it in entities
                    for field, value, msg in [
                        (User.F.EMAIL_ID, email_id, "Email already exists."),
                        (User.F.USERNAME, username, "Username already exists."),
                        (
                            User.F.PHONE_NUMBER,
                            phone_number,
                            "Phone number already exists.",
                        ),
                    ]
                    if value and it.get(field) == value
                ]
                raise OAuthError(errors)

        try:
            user_id = ObjectId()
            name_array = (name or "").split(" ")
            user = User(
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
            role_id = ObjectId()
            userrole = UserRole(
                _id=role_id,
                user_id=user_id,
                role_id=ObjectId(SUBSCRIBER_ROLE_ID),
                created_by=user_id,
                is_read_only=True,
            )

            login_id = ObjectId()
            userlogin = UserLogin(
                _id=login_id,
                user_id=user_id,
                provider_id=provider.value,
                provider_key=provider_key,
                provider_external_id=provider_external_id,
                terms_ip=self._request_ctx.ip_address,
                created_by=user_id,
                request_environment=RequestEnvironment.from_context(self._request_ctx),
            )

            # Extended attributes (like email verification)
            attributes: List[UserExtendedAttribute] = [
                UserExtendedAttribute(
                    _id=ObjectId(),
                    type_id=ExtendedAttributeType.INTEGER.value,
                    entity_id=user_id,
                    key=UserExtendedAttribute.Keys.SIGNUP_STAGE,
                    integer=signup_stage.value,
                    is_read_only=True,
                )
            ]

            if email_id and email_verified:
                attributes.append(
                    UserExtendedAttribute(
                        _id=ObjectId(),
                        type_id=ExtendedAttributeType.BOOLEAN.value,
                        entity_id=user_id,
                        key=UserExtendedAttribute.Keys.PRIMARY_EMAIL_VERIFIED,
                        boolean=email_verified,
                        is_read_only=True,
                    )
                )

            if referral_code and len(referral_code) >= 3:
                attributes.append(
                    UserExtendedAttribute(
                        _id=ObjectId(),
                        type_id=ExtendedAttributeType.TEXT.value,
                        entity_id=user_id,
                        key=UserExtendedAttribute.Keys.SIGNUP_REFERRAL_CODE,
                        text=referral_code,
                        is_read_only=True,
                    )
                )

            if campaign:
                mapping = {
                    "source": UserExtendedAttribute.Keys.SignupCampaign.SOURCE,
                    "medium": UserExtendedAttribute.Keys.SignupCampaign.MEDIUM,
                    "campaign": UserExtendedAttribute.Keys.SignupCampaign.CAMPAIGN,
                    "term": UserExtendedAttribute.Keys.SignupCampaign.TERM,
                    "content": UserExtendedAttribute.Keys.SignupCampaign.CONTENT,
                    "fbclid": UserExtendedAttribute.Keys.SignupCampaign.FBCLID,
                    "gclid": UserExtendedAttribute.Keys.SignupCampaign.GCLID,
                    "referral": UserExtendedAttribute.Keys.SignupCampaign.REFERRAL,
                }

                for field, key in mapping.items():
                    if value := getattr(campaign, field, None):
                        attributes.append(
                            UserExtendedAttribute(
                                _id=ObjectId(),
                                type_id=ExtendedAttributeType.TEXT.value,
                                entity_id=user_id,
                                group=UserExtendedAttribute.Keys.SignupCampaign._GROUP,
                                key=key,
                                text=value,
                                is_read_only=True,
                            )
                        )

            # Use lock service to ensure atomicity
            async with await self._lock_service.acquire_multiple(lock_keys):
                await self._user_repo.insert_async(entity=user)
                await self._userrole_repo.insert_async(entity=userrole)
                await self._userlogin_repo.insert_async(entity=userlogin)
                await self._user_attribute_repo.insert_bulk_async(entities=attributes)

            return (user_id, login_id)

        except Exception as e:
            # Clean up in case of error
            if user_id := locals().get("user_id"):
                await self._user_repo.delete_by_id_async(user_id, True)

            if role_id := locals().get("role_id"):
                await self._userrole_repo.delete_by_id_async(role_id, True)

            if login_id := locals().get("login_id"):
                await self._userlogin_repo.delete_by_id_async(login_id, True)

            if attributes := cast(
                List[UserExtendedAttribute], locals().get("attributes")
            ):
                await self._user_attribute_repo.delete_by_ids_async(
                    ids=[t.id for t in attributes if t.id],
                    ignore_soft_delete=True,
                )

            raise OAuthError(
                "An error occurred during the signup process. Please try again later."
            ) from e

    async def validate_jwt_async(self, token: str) -> UserContext:

        if not token:
            raise OAuthError("JWT token is missing or empty.")

        success, payload = self.decode_jwt_token(token)
        if not success or not isinstance(payload, JwtPayload):
            raise OAuthError(str(payload))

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
                raise OAuthError(
                    "Invalid token. No matching token found in the system."
                )

            cache_data = (str(authtoken.login_id), authtoken.token_expires_at)
            await self._cache_store.set_async(cache_key, cache_data)

        login_id, token_expired = cache_data
        if token_expired < datetime_now():
            raise OAuthError("Token has expired. Please log in again.")

        user_context = await self.get_user_context_async(payload.user_id, login_id)
        return user_context

    async def validate_apikey_async(self, key_id: str, key_secret: str) -> UserContext:

        if not key_id or not key_secret:
            raise OAuthError("API key ID and secret are required.")

        now = datetime_now()
        cache_key = self._cache_store.prepare_key(
            CacheKey(
                key=f"{ApiKey.__name__}:bykeyid:{{0}}",
                prefixes=[f"{ApiKey.__name__}:bykeyid:{{0}}"],
            ),
            key_id,
        )

        if not (keydata := await self._cache_store.get_async(cache_key)):
            apikey = await self._apikey_repo.find_one_async(
                {
                    ApiKey.F.KEY_ID: key_id,
                    ApiKey.F.DELETED: False,
                    ApiKey.F.IS_ACTIVE: True,
                },
                include_deleted=False,
            )

            if not apikey:
                raise OAuthError(f"API key '{key_id}' not found or inactive.")

            keydata = {
                "id": apikey.id,
                "user_id": apikey.user_id,
                "key_secret": apikey.key_secret,
                "expires_at": apikey.expires_at,
                "allowed_ips": apikey.allowed_ips,
            }

            if apikey.expires_at:
                ttl_seconds = int((apikey.expires_at - now).total_seconds())
                cache_key.cache_time = ttl_seconds

            await self._cache_store.set_async(cache_key, keydata)

        expires_at = keydata.get("expires_at")
        if expires_at and isinstance(expires_at, datetime) and expires_at < now:
            raise OAuthError("API key has expired.")

        if keydata.get("key_secret") != key_secret:
            raise OAuthError("Invalid API key secret.")

        allowed_ips = keydata.get("allowed_ips")
        if (
            allowed_ips
            and isinstance(allowed_ips, list)
            and self._request_ctx.ip_address not in allowed_ips
        ):
            raise OAuthError("API key access denied from this IP address.")

        # Update last used timestamp (fire and forget)
        try:
            await self._apikey_repo.get_async_collection().update_one(
                {ApiKey.F.ID: UniqueId(keydata.get("id"))},
                {"$set": {ApiKey.F.LAST_USED_AT: now}},
            )
        except Exception:
            _LOGGER.warning(f"Failed to update last_used_at for API key {key_id}")

        # Get user context using the API key's user_id
        context = await self.get_user_context_async(UniqueId(keydata.get("user_id")))
        context.apikey_id = UniqueId(keydata.get("id"))
        context.set_apikey_details(key_id, key_secret)

        return context

    async def get_claims_async(self, user_id: UniqueId) -> List[str]:
        if not user_id:
            raise OAuthError("User ID must be provided.")

        cache_key = self._cache_store.prepare_key(
            CacheKey(
                key=f"{User.__name__}:byid:{{0}}:claims",
                prefixes=[
                    f"{User.__name__}:byid:{{0}}:",
                    f"{User.__name__}:byid:{{0}}:claims",
                ],
            ),
            str(user_id),
        )

        claims = await self._cache_store.get_async(cache_key)
        if claims is not None:
            _LOGGER.debug("Cache hit for key: %s", cache_key.key)
            return claims

        pipeline = [
            # Step 1: Match UserRole by user_id
            {
                "$match": {
                    UserRole.F.USER_ID: user_id,
                    UserRole.F.DELETED: False,
                }
            },
            # Step 2: Lookup and validate Role documents
            {
                "$lookup": {
                    "from": Role.__collection__,
                    "localField": UserRole.F.ROLE_ID,
                    "foreignField": Role.F.ID,
                    "pipeline": [
                        {
                            "$match": {
                                Role.F.DELETED: False,
                                Role.F.IS_ACTIVE: True,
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
                    "localField": UserRole.F.ROLE_ID,
                    "foreignField": RoleClaim.F.ROLE_ID,
                    "pipeline": [
                        {"$match": {RoleClaim.F.DELETED: False}},
                        {"$project": {RoleClaim.F.CLAIM_ID: 1}},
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
            {"$project": {"claimId": f"$roleClaims.{RoleClaim.F.CLAIM_ID}"}},
            # Step 6: Union with UserClaims
            {
                "$unionWith": {
                    "coll": UserClaim.__collection__,
                    "pipeline": [
                        {
                            "$match": {
                                UserClaim.F.USER_ID: user_id,
                                UserClaim.F.DELETED: False,
                            }
                        },
                        {"$project": {"claimId": f"${UserClaim.F.CLAIM_ID}"}},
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
                                Claim.F.DELETED: False,
                                Claim.F.IS_ACTIVE: True,
                                "$expr": {
                                    "$in": [
                                        f"${Claim.F.ID}",
                                        "$$claimIds",
                                    ]
                                },
                            }
                        },
                        {"$project": {Claim.F.ID: 1, Claim.F.VALUE: 1}},
                    ],
                    "as": "claims",
                }
            },
            # Step 9: Unwind claims into individual documents
            {"$unwind": {"path": "$claims", "preserveNullAndEmptyArrays": False}},
            {
                "$project": {
                    Claim.F.ID: f"$claims.{Claim.F.ID}",
                    Claim.F.VALUE: f"$claims.{Claim.F.VALUE}",
                }
            },
        ]
        _LOGGER.debug("Claims Pipeline: %s", pipeline)
        cursor = self._userrole_repo.get_async_collection().aggregate(pipeline)
        result = await cursor.to_list(None)

        # Extract claim values from the result
        claims = [x.get(Claim.F.VALUE) for x in result]
        await self._cache_store.set_async(cache_key, claims)

        return claims

    # endregion
