from typing import List, Optional
from pydantic import Field
from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....core.cache import ICacheStore
from ....core.base import BaseQueryHandler
from ....schemas.base import CacheableModel
from ....schemas.enums import Platform
from ....schemas.context import RequestContext
from ....schemas.responses import BaseResponse, CountryPhoneModel
from ....services.oauth import IOAuthService, OAuthError
from ....data.repository import Repository
from ....data.models.setting import Setting
from ....data.models.preference import Preference, OAuthPrefrence


_LOGGER = getLogger(__name__)


class ConfigurationQuery(CacheableModel):
    """
    Represent the configuration query with caching filter.
    """

    __cache_key__ = f"OAuth{__qualname__}:{{0}}"

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.cache_ttl = 24 * 60 * 60


class GoogleCredential(BaseResponse):
    """Model representing Google OAuth credentials."""

    client_id: str = Field(..., description="Client ID for Google OAuth.")
    scopes: List[str] = Field(..., description="List of scopes for Google OAuth.")


class PhoneLoginOption(BaseResponse):
    """Model representing phone login options."""

    countries: List[CountryPhoneModel] = Field(
        ..., description="List of supported countries for phone login."
    )
    default_country_id: str = Field(
        ..., description="Default country ID for phone numbers."
    )


class OnboardingOffer(BaseResponse):
    """Model representing an onboarding offer."""

    text: str = Field(..., description="Text describing the onboarding offer.")
    talk_time: int = Field(..., description="Talk time in minutes for the offer.")
    marked_price: int = Field(..., description="Marked price of the offer.")
    price: int = Field(..., description="Discounted price of the offer.")


class ConfigurationResponse(BaseResponse):
    """Configuration for the authentication screen, including visual and integration settings."""

    title: Optional[str] = Field(
        default=None, description="Main heading of the authentication screen."
    )
    background_url: Optional[str] = Field(
        default=None, description="URL of the background image."
    )
    offer: Optional[OnboardingOffer] = Field(
        default=None, description="Onboarding offer details."
    )

    terms_conditions_url: Optional[str] = Field(
        default=None, description="URL for 'Terms and Conditions'."
    )
    privacy_policy_url: Optional[str] = Field(
        default=None, description="URL for 'Privacy Policy'."
    )

    phone_auth_enabled: bool = Field(
        default=False,
        description="Flag to enable or disable phone number authentication.",
    )
    phone_auth_option: Optional[PhoneLoginOption] = Field(
        default=None,
        description="Phone auth options if phone authentication is enabled.",
    )

    google_auth_enabled: bool = Field(
        default=False, description="Flag to enable or disable Google authentication."
    )
    google_credential: Optional[GoogleCredential] = Field(
        default=None, description="Google OAuth credentials if Google login is enabled."
    )


class ConfigurationQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        request_ctx: RequestContext,
        cache_store: ICacheStore,
        oauth_service: IOAuthService,
        setting_repo: Repository[Setting],
        preference_repo: Repository[Preference],
    ) -> None:
        self._cache_store = cache_store
        self._request_ctx = request_ctx
        self._oauth_service = oauth_service
        self._setting_repo = setting_repo
        self._preference_repo = preference_repo

    async def handle(self, query: ConfigurationQuery) -> ConfigurationResponse:

        try:
            query.add_cache_args(self._request_ctx.platform.name.lower())
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if configs := await self._cache_store.get_async(cache_key):
                    return configs

            settings = await self._setting_repo.find_async(
                {
                    Setting.F.DELETED: False,
                    Setting.F.IS_ACTIVE: True,
                    "$or": [
                        {
                            Setting.F.KEY: {
                                "$in": [
                                    Setting.Keys.PRIVACY_POLICY_URL,
                                    Setting.Keys.TERMS_CONDITIONS_URL,
                                ]
                            }
                        },
                        {
                            Setting.F.GROUP: {
                                "$in": [
                                    Setting.Keys.OAuth._GROUP,
                                    Setting.Keys.GoogleOAuth._GROUP,
                                ]
                            }
                        },
                    ],
                }
            )

            configs = ConfigurationResponse()
            for it in settings:
                if it.group == Setting.Keys.OAuth._GROUP:
                    if it.key == Setting.Keys.OAuth.PHONE_LOGIN_ENABLED:
                        configs.phone_auth_enabled = it.value.lower() == "true"
                        continue

                    if it.key == Setting.Keys.OAuth.GOOGLE_LOGIN_ENABLED:
                        configs.google_auth_enabled = it.value.lower() == "true"
                        continue

                if it.key == Setting.Keys.TERMS_CONDITIONS_URL:
                    configs.terms_conditions_url = it.value
                elif it.key == Setting.Keys.PRIVACY_POLICY_URL:
                    configs.privacy_policy_url = it.value

            if configs.google_auth_enabled:
                google_credential = (
                    await self._oauth_service.get_google_credential_async(settings)
                )
                client_id = google_credential.get_client_id(Platform.COMMON)
                if not client_id:
                    raise HTTPException(
                        status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=["Google OAuth client ID is not configured properly."],
                    )

                configs.google_credential = GoogleCredential(
                    client_id=client_id,
                    scopes=google_credential.scopes,
                )

            if configs.phone_auth_enabled:
                configs.phone_auth_option = PhoneLoginOption(
                    countries=[CountryPhoneModel.default()],
                    default_country_id=CountryPhoneModel.default().id,
                )

            prefrences = await self._preference_repo.find_async(
                {
                    Preference.F.DELETED: False,
                    Preference.F.IS_ACTIVE: True,
                    Preference.F.PLATFORM_ID: self._request_ctx.platform.value,
                    Preference.F.KEY: OAuthPrefrence.KEY,
                }
            )

            platform_pref = next(
                (p for p in prefrences if p.platform == self._request_ctx.platform),
                None,
            )

            if platform_pref and isinstance(platform_pref.value, dict):
                oauth_pref = OAuthPrefrence.model_validate(platform_pref.value)
                configs.title = oauth_pref.title
                configs.background_url = oauth_pref.background_image_url
                if (
                    oauth_pref.offer_text
                    and oauth_pref.offer_talk_time
                    and oauth_pref.offer_marked_price
                    and oauth_pref.offer_price
                ):
                    configs.offer = OnboardingOffer(
                        text=oauth_pref.offer_text,
                        talk_time=oauth_pref.offer_talk_time,
                        marked_price=int(oauth_pref.offer_marked_price),
                        price=int(oauth_pref.offer_price),
                    )

            await self._cache_store.set_async(cache_key, configs)

            return configs

        except OAuthError as oe:
            raise HTTPException(
                status_code=HTTP_400_BAD_REQUEST,
                detail=oe.messages,
            )

        except Exception as e:
            _LOGGER.exception("Error handling OAuth configuration query")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An unexpected error occurred while processing the request.",
                    str(e),
                ],
            )
