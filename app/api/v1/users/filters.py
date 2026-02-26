from logging import getLogger
from typing import List, Optional
from fastapi import HTTPException
from pydantic import Field
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

from ....core.base import BaseQueryHandler, UniqueId
from ....core.cache import ICacheStore
from ....data.models.language import Language
from ....data.models.taxonomy import Taxonomy, TaxonomyTerm
from ....data.repository import Repository
from ....schemas.base import CacheableModel
from ....schemas.responses import BaseResponse

_LOGGER = getLogger(__name__)


class UserFiltersQuery(CacheableModel):
    """Query to fetch filter metadata for user listing."""

    __cache_key__ = "UserFiltersQuery:list"

    def model_post_init(self, __context) -> None:
        super().model_post_init(__context)
        self.cache_ttl = 60 * 60 * 24  # 1 day


class LanguageItem(BaseResponse):
    """Language item for filtering users."""

    id: str = Field(..., description="Unique identifier for the language.")
    code: str = Field(..., description="Language code (e.g., 'en', 'hi').")
    title: str = Field(..., description="Display title of the language.")
    alt_title: Optional[str] = Field(
        default=None, description="Localized alternative title."
    )
    icon_text: Optional[str] = Field(
        default=None, description="Text or emoji representation of the language icon."
    )


class UserTagItem(BaseResponse):
    """Tag item for filtering users."""

    id: UniqueId = Field(..., description="Unique identifier of the tag.")
    name: str = Field(..., description="Name of the tag.")


class UserFiltersResponse(BaseResponse):
    """Response model for user filters."""

    languages: List[LanguageItem] = Field(
        default_factory=list, description="Available languages for filtering users."
    )
    tags: List[UserTagItem] = Field(
        default_factory=list, description="Available tags for filtering users."
    )


class UserFiltersQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        language_repo: Repository[Language],
        taxonomy_term_repo: Repository[TaxonomyTerm],
    ) -> None:
        self._cache_store = cache_store
        self._language_repo = language_repo
        self._taxonomy_term_repo = taxonomy_term_repo

    async def handle(self, query: UserFiltersQuery) -> UserFiltersResponse:
        _LOGGER.info("Handling UserFiltersQuery %s", query)
        try:
            cache_key = query.prepare_cache_key(self._cache_store)
            if not query.bypass_cache:
                if cached := await self._cache_store.get_async(cache_key):
                    _LOGGER.debug(
                        "Cache hit for UserFiltersQuery with key %s", cache_key
                    )
                    return cached

            _LOGGER.debug("Cache miss for UserFiltersQuery with key %s", cache_key)

            # Fetch languages with projection for optimization
            language_docs = (
                await self._language_repo.get_async_collection()
                .find(
                    {Language.F.IS_ACTIVE: True, Language.F.DELETED: False},
                    {
                        Language.F.ID: 1,
                        Language.F.CODE: 1,
                        Language.F.NAME: 1,
                        Language.F.ALT_NAME: 1,
                        Language.F.ICON_TEXT: 1,
                        Language.F.SORTING_ORDER: 1,
                    },
                )
                .sort(Language.F.SORTING_ORDER, 1)
                .to_list(None)
            )

            languages: List[LanguageItem] = [
                LanguageItem(
                    id=str(doc[Language.F.ID]),
                    code=doc.get(Language.F.CODE),
                    title=doc.get(Language.F.NAME),
                    alt_title=doc.get(Language.F.ALT_NAME),
                    icon_text=doc.get(Language.F.ICON_TEXT),
                )
                for doc in language_docs
                if isinstance(doc, dict)
            ]

            # Fetch user tags with projection for optimization
            term_docs = (
                await self._taxonomy_term_repo.get_async_collection()
                .find(
                    {
                        TaxonomyTerm.F.TAXONOMY_ID: UniqueId(Taxonomy.I.USER_TAG),
                        TaxonomyTerm.F.IS_ACTIVE: True,
                        TaxonomyTerm.F.DELETED: False,
                    },
                    {
                        TaxonomyTerm.F.ID: 1,
                        TaxonomyTerm.F.NAME: 1,
                        TaxonomyTerm.F.SORT_ORDER: 1,
                    },
                )
                .sort(TaxonomyTerm.F.SORT_ORDER, 1)
                .to_list(None)
            )

            tags = [
                UserTagItem(
                    id=str(doc.get(TaxonomyTerm.F.ID)),
                    name=doc.get(TaxonomyTerm.F.NAME),
                )
                for doc in term_docs
                if isinstance(doc, dict)
            ]

            response = UserFiltersResponse(languages=languages, tags=tags)

            await self._cache_store.set_async(cache_key, response)

            _LOGGER.info("UserFiltersQuery handled successfully.")
            return response

        except Exception as exc:
            _LOGGER.exception("Error occurred while handling UserFiltersQuery")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An unexpected error occurred. Please try again later.",
                    str(exc),
                ],
            )
