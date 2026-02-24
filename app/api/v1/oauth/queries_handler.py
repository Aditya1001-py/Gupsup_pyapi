from .queries import ConfigurationQuery
from .responses import ConfigurationResponse
from ....core.base import BaseQueryHandler
from ....core.utils import GenericResult
from ....schemas.context import RequestContext
from ....data.models.appsetting import AppSetting, AppSettingKeys
from ....data.repository import Repository
from ....core.cache import ICacheStore
from ....services.oauth import IOAuthService


class ConfigurationQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        request_ctx: RequestContext,
        cache_store: ICacheStore,
        oauth_service: IOAuthService,
        setting_repo: Repository[AppSetting],
    ) -> None:
        self._cache_store = cache_store
        self._request_ctx = request_ctx
        self._oauth_service = oauth_service
        self._setting_repo = setting_repo

    async def handle(
        self, query: ConfigurationQuery
    ) -> GenericResult[ConfigurationResponse]:

        try:

            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if configs := await self._cache_store.get_async(cache_key):
                    return GenericResult(succeeded=True, data=configs)

            google_credetial_result = await self._oauth_service.get_google_credential()
            if (
                not google_credetial_result.succeeded
                or google_credetial_result.data is None
            ):
                return GenericResult(
                    succeeded=False, messages=google_credetial_result.messages
                )

            cursor = self._setting_repo.get_async_collection().find(
                {
                    "$or": [
                        {
                            AppSetting.Fields.SETTING_KEY: {
                                "$in": [
                                    AppSettingKeys.TERMS_CONDITIONS_URL,
                                    AppSettingKeys.PRIVACY_POLICY_URL,
                                ]
                            }
                        },
                        {
                            AppSetting.Fields.SETTING_GROUP: {
                                "$in": [AppSettingKeys.OAuth._GROUP]
                            }
                        },
                    ],
                    AppSetting.Fields.DELETED: False,
                    AppSetting.Fields.IS_ACTIVE: True,
                },
                {
                    AppSetting.Fields.ID: 1,
                    AppSetting.Fields.SETTING_KEY: 1,
                    AppSetting.Fields.SETTING_GROUP: 1,
                    AppSetting.Fields.SETTING_VALUE: 1,
                    AppSetting.Fields.ENVIRONMENT_TYPE_ID: 1,
                    AppSetting.Fields.EXTERNAL_ID: 1,
                },
            )
            entities = await cursor.to_list(None)
            configs = ConfigurationResponse(
                google_web_client_id=google_credetial_result.data.web_client_id,  # type: ignore
                google_android_client_id=google_credetial_result.data.android_client_id,  # type: ignore
                google_request_scope=google_credetial_result.data.request_scope,
            )
            processed_settings = {}

            for ent in entities:
                external_id = ent.get(AppSetting.Fields.EXTERNAL_ID)
                setting_key = ent.get(AppSetting.Fields.SETTING_KEY)
                setting_value = ent.get(AppSetting.Fields.SETTING_VALUE, "").strip()
                setting_group = ent.get(AppSetting.Fields.SETTING_GROUP)

                is_external = bool(external_id) and (
                    self._request_ctx.package_name == str(external_id).strip()
                )

                unique_key = (
                    f"{setting_group}:{setting_key}" if setting_group else setting_key
                )
                if is_external or unique_key not in processed_settings:
                    processed_settings[unique_key] = setting_value

            configs.title = processed_settings.get(
                f"{AppSettingKeys.OAuth._GROUP}:{AppSettingKeys.OAuth.TITLE_TEXT}", ""
            )
            configs.description = processed_settings.get(
                f"{AppSettingKeys.OAuth._GROUP}:{AppSettingKeys.OAuth.DESCRIPTION_TEXT}",
                "",
            )
            configs.background_url = processed_settings.get(
                f"{AppSettingKeys.OAuth._GROUP}:{AppSettingKeys.OAuth.BACKGROUND_IMAGE_URL}",
                "",
            )

            configs.terms_conditions_url = processed_settings.get(
                AppSettingKeys.TERMS_CONDITIONS_URL, ""
            )
            configs.privacy_policy_url = processed_settings.get(
                AppSettingKeys.PRIVACY_POLICY_URL, ""
            )

            await self._cache_store.set_async(cache_key, configs)
            return GenericResult(succeeded=True, data=configs)

        except Exception as e:
            return GenericResult(
                succeeded=False, messages=[f"Failed to get configurations: {e}"]
            )
