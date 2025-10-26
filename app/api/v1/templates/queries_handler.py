from typing import List
from ....db.repository import Repository
from ....dtos.common import GenericResult
from ....models.poster import PosterTemplate
from ....core.cache import ICacheStore
from ....core.base import BaseQueryHandler
from .queries import TemplateListQuery
from .responses import (
    TemplateListItem,
    TemplateListItemPartyConfig,
    TextStyleConfig,
    StyleConfigWithLimit,
)


class TemplateListQueryHandler(BaseQueryHandler):
    def __init__(
        self, cache_store: ICacheStore, poster_template_repo: Repository[PosterTemplate]
    ) -> None:
        self._cache_store = cache_store
        self._poster_template_repo = poster_template_repo

    async def handle(
        self, query: TemplateListQuery
    ) -> GenericResult[List[TemplateListItem]]:

        try:
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if list_items := await self._cache_store.get_async(cache_key):
                    return GenericResult(succeeded=True, data=list_items)

            filters: dict = {
                PosterTemplate.Fields.IS_ACTIVE: True,
                PosterTemplate.Fields.DELETED: False,
            }

            if query.ids:
                filters[PosterTemplate.Fields.ID] = {"$in": query.ids}

            list_items = []
            cursor = self._poster_template_repo.get_async_collection().find(filters)
            for ent in await self._poster_template_repo.to_entities_async(cursor):
                model = TemplateListItem(
                    id=ent.id,  # type: ignore
                    title=ent.title,
                    description=ent.description,
                    name_config=TextStyleConfig(
                        font_size=ent.name_font_size,
                        font_style=ent.name_font_style,
                        color=ent.template_colors.name,
                    ),
                    designation_config=TextStyleConfig(
                        font_size=ent.designation_font_size,
                        font_style=ent.designation_font_style,
                        color=ent.template_colors.designation,
                    ),
                    social_links_config=StyleConfigWithLimit(
                        limits=ent.social_media_links_limit,
                        color=ent.template_colors.social_links,
                    ),
                    contacts_config=StyleConfigWithLimit(
                        limits=ent.contact_details_limit,
                        color=ent.template_colors.contacts,
                    ),
                    phone_config=StyleConfigWithLimit(
                        limits=ent.contact_details_limit,
                        color=ent.template_colors.contacts,
                    ),
                    email_config=StyleConfigWithLimit(
                        limits=ent.contact_details_limit,
                        color=ent.template_colors.contacts,
                    ),
                    party_config=TemplateListItemPartyConfig(
                        allow_party_logo=ent.allow_party_logo,
                        allow_leaders=ent.allow_iconic_leaders,
                    ),
                    dp_size=ent.default_dp_image_size,
                    bg_colors=ent.template_colors.backgrounds,
                    other_colors=ent.template_colors.others,
                    allowed_poster_types=ent.allowed_poster_types or [],
                )

                if model.party_config.allow_leaders:
                    model.party_config.leaders_limit = ent.iconic_leaders_limit
                    model.party_config.leaders_image_type = (
                        ent.iconic_leaders_image_type
                    )

                list_items.append(model)

            await self._cache_store.set_async(cache_key, list_items)
            return GenericResult(succeeded=True, data=list_items)

        except Exception as e:
            return GenericResult.fail(
                ["Faield to get template list please try again later.", str(e)]
            )
