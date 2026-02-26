from logging import getLogger
from typing import Optional, Tuple
from fastapi import HTTPException
from pydantic import Field
from pymongo import UpdateOne
from starlette.status import (
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_404_NOT_FOUND,
)

from ....core.utils import datetime_now
from ....core.base import BaseCommandHandler, UniqueId
from ....data.models.base import ExtendedAttributeType
from ....data.models.user import (
    User,
    UserExtendedAttribute,
    UserSignupStage,
)
from ....data.models.language import Language
from ....data.repository import Repository
from ....schemas.commands import BaseCommand
from ....schemas.context import UserContext
from ....schemas.enums import Gender
from ....schemas.responses import BaseResponse

_LOGGER = getLogger(__name__)


class CreateProfileCommand(BaseCommand):
    """Command to create a new user account."""

    name: str = Field(..., description="Full name of the user.")
    gender: Gender = Field(..., description="Gender of the user.")
    language_id: UniqueId = Field(
        ...,
        description="Preferred language ID of the user.",
    )

    def get_name_parts(self) -> Tuple[str, Optional[str]]:
        """
        Splits name into (first_name, last_name).

        If user provides only one name, last_name becomes None.
        """
        parts = self.name.strip().split(" ", 1)
        first = parts[0]
        last = parts[1] if len(parts) > 1 else None
        return first, last


class CreateProfileResponse(BaseResponse):
    """Response to create a new user account."""

    signup_stage: UserSignupStage = Field(
        ..., description="The signup stage of the user."
    )


class CreateProfileCommandHandler(BaseCommandHandler):
    """Handler for CreateProfileCommand."""

    def __init__(
        self,
        user_ctx: UserContext,
        user_repo: Repository[User],
        user_extended_repo: Repository[UserExtendedAttribute],
        language_repo: Repository[Language],
    ) -> None:
        self._user_ctx = user_ctx
        self._user_repo = user_repo
        self._user_extended_repo = user_extended_repo
        self._language_repo = language_repo

    async def handle(self, command: CreateProfileCommand) -> CreateProfileResponse:
        _LOGGER.debug("Handling CreateProfileCommand: %s", command)
        try:
            now = datetime_now()
            lang_doc = await self._language_repo.get_async_collection().find_one(
                {
                    Language.F.DELETED: False,
                    Language.F.IS_ACTIVE: True,
                    Language.F.ID: command.language_id,
                },
                {Language.F.ID: 1},
            )
            if not lang_doc:
                raise HTTPException(
                    status_code=HTTP_404_NOT_FOUND,
                    detail=[f"Language with ID {command.language_id} not found."],
                )

            first_name, last_name = command.get_name_parts()
            await self._user_repo.get_async_collection().update_one(
                {User.F.ID: self._user_ctx.id},
                {
                    "$set": {
                        User.F.FIRST_NAME: first_name,
                        User.F.LAST_NAME: last_name,
                        User.F.DISPLAY_NAME: command.name,
                        User.F.GENDER_ID: command.gender.value,
                        User.F.UPDATED_AT: now,
                        User.F.UPDATED_BY: self._user_ctx.id,
                    }
                },
            )
            _LOGGER.debug("Updated user profile for user ID %s", self._user_ctx.id)

            signup_stage = UserSignupStage.COMPLETED
            attribute_operations = [
                # Language ID attribute
                UpdateOne(
                    {
                        UserExtendedAttribute.F.ENTITY_ID: self._user_ctx.id,
                        UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.LANGUAGE_ID,
                        UserExtendedAttribute.F.IS_ACTIVE: True,
                    },
                    {
                        "$set": {UserExtendedAttribute.F.DOC_ID: command.language_id},
                        "$setOnInsert": {
                            UserExtendedAttribute.F.ID: UniqueId(),
                            UserExtendedAttribute.F.TYPE_ID: ExtendedAttributeType.DOCID.value,
                            UserExtendedAttribute.F.ENTITY_ID: self._user_ctx.id,
                            UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.LANGUAGE_ID,
                            UserExtendedAttribute.F.IS_ACTIVE: True,
                            UserExtendedAttribute.F.IS_READ_ONLY: False,
                            UserExtendedAttribute.F.CREATED_AT: now,
                        },
                    },
                    upsert=True,
                ),
                # Signup stage attribute
                UpdateOne(
                    {
                        UserExtendedAttribute.F.ENTITY_ID: self._user_ctx.id,
                        UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.SIGNUP_STAGE,
                        UserExtendedAttribute.F.IS_ACTIVE: True,
                    },
                    {
                        "$set": {
                            UserExtendedAttribute.F.INTEGER: signup_stage.value,
                        },
                        "$setOnInsert": {
                            UserExtendedAttribute.F.ID: UniqueId(),
                            UserExtendedAttribute.F.TYPE_ID: ExtendedAttributeType.INTEGER.value,
                            UserExtendedAttribute.F.ENTITY_ID: self._user_ctx.id,
                            UserExtendedAttribute.F.KEY: UserExtendedAttribute.Keys.SIGNUP_STAGE,
                            UserExtendedAttribute.F.IS_ACTIVE: True,
                            UserExtendedAttribute.F.IS_READ_ONLY: False,
                            UserExtendedAttribute.F.CREATED_AT: now,
                        },
                    },
                    upsert=True,
                ),
            ]

            await self._user_extended_repo.get_async_collection().bulk_write(
                attribute_operations
            )

            return CreateProfileResponse(signup_stage=signup_stage)

        except Exception as ex:
            _LOGGER.error("Error in CreateProfileCommandHandler: %s", ex)
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=["An error occurred while creating the user profile.", str(ex)],
            )
