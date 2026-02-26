from logging import getLogger
from fastapi import HTTPException
from starlette.status import (
    HTTP_404_NOT_FOUND,
    HTTP_500_INTERNAL_SERVER_ERROR,
)
from pydantic import Field

from ....core.base import UniqueId, BaseCommandHandler
from ....core.cache import ICacheStore, CacheKey
from ....data.models.base import ExtendedAttributeType
from ....data.models.language import Language
from ....data.models.user import User, UserExtendedAttribute
from ....data.repository import Repository
from ....schemas.commands import BaseCommand
from ....schemas.context import UserContext
from ....schemas.responses import MessageResponse


_LOGGER = getLogger(__name__)


async def remove_user_cache_async(store: ICacheStore, user_id: str) -> None:
    """Remove all cached data for a specific user.

    Args:
        store: Cache store instance
        user_id: User ID to remove from cache
    """
    cache_key = store.prepare_key(
        CacheKey(
            key=f"{User.__name__}:byid:{{0}}",
            prefixes=[f"{User.__name__}:byid:{{0}}:"],
        ),
        user_id,
    )
    prefixes = [store.prepare_key_prefix(x, user_id) for x in cache_key.prefixes]
    await store.remove_by_prefixes_async(prefixes)
    await store.remove_async(cache_key)


class UpdateUserCommand(BaseCommand):
    """Command model for updating user details."""

    name: str = Field(
        ..., min_length=1, max_length=100, description="Display name of the user."
    )
    language_id: UniqueId = Field(..., description="Preferred language ID of the user.")


class UpdateUserCommandHandler(BaseCommandHandler):
    """Handler for processing UpdateUserCommand."""

    def __init__(
        self,
        user_ctx: UserContext,
        cache_store: ICacheStore,
        user_repo: Repository[User],
        user_extended_repo: Repository[UserExtendedAttribute],
        language_repo: Repository[Language],
    ) -> None:
        self._user_ctx = user_ctx
        self._cache_store = cache_store
        self._user_repo = user_repo
        self._user_extended_repo = user_extended_repo
        self._language_repo = language_repo

    async def handle(self, command: UpdateUserCommand) -> MessageResponse:
        """Handle user update command.

        Args:
            command: Update command containing user details

        Returns:
            MessageResponse with success message

        Raises:
            HTTPException: If validation or update fails
        """
        _LOGGER.info("Handling UpdateUserCommand: %s", command)

        try:
            # Validate language exists
            lang_doc = await self._language_repo.get_async_collection().find_one(
                {
                    Language.F.ID: command.language_id,
                    Language.F.IS_ACTIVE: True,
                    Language.F.DELETED: False,
                }
            )
            if lang_doc is None:
                raise HTTPException(
                    status_code=HTTP_404_NOT_FOUND,
                    detail=["Preferred language not found or inactive."],
                )

            # Update user display name
            await self._user_repo.get_async_collection().update_one(
                {User.F.ID: self._user_ctx.id},
                {"$set": {User.F.DISPLAY_NAME: command.name}},
            )

            # Update or insert language preference
            await self._user_extended_repo.get_async_collection().update_one(
                {
                    UserExtendedAttribute.F.IS_ACTIVE: True,
                    UserExtendedAttribute.F.ENTITY_ID: self._user_ctx.id,
                    UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.LANGUAGE_ID,
                },
                {
                    "$set": {UserExtendedAttribute.F.DOC_ID: command.language_id},
                    "$setOnInsert": {
                        UserExtendedAttribute.F.ID: UniqueId(),
                        UserExtendedAttribute.F.ENTITY_ID: self._user_ctx.id,
                        UserExtendedAttribute.F.TYPE_ID: ExtendedAttributeType.DOCID.value,
                        UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.LANGUAGE_ID,
                        UserExtendedAttribute.F.IS_ACTIVE: True,
                    },
                },
                upsert=True,
            )

            # Invalidate user cache
            await remove_user_cache_async(self._cache_store, str(self._user_ctx.id))

            _LOGGER.info(
                "UpdateUserCommand handled successfully for user ID: %s",
                self._user_ctx.id,
            )
            return MessageResponse(messages=["User details updated successfully."])

        except HTTPException:
            raise

        except Exception as ex:
            _LOGGER.exception("Error occurred while Handling UpdateUserCommand")
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=["An error occurred while updating user details.", str(ex)],
            )
