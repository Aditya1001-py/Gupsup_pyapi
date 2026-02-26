from io import BytesIO
from logging import getLogger
from typing import List, Union
from fastapi import HTTPException
from pydantic import Field
from pymongo import InsertOne, UpdateOne
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR, HTTP_400_BAD_REQUEST

from ....core.base import BaseCommandHandler, UniqueId
from ....core.cache import ICacheStore, CacheKey
from ....core.config import AppConfig
from ....core.utils import (
    convert_image_to_webp,
    get_extension_from_mimetype,
)
from ....data.models.base import ExtendedAttributeType
from ....data.models.user import UserExtendedAttribute, User, ProfileDp
from ....data.repository import Repository
from ....helpers.bunny import IBunnyStorage, BunnyError
from ....schemas.commands import BaseImageUploadCommand
from ....schemas.context import UserContext
from ....schemas.responses import BaseResponse

_LOGGER = getLogger(__name__)


class ProfileDpCommand(BaseImageUploadCommand):
    """Command for uploading and modifying the user's profile image.

    Inherits:
        - mime_type: MIME type validation from BaseImageUploadCommand
        - base64_image: Base64 image data validation from BaseImageUploadCommand
    """

    pass


class ProfileDpResponse(BaseResponse):
    """Response containing URLs and IDs for uploaded user profile picture."""

    profile_dp_url: str = Field(
        ..., description="CDN URL of the uploaded profile picture"
    )
    profile_dp_id: str = Field(
        ..., description="Unique identifier for the uploaded profile picture"
    )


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


class ProfileDpCommandHandler(BaseCommandHandler):
    """Handler for uploading user profile display pictures to CDN."""

    def __init__(
        self,
        user_ctx: UserContext,
        settings: AppConfig,
        cache_store: ICacheStore,
        bunny_storage: IBunnyStorage,
        user_attribute_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._user_ctx = user_ctx
        self._settings = settings
        self._cache_store = cache_store
        self._bunny_storage = bunny_storage
        self._user_attribute_repo = user_attribute_repo

    async def handle(self, command: ProfileDpCommand) -> ProfileDpResponse:
        """Handle profile display picture upload command."""
        _LOGGER.info("Handling ProfileDpCommand for user ID: %s", self._user_ctx.id)
        try:
            # Validate base64 image data
            if not command.decoded_base64 or len(command.decoded_base64) == 0:
                raise HTTPException(
                    status_code=HTTP_400_BAD_REQUEST,
                    detail=["Invalid image data provided."],
                )

            # Convert image to WebP format for optimization
            image_bytes = BytesIO(command.decoded_base64)
            success, webp_bytes = convert_image_to_webp(image_bytes)

            if success and isinstance(webp_bytes, BytesIO):
                image_bytes = webp_bytes
                file_extension = "webp"
            else:
                file_extension = get_extension_from_mimetype(command.mime_type)

            # Generate unique filename
            filename = f"{str(UniqueId())}.{file_extension}"

            # Upload to CDN
            upload_url = await self._bunny_storage.upload_file_async(
                file=image_bytes, file_name=filename
            )
            _LOGGER.debug(
                "Profile picture uploaded to CDN for user ID: %s, URL: %s",
                self._user_ctx.id,
                upload_url,
            )

            # Create profile DP attribute
            dp_attribute = UserExtendedAttribute(
                _id=UniqueId(),
                type_id=ExtendedAttributeType.JSON.value,
                entity_id=self._user_ctx.id,
                key=UserExtendedAttribute.Keys.PROFILE_DP,
                key_value=ProfileDp(image_url=upload_url).model_dump(),
            )

            # Prepare database operations
            attribute_operations: List[Union[InsertOne, UpdateOne]] = [
                InsertOne(dp_attribute.model_dump())
            ]

            # Check for existing active profile DP
            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            active_dp = await user_attribute_coll.find_one(
                {
                    UserExtendedAttribute.F.IS_ACTIVE: True,
                    UserExtendedAttribute.F.ENTITY_ID: self._user_ctx.id,
                    UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                },
                {UserExtendedAttribute.F.ID: 1},
            )

            # Update or create active profile DP reference
            if active_dp and active_dp.get(UserExtendedAttribute.F.ID):
                attr_id = active_dp.get(UserExtendedAttribute.F.ID)
                attribute_operations.append(
                    UpdateOne(
                        {UserExtendedAttribute.F.ID: attr_id},
                        {
                            "$set": {
                                UserExtendedAttribute.F.TEXT: upload_url,
                                UserExtendedAttribute.F.EXTERNAL_ID: str(
                                    dp_attribute.id
                                ),
                            }
                        },
                    )
                )
            else:
                attribute_operations.append(
                    InsertOne(
                        UserExtendedAttribute(
                            _id=UniqueId(),
                            entity_id=self._user_ctx.id,
                            type_id=ExtendedAttributeType.TEXT.value,
                            key=UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                            text=upload_url,
                            external_id=str(dp_attribute.id),
                        ).model_dump()
                    )
                )

            # Execute database operations
            await user_attribute_coll.bulk_write(attribute_operations)

            # Invalidate user cache
            await remove_user_cache_async(self._cache_store, str(self._user_ctx.id))

            _LOGGER.info(
                "ProfileDpCommand handled successfully for user ID: %s",
                self._user_ctx.id,
            )

            return ProfileDpResponse(
                profile_dp_url=upload_url, profile_dp_id=str(dp_attribute.id)
            )

        except BunnyError as ex:
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[str(ex) if ex.details else ex.message],
            )

        except HTTPException:
            raise

        except Exception as ex:
            _LOGGER.exception(
                "Error occurred while handling ProfileDpCommand for user ID: %s",
                self._user_ctx.id,
            )
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=[
                    "An unexpected error occurred while uploading profile picture.",
                    str(ex),
                ],
            )
