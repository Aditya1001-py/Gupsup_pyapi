from typing import List
from pprint import pformat
from ....data.repository import Repository
from ....data.models.language import Language
from ....core.utils import GenericResult
from ....core.logging import get_logger
from ....core.base import BaseQueryHandler
from ....core.cache import ICacheStore
from .queries import LanguagesQuery
from .responses import LanguageItem

_LOGGER = get_logger(__name__)


class LanguagesQueryHandler(BaseQueryHandler):

    def __init__(
        self, cache_store: ICacheStore, language_repo: Repository[Language]
    ) -> None:
        self._cache_store = cache_store
        self._language_repo = language_repo

    async def handle(self, query: LanguagesQuery) -> GenericResult[List[LanguageItem]]:
        try:
            _LOGGER.debug("Handling LanguagesQuery: %s", pformat(query))
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if _languages := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug(
                        "Languages loaded from cache. Key:%s", query.cache_key
                    )
                    return GenericResult(succeeded=True, data=_languages)

            entities = await self._language_repo.get_all_async(
                func=lambda x: {**x, Language.Fields.IS_ACTIVE: True},
                include_deleted=False,
            )

            _LOGGER.debug("Fetched %d language entities from DB", len(entities))

            languages: List[LanguageItem] = []
            for ent in entities:
                lang = LanguageItem(
                    id=str(ent.id),
                    code=ent.code,
                    title=ent.name,
                    alt_title=ent.alt_name,
                    icon_text=ent.icon_text,
                    icon_image_url=ent.icon_url,
                    active_icon_image_url=ent.alt_icon_url,
                    bg_image_url=ent.bg_image_url,
                )

                lang.sorting_order = ent.sorting_order
                languages.append(lang)

            languages.sort(
                key=lambda x: x.sorting_order if x.sorting_order != 0 else float("inf")
            )

            await self._cache_store.set_async(cache_key, languages)
            _LOGGER.debug(
                "LanguagesQuery handled successfully with %d items", len(languages)
            )
            return GenericResult(succeeded=True, data=languages)

        except Exception as e:
            _LOGGER.exception(
                "Error occurred while handling LanguagesQuery: %s", pformat(query)
            )
            return GenericResult(
                succeeded=False, messages=["Failed to load languages.", str(e)]
            )
