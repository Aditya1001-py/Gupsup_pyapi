from io import BytesIO
from bson import ObjectId
from pymongo import UpdateOne
from datetime import datetime, timezone
from typing import List

from .commands import AddLeaderCommand, RemoveLeaderCommand
from .responses import AddLeaderResponse, LeaderImage
from ....db.repository import Repository
from ....models.iconicleader import IconicLeaderImage, IconicLeader
from ....dtos.common import GenericResult, Result
from ....core.utils import compress_image, get_extension_from_mimetype
from ....models.user import UserPoliticalParty
from ....models.politicalparty import PoliticalPartyLeader
from ....dtos.contexts import UserContext
from ....core.base import BaseCommandHandler
from ....helpers.bunny import IBunnyStorage


class AddLeaderCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        user_ctx: UserContext,
        bunny_storage: IBunnyStorage,
        leader_repo: Repository[IconicLeader],
        party_leader_repo: Repository[PoliticalPartyLeader],
        user_party_repo: Repository[UserPoliticalParty],
    ) -> None:
        self._user_ctx = user_ctx
        self._user_party_repo = user_party_repo
        self._leader_repo = leader_repo
        self._party_leader_repo = party_leader_repo
        self._bunny_storage = bunny_storage

    async def handle(
        self, command: AddLeaderCommand
    ) -> GenericResult[AddLeaderResponse]:
        try:

            # Fetch the user's primary active political party
            user_party_coll = self._user_party_repo.get_async_collection()
            entity = await user_party_coll.find_one(
                {
                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                    UserPoliticalParty.Fields.IS_PRIMARY: True,
                    UserPoliticalParty.Fields.DELETED: False,
                    UserPoliticalParty.Fields.USER_ID: self._user_ctx.id,
                    UserPoliticalParty.Fields.PARTY_ID: command.party_id,
                    UserPoliticalParty.Fields.STATE_ID: command.state_id,
                },
                {
                    UserPoliticalParty.Fields.ID: 1,
                    UserPoliticalParty.Fields.LEADER_IDS: 1,
                },
            )
            if not entity:
                return GenericResult.fail(
                    ["No matching party found for the provided state ID and party ID."]
                )

            # Process images
            iconic_images: List[IconicLeaderImage] = []
            for img in command.images:
                img_bytes = BytesIO(img.decoded_base64)
                success, compressed_image = compress_image(img_bytes, 300)
                if success and isinstance(compressed_image, BytesIO):
                    img_bytes = compressed_image

                filename = (
                    f"{str(ObjectId())}.{get_extension_from_mimetype(img.mime_type)}"
                )
                _result = await self._bunny_storage.upload_file_async(
                    img_bytes, file_name=filename
                )
                if not _result.succeeded or _result.data is None:
                    return GenericResult.fail(_result.messages)

                iconic_images.append(
                    IconicLeaderImage(type_id=img.type_id.value, image_url=_result.data)
                )

            _leader_ids = entity.get(UserPoliticalParty.Fields.LEADER_IDS, [])
            leader = IconicLeader(
                _id=str(ObjectId()),
                created_by=self._user_ctx.id,  # type: ignore
                images=iconic_images,
                sorting_order=len(_leader_ids) + 100,
                is_public=False,
            )

            party_leader = PoliticalPartyLeader(
                _id=str(ObjectId()),
                leader_id=leader.id,  # type: ignore
                party_id=command.party_id,
                state_ids=[command.state_id],
                sorting_order=leader.sorting_order,
                created_by=self._user_ctx.id,  # type: ignore
            )
            await self._leader_repo.insert_async(leader)
            await self._party_leader_repo.insert_async(party_leader)
            if command.is_active:
                _leader_ids.append(leader.id)
                await user_party_coll.update_one(
                    {
                        UserPoliticalParty.Fields.ID: entity.get(
                            UserPoliticalParty.Fields.ID
                        )
                    },
                    {
                        "$set": {
                            UserPoliticalParty.Fields.LEADER_IDS: _leader_ids,
                            UserPoliticalParty.Fields.MODIFIED_AT: datetime.now(
                                timezone.utc
                            ),
                            UserPoliticalParty.Fields.MODIFIED_BY: self._user_ctx.id,
                        }
                    },
                )

            return GenericResult(
                succeeded=True,
                data=AddLeaderResponse(
                    id=leader.id,  # type: ignore
                    name=leader.name,
                    images=[
                        LeaderImage(type_id=x.image_type, image_url=x.image_url)
                        for x in leader.images
                    ],
                    is_private=True,
                    is_active=command.is_active,
                ),
            )

        except Exception as e:
            return GenericResult.fail(["An error occurred while adding leader", str(e)])


class RemoveLeaderCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        user_ctx: UserContext,
        leader_repo: Repository[IconicLeader],
        party_leader_repo: Repository[PoliticalPartyLeader],
        user_party_repo: Repository[UserPoliticalParty],
    ) -> None:
        self._user_ctx = user_ctx
        self._user_party_repo = user_party_repo
        self._leader_repo = leader_repo
        self._party_leader_repo = party_leader_repo

    async def handle(self, command: RemoveLeaderCommand) -> Result:
        try:

            entity = await self._leader_repo.get_async_collection().find_one(
                {
                    IconicLeader.Fields.ID: command.id,
                    IconicLeader.Fields.CREATED_BY: self._user_ctx.id,
                    IconicLeader.Fields.DELETED: False,
                    IconicLeader.Fields.IS_ACTIVE: True,
                },
                {IconicLeader.Fields.ID: 1},
            )
            if not entity:
                return Result.fail(["No leader found for the given ID."])

            user_party_coll = self._user_party_repo.get_async_collection()
            cursor = user_party_coll.find(
                {
                    UserPoliticalParty.Fields.DELETED: False,
                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                    UserPoliticalParty.Fields.USER_ID: self._user_ctx.id,
                    UserPoliticalParty.Fields.STATE_ID: command.state_id,
                },
                {
                    UserPoliticalParty.Fields.ID: 1,
                    UserPoliticalParty.Fields.PARTY_ID: 1,
                    UserPoliticalParty.Fields.LEADER_IDS: 1,
                },
            )
            entities = await cursor.to_list(None)
            if not entities:
                return Result.fail(["User has no party selected for the given state."])

            dtnow = datetime.now(timezone.utc)
            operations = []
            for ent in entities:
                leader_ids = ent.get(UserPoliticalParty.Fields.LEADER_IDS, [])
                if command.id in leader_ids:
                    leader_ids.remove(command.id)
                    operations.append(
                        UpdateOne(
                            {
                                UserPoliticalParty.Fields.ID: ent.get(
                                    UserPoliticalParty.Fields.ID
                                )
                            },
                            {
                                "$set": {
                                    UserPoliticalParty.Fields.LEADER_IDS: leader_ids,
                                    UserPoliticalParty.Fields.MODIFIED_AT: dtnow,
                                    UserPoliticalParty.Fields.MODIFIED_BY: self._user_ctx.id,
                                }
                            },
                        )
                    )

            if operations:
                await user_party_coll.bulk_write(operations)

            party_leader_coll = self._party_leader_repo.get_async_collection()
            cursor = party_leader_coll.find(
                {
                    PoliticalPartyLeader.Fields.LEADER_ID: command.id,
                    PoliticalPartyLeader.Fields.DELETED: False,
                    PoliticalPartyLeader.Fields.IS_ACTIVE: True,
                    PoliticalPartyLeader.Fields.PARTY_ID: command.party_id,
                    PoliticalPartyLeader.Fields.CREATED_BY: self._user_ctx.id,
                    PoliticalPartyLeader.Fields.IS_PUBLIC: False,
                },
                {
                    PoliticalPartyLeader.Fields.ID: 1,
                    PoliticalPartyLeader.Fields.STATE_IDS: 1,
                },
            )
            entities = await cursor.to_list(None)

            operations = []
            for ent in entities:
                state_ids = ent.get(PoliticalPartyLeader.Fields.STATE_IDS, [])
                if command.state_id in state_ids:
                    state_ids.remove(command.state_id)
                    operations.append(
                        UpdateOne(
                            {
                                PoliticalPartyLeader.Fields.ID: ent.get(
                                    PoliticalPartyLeader.Fields.ID
                                )
                            },
                            {
                                "$set": {
                                    PoliticalPartyLeader.Fields.STATE_IDS: state_ids,
                                    PoliticalPartyLeader.Fields.MODIFIED_AT: dtnow,
                                    PoliticalPartyLeader.Fields.MODIFIED_BY: self._user_ctx.id,
                                    PoliticalPartyLeader.Fields.DELETED: (
                                        False if state_ids else True
                                    ),
                                }
                            },
                        )
                    )

            if operations:
                await party_leader_coll.bulk_write(operations)

            return Result(succeeded=True, messages=["Leader removed successfully."])

        except Exception as e:
            return GenericResult.fail(
                ["An error occurred while removing the leader.", str(e)]
            )
