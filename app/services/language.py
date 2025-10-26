from pprint import pformat
from abc import ABC, abstractmethod
from typing import Optional, cast
from ..db.repository import Repository
from ..models.language import Language
from ..core.logging import get_logger
from ..core.cache import CacheKey, ICacheStore
from ..dtos.contexts import RequestContext
from ..dtos.common import GenericResult

_LOGGER = get_logger(__name__)


class ILanguageService(ABC):
    """
    Interface for retrieving language information.
    """

    @abstractmethod
    async def get_language(
        self,
        id: Optional[str] = None,
        code: Optional[str] = None,
        bypass_cache: bool = False,
    ) -> GenericResult[Language]:
        raise NotImplementedError()


class LanguageService(ILanguageService):
    def __init__(
        self,
        cache_store: ICacheStore,
        request_ctx: RequestContext,
        language_repo: Repository[Language],
    ) -> None:
        self._cache_store = cache_store
        self._request_ctx = request_ctx
        self._language_repo = language_repo

    async def get_language(
        self,
        id: Optional[str] = None,
        code: Optional[str] = None,
        bypass_cache: bool = False,
    ) -> GenericResult[Language]:
        try:

            cache_key = self._cache_store.prepare_key(
                CacheKey(
                    key=f"{Language.__name__}:{"byid" if id else "bycode"}:{{0}}",
                    prefixes=[
                        f"{Language.__name__}:byid:{{0}}",
                        f"{Language.__name__}:bycode:{{0}}",
                    ],
                ),
                *list(filter(None, [id, code])),
            )

            if not bypass_cache:
                if _lang := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug("Cache hit for language: %s", cache_key)
                    return GenericResult(succeeded=True, data=cast(Language, _lang))

            filters: dict = {
                Language.Fields.IS_ACTIVE: True,
                Language.Fields.DELETED: False,
            }

            if id and len(id) == 24:
                filters[Language.Fields.ID] = id

            if code and len(code) == 2:
                filters[Language.Fields.CODE] = code

            if not any(
                k in filters for k in [Language.Fields.ID, Language.Fields.CODE]
            ):
                if not self._request_ctx.language_id:
                    raise ValueError(
                        "Language lookup failed: Either 'id', 'code', or context language_id must be provided."
                    )
                filters[Language.Fields.ID] = self._request_ctx.language_id

            if not (
                lang := await self._language_repo.get_async_collection().find_one(
                    filters
                )
            ):
                _LOGGER.warning(
                    "Language not found. Filters used:\n%s", pformat(filters)
                )
                raise ValueError("No matching language found for the given criteria.")

            lang = self._language_repo.to_entity(lang)
            await self._cache_store.set_async(cache_key, lang)
            _LOGGER.debug("Language cached under key: %s", cache_key)

            return GenericResult(succeeded=True, data=lang)

        except Exception as e:
            _LOGGER.exception("Unexpected error during language lookup:")
            return GenericResult.fail(
                ["Failed to fetch language. Please try again later.", str(e)]
            )
