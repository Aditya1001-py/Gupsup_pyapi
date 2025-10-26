from enum import Enum
from io import BytesIO
from typing import List, Union
from bson import ObjectId
from fastapi import BackgroundTasks
from pprint import pformat
from requests import get as http_get
from pymongo import InsertOne, ReplaceOne, UpdateOne
from datetime import datetime, timezone
from ....db.repository import Repository
from ....dtos.common import Result, GenericResult
from ....dtos.contexts import RequestContext
from ....core.logging import get_logger
from ....core.constants import PLAY_CONSOLE_TEST_PHONE_NUMBER
from ....core.utils import (
    type_to_json,
    remove_image_bg,
    json_to_type,
    get_extension_from_mimetype,
    convert_image_to_webp,
)
from ....services.locker import ILockerService, LOCK_KEY_PREFIXES
from ....services.parties import IPartyService
from ....helpers.bunny import IBunnyStorage
from ....core.base import BaseCommandHandler
from ....core.config import Settings
from ....core.cache import ICacheStore, CacheKey
from ....models.base import ExtendedAttributeType
from ....models.user import (
    UserExtendedAttribute,
    UserPoliticalPartyTemplateConfig,
    PosterTemplateConfigJsonModel,
    ProfileDpJsonModel,
    User,
    UserPoliticalParty,
)
from ....models.iconicleader import IconicLeader
from ....models.poster import PosterTemplate
from ....models.countrystate import CountryState, CountryDistrict, CountryStateParty
from ....models.politicalparty import PoliticalPartyTemplate, PoliticalParty
from ....models.language import Language
from ....helpers.mixpanel import IMixpanelClient
from .mixpanel_tasks import set_user_party_detail
from .responses import ProfileImageBGRemoveResponse, UploadProfileDpResponse
from .commands import (
    RemoveProfileDpCommand,
    SignupCommand,
    ChangeStateCommand,
    ChangeDistrictCommand,
    ChangePartyCommand,
    ChangeLeaderCommand,
    ChangeTemplateCommand,
    ModifyCommand,
    UploadProfileDpCommand,
    ProfileImageBGRemoveCommand,
    ChangeLanguageCommand,
)

_LOGGER = get_logger(__name__)


async def remove_user_cache_async(store: ICacheStore, id: str) -> None:
    cache_key = store.prepare_key(
        CacheKey(
            key=f"{User.__name__}:byid:{{0}}",
            prefixes=[f"{User.__name__}:byid:{{0}}", f"{User.__name__}:byid:{{0}}:"],
        ),
        id,
    )
    prefixes = [store.prepare_key_prefix(x, id) for x in cache_key.prefixes]
    await store.remove_by_prefixes_async(prefixes)
    await store.remove_async(cache_key)


class SignupCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        lock_service: ILockerService,
        user_repo: Repository[User],
        user_attribute_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._cache_store = cache_store
        self._lock_service = lock_service
        self._user_repo = user_repo
        self._user_attribute_repo = user_attribute_repo

    async def handle(self, command: SignupCommand) -> Result:

        try:
            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            cursor = user_attribute_coll.find(
                {
                    UserExtendedAttribute.Fields.ENTITY_ID: command.id,
                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                    UserExtendedAttribute.Fields.KEY: {
                        "$in": [
                            UserExtendedAttribute.Keys.IS_SIGNUP_COMPLETED,
                            UserExtendedAttribute.Keys.IS_PRIMARY_PHONE_HAS_WHATSAPP,
                            UserExtendedAttribute.Keys.DESIGNATION,
                            UserExtendedAttribute.Keys.SIGNUP_REFERRAL_CODE,
                        ]
                    },
                }
            )
            attributes = await self._user_attribute_repo.to_entities_async(cursor)
            sinup_attribute = next(
                (
                    x
                    for x in attributes
                    if x.key == UserExtendedAttribute.Keys.IS_SIGNUP_COMPLETED
                ),
                None,
            )
            if sinup_attribute and sinup_attribute.boolean:
                return Result(
                    True,
                    ["The signup process has already been completed for this user."],
                )

            user_coll = self._user_repo.get_async_collection()
            datetime_now = datetime.now(timezone.utc)
            phone_lock_key = LOCK_KEY_PREFIXES.get("phone", "phone:{}").format(
                command.phone_number
            )
            async with await self._lock_service.acquire(phone_lock_key, 10):
                cursor = user_coll.find(
                    {
                        User.Fields.DELETED: False,
                        User.Fields.PHONE_NUMBER: command.phone_number,
                        User.Fields.ID: {"$ne": command.id},
                    },
                    {User.Fields.ID: 1},
                ).limit(1)
                entities = await cursor.to_list(length=1)
                if entities and command.phone_number != PLAY_CONSOLE_TEST_PHONE_NUMBER:
                    return Result.fail(
                        [
                            "The phone number is already in use. Please provide a different one."
                        ]
                    )

                result = await user_coll.update_one(
                    {
                        User.Fields.ID: command.id,
                        User.Fields.DELETED: False,
                        User.Fields.IS_ACTIVE: True,
                    },
                    {
                        "$set": {
                            User.Fields.DISPLAY_NAME: command.display_name,
                            User.Fields.DIALCODE: command.dialcode,
                            User.Fields.PHONE_NUMBER: command.phone_number,
                            User.Fields.MODIFIED_AT: datetime_now,
                            User.Fields.MODIFIED_BY: command.id,
                        }
                    },
                )
                if result.modified_count <= 0:
                    raise RuntimeError(
                        "Update failed. No changes made. Try again later."
                    )

            attribute_operations = []

            def append_operation(akey, atype, avalue):
                if avalue is None:
                    return
                attr = next(
                    (x for x in attributes if x.key == akey),
                    UserExtendedAttribute(
                        type_id=atype, key=akey, entity_id=command.id, is_readonly=True
                    ),
                )
                attr = UserExtendedAttribute.set_prop_value(attr, atype, avalue)
                if not attr.id:
                    attr.id = str(ObjectId())
                    attribute_operations.append(InsertOne(attr.model_dump()))
                    return
                attribute_operations.append(
                    ReplaceOne(
                        {UserExtendedAttribute.Fields.ID: attr.id}, attr.model_dump()
                    )
                )

            append_operation(
                UserExtendedAttribute.Keys.IS_SIGNUP_COMPLETED,
                ExtendedAttributeType.Boolean,
                True,
            )
            append_operation(
                UserExtendedAttribute.Keys.IS_PRIMARY_PHONE_HAS_WHATSAPP,
                ExtendedAttributeType.Boolean,
                command.is_whatsapp_enabled,
            )
            append_operation(
                UserExtendedAttribute.Keys.DESIGNATION,
                ExtendedAttributeType.Text,
                command.designation,
            )
            append_operation(
                UserExtendedAttribute.Keys.SIGNUP_REFERRAL_CODE,
                ExtendedAttributeType.Text,
                command.referral_code,
            )

            if attribute_operations:
                await user_attribute_coll.bulk_write(attribute_operations)

            await remove_user_cache_async(self._cache_store, command.id)

            return Result(True, ["User data has been successfully updated."])
        except Exception as e:
            return Result.fail(
                ["Failed to update signup information. Please try again later.", str(e)]
            )


class ChangeStateCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        state_repo: Repository[CountryState],
        user_party_repo: Repository[UserPoliticalParty],
        mixpanel: IMixpanelClient,
    ) -> None:
        self._cache_store = cache_store
        self._state_repo = state_repo
        self._user_party_repo = user_party_repo
        self._mixpanel = mixpanel

    async def handle(self, command: ChangeStateCommand) -> Result:
        try:
            country_state = await self._state_repo.get_async_collection().find_one(
                {
                    CountryState.Fields.ID: command.state_id,
                    CountryState.Fields.IS_ACTIVE: True,
                    CountryState.Fields.DELETED: False,
                },
                {CountryState.Fields.ID: 1, CountryState.Fields.NAME: 1},
            )
            if not country_state:
                return Result.fail(
                    [
                        f"Invalid state ID [{command.state_id}]: No active state found in the system."
                    ]
                )

            user_party_coll = self._user_party_repo.get_async_collection()
            user_party = await user_party_coll.find_one(
                {
                    UserPoliticalParty.Fields.DELETED: False,
                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                    UserPoliticalParty.Fields.IS_PRIMARY: True,
                    UserPoliticalParty.Fields.USER_ID: command.id,
                    UserPoliticalParty.Fields.STATE_ID: command.state_id,
                },
                {UserPoliticalParty.Fields.ID: 1},
            )

            profile_props = {
                "country_state_id": command.state_id,
                "country_state_name": country_state.get(CountryState.Fields.NAME),
            }

            if user_party:
                self._mixpanel.set_user_profile(command.id, profile_props)
                return Result(True, ["State updated successfully."])

            user_party = UserPoliticalParty(
                _id=str(ObjectId()),
                user_id=command.id,
                state_id=command.state_id,
                is_primary=True,
                created_by=command.id,
            )
            await self._user_party_repo.insert_async(user_party)
            await user_party_coll.update_many(
                {
                    UserPoliticalParty.Fields.DELETED: False,
                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                    UserPoliticalParty.Fields.IS_PRIMARY: True,
                    UserPoliticalParty.Fields.USER_ID: command.id,
                    UserPoliticalParty.Fields.ID: {"$ne": user_party.id},
                },
                {
                    "$set": {
                        UserPoliticalParty.Fields.DELETED: True,
                        UserPoliticalParty.Fields.MODIFIED_AT: datetime.now(
                            timezone.utc
                        ),
                        UserPoliticalParty.Fields.MODIFIED_BY: command.id,
                    }
                },
            )

            self._mixpanel.set_user_profile(command.id, profile_props)
            await remove_user_cache_async(self._cache_store, command.id)
            return Result(True, ["State updated successfully."])

        except Exception as e:
            return Result.fail(
                ["Failed to update party information. Please try again later.", str(e)]
            )


class ChangeDistrictCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        state_repo: Repository[CountryState],
        user_party_repo: Repository[UserPoliticalParty],
        mixpanel: IMixpanelClient,
    ) -> None:
        self._cache_store = cache_store
        self._state_repo = state_repo
        self._user_party_repo = user_party_repo
        self._mixpanel = mixpanel

    async def handle(self, command: ChangeDistrictCommand) -> Result:
        try:
            # Step 1: Define the pipeline for state and district validation
            pipeline = [
                # Step 1: Match the state with the given state_id and validate if it's active
                {
                    "$match": {
                        CountryState.Fields.ID: command.state_id,
                        CountryState.Fields.IS_ACTIVE: True,
                        CountryState.Fields.DELETED: False,
                    }
                },
                # Step 2: Lookup for districts in the same state with the given district_id
                {
                    "$lookup": {
                        "from": CountryDistrict.__collection__,
                        "localField": CountryState.Fields.ID,
                        "foreignField": CountryDistrict.Fields.STATE_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    CountryDistrict.Fields.ID: command.district_id,
                                    CountryDistrict.Fields.IS_ACTIVE: True,
                                    CountryDistrict.Fields.DELETED: False,
                                }
                            },
                            {
                                "$project": {
                                    CountryDistrict.Fields.ID: 1,
                                    CountryDistrict.Fields.NAME: 1,
                                }
                            },
                        ],
                        "as": "districts",
                    }
                },
                # Step 3: Unwind districts array and ignore null or empty arrays
                {
                    "$unwind": {
                        "path": "$districts",
                        "preserveNullAndEmptyArrays": False,
                    }
                },
                # Step 4: Final projection to return only the state ID
                {
                    "$project": {
                        CountryState.Fields.ID: 1,
                        CountryState.Fields.NAME: 1,
                        "districtId": f"$districts.{CountryDistrict.Fields.ID}",
                        "districtName": f"$districts.{CountryDistrict.Fields.NAME}",
                    }
                },
            ]

            # Step 2: Execute the aggregation pipeline
            cursor = self._state_repo.get_async_collection().aggregate(pipeline)
            if not (entities := await cursor.to_list(length=1)):
                return Result.fail(
                    [
                        "Invalid state or district: No valid relationship found in the system."
                    ]
                )

            relation_entity = next(iter(entities), {})

            # Step 3: Check if the user has a primary political party
            entities = await self._user_party_repo.get_all_async(
                func=lambda x: {
                    **x,
                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                    UserPoliticalParty.Fields.IS_PRIMARY: True,
                    UserPoliticalParty.Fields.USER_ID: command.id,
                    UserPoliticalParty.Fields.STATE_ID: command.state_id,
                },
                include_deleted=False,
            )

            # Step 4: Handle updating or creating the district relationship
            if not (entity := next(iter(entities), None)):
                return Result(
                    False, ["No state has been selected. Please select a state first."]
                )

            # Update the existing entity
            entity.district_id = command.district_id
            entity.modified_at = datetime.now(timezone.utc)
            entity.modified_by = command.id

            await self._user_party_repo.update_async(entity)

            self._mixpanel.set_user_profile(
                command.id,
                {
                    "country_district_id": command.district_id,
                    "country_district_name": relation_entity.get("districtName", ""),
                },
            )
            await remove_user_cache_async(self._cache_store, command.id)
            return Result(True, ["District updated successfully."])

        except Exception as e:
            return Result.fail(
                [
                    "Failed to update district information. Please try again later.",
                    str(e),
                ]
            )


class ChangePartyCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        state_repo: Repository[CountryState],
        user_party_repo: Repository[UserPoliticalParty],
        party_service: IPartyService,
        request_ctx: RequestContext,
    ) -> None:
        self._cache_store = cache_store
        self._state_repo = state_repo
        self._user_party_repo = user_party_repo
        self._party_service = party_service
        self._request_ctx = request_ctx

    @property
    def tasks(self) -> BackgroundTasks:
        return self._tasks

    @tasks.setter
    def tasks(self, _tasks: BackgroundTasks) -> None:
        self._tasks = _tasks

    async def handle(self, command: ChangePartyCommand) -> Result:
        try:
            # Step 1: Define the pipeline for state and party validation
            pipeline = [
                # Step 1: Match the state with the given state_id and validate if it's active
                {
                    "$match": {
                        CountryState.Fields.ID: command.state_id,
                        CountryState.Fields.IS_ACTIVE: True,
                        CountryState.Fields.DELETED: False,
                    }
                },
                # Step 2: Lookup for parties in the same state with the given party_id
                {
                    "$lookup": {
                        "from": CountryStateParty.__collection__,
                        "let": {"stateId": f"${CountryState.Fields.ID}"},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$and": [
                                            {
                                                "$eq": [
                                                    f"${CountryStateParty.Fields.STATE_ID}",
                                                    "$$stateId",
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    f"${CountryStateParty.Fields.PARTY_ID}",
                                                    command.party_id,
                                                ]
                                            },
                                            {
                                                "$eq": [
                                                    f"${CountryStateParty.Fields.IS_ACTIVE}",
                                                    True,
                                                ]
                                            },
                                        ]
                                    }
                                }
                            },
                            {
                                "$lookup": {
                                    "from": PoliticalParty.__collection__,
                                    "let": {
                                        "partyId": f"${CountryStateParty.Fields.PARTY_ID}"
                                    },
                                    "pipeline": [
                                        {
                                            "$match": {
                                                "$expr": {
                                                    "$and": [
                                                        {
                                                            "$eq": [
                                                                f"${PoliticalParty.Fields.ID}",
                                                                "$$partyId",
                                                            ]
                                                        },
                                                        {
                                                            "$eq": [
                                                                f"${PoliticalParty.Fields.IS_ACTIVE}",
                                                                True,
                                                            ]
                                                        },
                                                        {
                                                            "$eq": [
                                                                f"${PoliticalParty.Fields.DELETED}",
                                                                False,
                                                            ]
                                                        },
                                                    ]
                                                }
                                            }
                                        },
                                        {"$project": {PoliticalParty.Fields.ID: 1}},
                                    ],
                                    "as": "partyData",
                                }
                            },
                            {
                                "$unwind": {
                                    "path": "$partyData",
                                    "preserveNullAndEmptyArrays": False,
                                }
                            },
                            {"$project": {CountryStateParty.Fields.PARTY_ID: 1}},
                        ],
                        "as": "parties",
                    }
                },
                # Step 3: Unwind parties array and ignore null or empty arrays
                {"$unwind": {"path": "$parties", "preserveNullAndEmptyArrays": False}},
                # Step 4: Final projection to return only the state ID
                {"$project": {CountryState.Fields.ID: 1}},
            ]

            # Step 2: Execute the aggregation pipeline
            cursor = self._state_repo.get_async_collection().aggregate(pipeline)
            entities = await cursor.to_list(length=1)
            if not entities:
                return Result.fail(
                    [
                        "Invalid state or party: No valid relationship found in the system."
                    ]
                )

            # Step 3: Check if the user has a primary political party
            entities = await self._user_party_repo.get_all_async(
                func=lambda x: {
                    **x,
                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                    UserPoliticalParty.Fields.USER_ID: command.id,
                    UserPoliticalParty.Fields.STATE_ID: command.state_id,
                },
                include_deleted=False,
            )

            # Step 4: Handle updating or creating the party relationship
            datetime_now = datetime.now(timezone.utc)
            party_entity = next(
                (
                    x
                    for x in entities
                    if x.party_id is None or x.party_id == command.party_id
                ),
                None,
            )
            primary_entity = next((x for x in entities if x.is_primary), None)

            leaders_result = await self._party_service.get_leaders(
                party_id=command.party_id, state_id=command.state_id, bypass_cache=True
            )
            leader_ids = (
                [x.id for x in leaders_result.data]
                if leaders_result.succeeded and leaders_result.data
                else []
            )

            # Create a new party entity if not found
            if not party_entity:
                party_entity = UserPoliticalParty(
                    _id=str(ObjectId()),
                    user_id=command.id,
                    state_id=command.state_id,
                    district_id=primary_entity.district_id if primary_entity else None,
                    party_id=command.party_id,
                    is_primary=True,
                    leader_ids=leader_ids,
                    created_by=command.id,
                )
                await self._user_party_repo.insert_async(party_entity)

            # Update the party entity to set as primary if needed
            if not party_entity.is_primary or party_entity.party_id is None:
                party_entity.is_primary = True
                party_entity.party_id = command.party_id
                party_entity.leader_ids = leader_ids
                party_entity.modified_at = datetime_now
                party_entity.modified_by = command.id
                await self._user_party_repo.update_async(party_entity)

            # Revoke primary status from the previous party entity
            if primary_entity and primary_entity.party_id != command.party_id:
                primary_entity.is_primary = False
                primary_entity.leader_ids = leader_ids
                primary_entity.modified_at = datetime_now
                primary_entity.modified_by = command.id
                await self._user_party_repo.update_async(primary_entity)

            self.tasks.add_task(
                set_user_party_detail, party_entity, self._request_ctx.device_id
            )
            await remove_user_cache_async(self._cache_store, command.id)
            return Result(True, ["Party updated successfully."])

        except Exception as e:
            return Result.fail(
                ["Failed to update party information. Please try again later.", str(e)]
            )


class ChangeLeaderCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        user_party_repo: Repository[UserPoliticalParty],
        leader_repo: Repository[IconicLeader],
    ) -> None:
        self._cache_store = cache_store
        self._user_party_repo = user_party_repo
        self._leader_repo = leader_repo

    async def handle(self, command: ChangeLeaderCommand) -> Result:
        try:

            # Check if the user has a primary party in the given state
            entities = await self._user_party_repo.get_all_async(
                func=lambda x: {
                    **x,
                    UserPoliticalParty.Fields.IS_ACTIVE: True,
                    UserPoliticalParty.Fields.IS_PRIMARY: True,
                    UserPoliticalParty.Fields.USER_ID: command.id,
                    UserPoliticalParty.Fields.STATE_ID: command.state_id,
                    UserPoliticalParty.Fields.PARTY_ID: command.party_id,
                },
                include_deleted=False,
            )

            party_entity = next((x for x in entities), None)
            if not party_entity:
                return Result.fail(
                    [
                        "No party has been selected for this state. Please select a party first."
                    ]
                )

            valid_leader_ids = []
            if command.leader_ids:
                # Fetch leaders with the provided IDs
                if not (
                    entities := await self._leader_repo.get_by_ids_async(
                        command.leader_ids, False
                    )
                ):
                    return Result.fail(
                        ["Invalid leader IDs: No active leader found in the system."]
                    )

                # Validate leaders

                if not (
                    valid_leader_ids := [
                        ent.id
                        for ent in entities
                        if ent.id
                        and ent.is_active
                        and (  # Check if the leader is active
                            ent.is_public
                            or ent.created_by
                            == command.id  # Either public or created by the user
                        )
                    ]
                ):
                    return Result.fail(
                        [
                            "No valid leader IDs were found for the update. Please try again with different IDs."
                        ]
                    )
                valid_leader_ids = sorted(
                    valid_leader_ids, key=lambda x: command.leader_ids.index(x)
                )

            # Update the party with valid leader IDs
            party_entity.leader_ids = valid_leader_ids
            party_entity.modified_at = datetime.now(timezone.utc)
            party_entity.modified_by = command.id
            await self._user_party_repo.update_async(party_entity)
            await remove_user_cache_async(self._cache_store, command.id)
            return Result(True, ["Party leaders updated successfully."])

        except Exception as e:
            return Result.fail(
                ["Failed to update party leaders. Please try again later.", str(e)]
            )


class ChangeTemplateCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        poster_template_repo: Repository[PosterTemplate],
        party_template_repo: Repository[PoliticalPartyTemplate],
        user_party_repo: Repository[UserPoliticalParty],
        user_attribute_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._cache_store = cache_store
        self._poster_template_repo = poster_template_repo
        self._party_template_repo = party_template_repo
        self._user_party_repo = user_party_repo
        self._user_attribute_repo = user_attribute_repo

    async def handle(self, command: ChangeTemplateCommand) -> Result:
        try:
            # Collect template IDs from greetings and political commands
            template_ids = [
                tid
                for tid in (
                    command.greetings.template_id if command.greetings else None,
                    command.political.template_id if command.political else None,
                )
                if tid is not None
            ]

            # Fetch templates by IDs
            entities = await self._poster_template_repo.get_by_ids_async(
                template_ids, False
            )
            if not entities:
                return Result.fail(
                    ["Invalid template ID: No active template found in the system."]
                )

            # Handle political template configuration
            if command.political:
                if not any(x.id == command.political.template_id for x in entities):
                    return Result.fail(
                        [
                            f"Invalid template ID [{command.political.template_id}]: No active template found in the system."
                        ]
                    )

                # Validate the political template for the party
                party_templates = await self._party_template_repo.get_all_async(
                    func=lambda x: {
                        **x,
                        PoliticalPartyTemplate.Fields.IS_ACTIVE: True,
                        PoliticalPartyTemplate.Fields.PARTY_ID: command.political.party_id,  # type: ignore
                    },
                    include_deleted=False,
                )
                if not party_templates:
                    return Result.fail(
                        [
                            "The specified template does not belong to this party and cannot be applied."
                        ]
                    )

                # Check if the user has a primary party in the specified state
                parties = await self._user_party_repo.get_all_async(
                    func=lambda x: {
                        **x,
                        UserPoliticalParty.Fields.IS_ACTIVE: True,
                        UserPoliticalParty.Fields.IS_PRIMARY: True,
                        UserPoliticalParty.Fields.USER_ID: command.id,
                        UserPoliticalParty.Fields.STATE_ID: command.political.state_id,  # type: ignore
                        UserPoliticalParty.Fields.PARTY_ID: command.political.party_id,  # type: ignore
                    },
                    include_deleted=False,
                )
                party_entity = next((x for x in parties), None)
                if not party_entity:
                    return Result.fail(
                        [
                            "No party has been selected for this state. Please select a party first."
                        ]
                    )

                # Update political party template configurations
                party_entity.template_configs = UserPoliticalPartyTemplateConfig(
                    template_id=command.political.template_id,
                    active_contacts=command.political.active_contacts,
                    active_details=command.political.active_details,
                    active_social_links=command.political.active_social_links,
                )
                party_entity.modified_at = datetime.now(timezone.utc)
                party_entity.modified_by = command.id
                await self._user_party_repo.update_async(party_entity)

            # Handle greeting template configuration
            if command.greetings:
                # Fetch or create extended attribute for greeting templates
                attributes = await self._user_attribute_repo.get_all_async(
                    func=lambda x: {
                        **x,
                        UserExtendedAttribute.Fields.IS_ACTIVE: True,
                        UserExtendedAttribute.Fields.ENTITY_ID: command.id,
                        UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.GREETING_TEMPLATE_CONFIG,
                    }
                )
                json_value = type_to_json(
                    PosterTemplateConfigJsonModel(
                        template_id=command.greetings.template_id,
                        active_contacts=command.greetings.active_contacts,
                        active_details=command.greetings.active_details,
                        active_social_links=command.greetings.active_social_links,
                    )
                )
                attr_entity = next(
                    (x for x in attributes),
                    UserExtendedAttribute(
                        entity_id=command.id,
                        type_id=ExtendedAttributeType.Json.value,
                        key=UserExtendedAttribute.Keys.GREETING_TEMPLATE_CONFIG,
                        Json=json_value,
                        is_readonly=True,
                    ),
                )

                # Insert or update the attribute
                if not attr_entity.id:
                    attr_entity.id = str(ObjectId())
                    await self._user_attribute_repo.insert_async(attr_entity)
                else:
                    attr_entity.json_val = json_value
                    await self._user_attribute_repo.update_async(attr_entity)

            await remove_user_cache_async(self._cache_store, command.id)
            return Result(True, ["Template data updated successfully."])

        except Exception as e:
            return Result.fail(
                ["Failed to update template data. Please try again later.", str(e)]
            )


class ModifyCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        lock_service: ILockerService,
        user_repo: Repository[User],
        user_attribute_repo: Repository[UserExtendedAttribute],
        mixpanel: IMixpanelClient,
    ) -> None:
        self._cache_store = cache_store
        self._lock_service = lock_service
        self._user_repo = user_repo
        self._user_attribute_repo = user_attribute_repo
        self._mixpanel = mixpanel

    async def handle(self, command: ModifyCommand) -> Result:
        _LOGGER.debug(f"ModifyCommand received: {command.model_dump()}")
        try:
            user_updates = {}
            lock_keys = [str(ObjectId())]
            user_filters = {
                "$or": [],
                User.Fields.DELETED: False,
                User.Fields.ID: {"$ne": command.id},
            }

            mixpanel_profile_props = {}
            # Validate and update display name
            if command.display_name is not None:
                if not command.display_name.strip():
                    return Result.fail(["Display name cannot be empty."])
                user_updates[User.Fields.DISPLAY_NAME] = command.display_name
                mixpanel_profile_props["$name"] = command.display_name
                _LOGGER.debug(f"Updating display name to: {command.display_name}")

            # Update phone number and email with support for clearing values
            if command.phone_number:
                user_updates[User.Fields.DIALCODE] = (
                    command.dialcode or "+91" if command.phone_number else None
                )
                user_updates[User.Fields.PHONE_NUMBER] = command.phone_number
                mixpanel_profile_props["$phone"] = (
                    f"{user_updates.get(User.Fields.DIALCODE, '')}{command.phone_number}"
                )
                user_filters["$or"].append(
                    {User.Fields.PHONE_NUMBER: command.phone_number}
                )
                lock_keys.append(
                    LOCK_KEY_PREFIXES.get("phone", "phone:{}").format(
                        command.phone_number
                    )
                )
                _LOGGER.debug(
                    f"Updating phone: {command.phone_number}, dialcode: {command.dialcode}"
                )

            if command.email_id:
                user_updates[User.Fields.EMAIL_ID] = command.email_id
                mixpanel_profile_props["$email"] = command.email_id
                user_filters["$or"].append({User.Fields.EMAIL_ID: command.email_id})
                lock_keys.append(
                    LOCK_KEY_PREFIXES.get("email", "email:{}").format(command.email_id)
                )
                _LOGGER.debug(f"Updating email: {command.email_id}")

            # Acquire locks and validate unique constraints
            _LOGGER.debug(f"Acquiring locks for: {lock_keys}")
            async with await self._lock_service.acquire_multiple(lock_keys):
                if len(user_filters["$or"]) > 0:
                    _LOGGER.debug(
                        f"Checking for existing users with filters: {user_filters}"
                    )
                    cursor = (
                        self._user_repo.get_async_collection()
                        .find(
                            user_filters,
                            {
                                User.Fields.ID: 1,
                                User.Fields.PHONE_NUMBER: 1,
                                User.Fields.EMAIL_ID: 1,
                            },
                        )
                        .limit(2)
                    )
                    entities = await cursor.to_list(length=2)
                    _LOGGER.debug(f"Matched conflicting entities: {entities}")

                    if any(e.get(User.Fields.PHONE_NUMBER) for e in entities):
                        return Result.fail(
                            [
                                "The phone number is already in use. Please provide a different one."
                            ]
                        )

                    if any(e.get(User.Fields.EMAIL_ID) for e in entities):
                        return Result.fail(
                            [
                                "The email address is already in use. Please provide a different one."
                            ]
                        )

                # Update user information
                _LOGGER.debug(
                    f"Updating user [{command.id}] with values: {user_updates}"
                )
                await self._user_repo.get_async_collection().update_one(
                    {User.Fields.ID: command.id}, {"$set": user_updates}
                )

            # Fetch existing attributes
            or_filters = [
                {
                    UserExtendedAttribute.Fields.KEY: {
                        "$in": [
                            UserExtendedAttribute.Keys.DESIGNATION,
                            UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                            UserExtendedAttribute.Keys.IS_PRIMARY_PHONE_HAS_WHATSAPP,
                            UserExtendedAttribute.Keys.POSTER_CONTENT_PHONE_NUMBER,
                            UserExtendedAttribute.Keys.POSTER_CONTENT_EMAIL_ID,
                        ]
                    }
                },
                {
                    UserExtendedAttribute.Fields.GROUP: UserExtendedAttribute.Keys.SocialMedia._GROUP
                },
            ]
            if command.primary_dp:
                or_filters.append({UserExtendedAttribute.Fields.ID: command.primary_dp})

            # Prepare attribute operations
            _LOGGER.debug(f"Fetching existing attributes for user: {command.id}")
            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            entities = await self._user_attribute_repo.get_all_async(
                func=lambda x: {
                    **x,
                    "$or": or_filters,
                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                    UserExtendedAttribute.Fields.ENTITY_ID: command.id,
                }
            )

            attribute_operations = []

            # Helper to append operations, including clearing values
            def append_operation(key, group, type_id, value):
                attr = next(
                    (x for x in entities if x.key == key and x.group == group), None
                )
                type_id = type_id.value if isinstance(type_id, Enum) else type_id
                if not attr:
                    attr = UserExtendedAttribute(
                        type_id=type_id,
                        key=key,
                        group=group,
                        entity_id=command.id,
                        is_readonly=True,
                    )
                attr = UserExtendedAttribute.set_prop_value(attr, type_id, value)
                if not attr.id:
                    attr.id = str(ObjectId())
                    attribute_operations.append(InsertOne(attr.model_dump()))
                else:
                    attribute_operations.append(
                        ReplaceOne(
                            {UserExtendedAttribute.Fields.ID: attr.id},
                            attr.model_dump(),
                        )
                    )
                _LOGGER.debug(f"Prepared attribute update: {attr.model_dump()}")

            # Update profile DP if provided
            if command.primary_dp is not None:
                photoattr = next(
                    (x for x in entities if x.id == command.primary_dp), None
                )
                if command.primary_dp and not photoattr:
                    return Result.fail(
                        ["Profile photo is not valid. Please select a different one."]
                    )

                activedp_link = None
                activedp_id = None
                if photoattr and photoattr.json_val:
                    json_model = json_to_type(ProfileDpJsonModel, photoattr.json_val)
                    activedp_link = json_model.image_url
                    activedp_id = photoattr.id

                _LOGGER.debug(f"Resolved DP: {activedp_link}, ID: {activedp_id}")

                active_dp = next(
                    (
                        x
                        for x in entities
                        if x.key == UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP
                    ),
                    None,
                )
                if active_dp and active_dp.external_id:
                    attribute_operations.append(
                        UpdateOne(
                            {UserExtendedAttribute.Fields.ID: active_dp.id},
                            {
                                "$set": {
                                    UserExtendedAttribute.Fields.TEXT: activedp_link,
                                    UserExtendedAttribute.Fields.EXTERNAL_ID: activedp_id,
                                    UserExtendedAttribute.Fields.IS_ACTIVE: (
                                        True if command.primary_dp else False
                                    ),
                                }
                            },
                        )
                    )
                elif command.primary_dp:
                    active_dp = UserExtendedAttribute(
                        _id=str(ObjectId()),
                        type_id=ExtendedAttributeType.Text.value,
                        key=UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                        external_id=activedp_id,
                        text=activedp_link,
                        entity_id=command.id,
                        is_readonly=True,
                    )
                    attribute_operations.append(InsertOne(active_dp.model_dump()))
                mixpanel_profile_props["$avatar"] = activedp_link

            # Update social links if provided
            if command.social_links:
                for key, val in {
                    UserExtendedAttribute.Keys.SocialMedia.FACEBOOK: command.social_links.facebook,
                    UserExtendedAttribute.Keys.SocialMedia.INSTAGRAM: command.social_links.instagram,
                    UserExtendedAttribute.Keys.SocialMedia.YOUTUBE: command.social_links.youtube,
                    UserExtendedAttribute.Keys.SocialMedia.TWITTER: command.social_links.twitter,
                }.items():
                    if val is not None:
                        append_operation(
                            key,
                            UserExtendedAttribute.Keys.SocialMedia._GROUP,
                            ExtendedAttributeType.Text,
                            val,
                        )

            # Update designation if provided
            if command.designation is not None:
                append_operation(
                    UserExtendedAttribute.Keys.DESIGNATION,
                    None,
                    ExtendedAttributeType.Text,
                    command.designation,
                )

            # Update WhatsApp status if provided
            if command.has_whatsapp is not None:
                append_operation(
                    UserExtendedAttribute.Keys.IS_PRIMARY_PHONE_HAS_WHATSAPP,
                    None,
                    ExtendedAttributeType.Boolean,
                    command.has_whatsapp,
                )

            # Update designation if provided
            if command.poster_phone_number is not None:
                append_operation(
                    UserExtendedAttribute.Keys.POSTER_CONTENT_PHONE_NUMBER,
                    None,
                    ExtendedAttributeType.Text,
                    command.poster_phone_number,
                )

            # Update designation if provided
            if command.poster_email_id is not None:
                append_operation(
                    UserExtendedAttribute.Keys.POSTER_CONTENT_EMAIL_ID,
                    None,
                    ExtendedAttributeType.Text,
                    command.poster_email_id,
                )

            # Bulk write attribute updates
            if attribute_operations:
                _LOGGER.debug(
                    f"Executing attribute bulk write with {len(attribute_operations)} operations."
                )
                await user_attribute_coll.bulk_write(attribute_operations)

            mixpanel_profile_props = {
                k: v for k, v in mixpanel_profile_props.items() if v is not None
            }
            self._mixpanel.set_user_profile(command.id, mixpanel_profile_props)
            await remove_user_cache_async(self._cache_store, command.id)

            return Result(True, ["Profile updated successfully."])

        except Exception as e:
            _LOGGER.exception("Exception occurred while updating profile.")
            return Result.fail(
                ["Failed to update profile. Please try again later.", str(e)]
            )


class UploadProfileDpCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        settings: Settings,
        cache_store: ICacheStore,
        bunny_storage: IBunnyStorage,
        user_attribute_repo: Repository[UserExtendedAttribute],
        mixpanel: IMixpanelClient,
    ) -> None:
        self._settings = settings
        self._cache_store = cache_store
        self._bunny_storage = bunny_storage
        self._user_attribute_repo = user_attribute_repo
        self._mixpanel = mixpanel

    async def handle(
        self, command: UploadProfileDpCommand
    ) -> GenericResult[UploadProfileDpResponse]:
        try:
            image_bytes = BytesIO(command.decoded_base64)
            success, webp_bytes = convert_image_to_webp(image_bytes)
            if success and isinstance(webp_bytes, BytesIO):
                image_bytes = webp_bytes

            filename = f"{str(ObjectId())}.{'webp' if success else get_extension_from_mimetype(command.mime_type)}"
            upload_result = await self._bunny_storage.upload_file_async(
                image_bytes, file_name=filename
            )
            if not upload_result.succeeded or upload_result.data is None:
                return GenericResult.fail(upload_result.messages)

            dp_attribute = UserExtendedAttribute(
                _id=str(ObjectId()),
                entity_id=command.id,
                key=UserExtendedAttribute.Keys.PROFILE_DP,
                type_id=ExtendedAttributeType.Json.value,
                Json=type_to_json(ProfileDpJsonModel(image_url=upload_result.data)),
            )
            attribute_operations: List[Union[InsertOne, UpdateOne]] = [
                InsertOne(dp_attribute.model_dump())
            ]

            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            active_dp = await user_attribute_coll.find_one(
                {
                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                    UserExtendedAttribute.Fields.ENTITY_ID: command.id,
                    UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                },
                {
                    UserExtendedAttribute.Fields.ID: 1,
                    UserExtendedAttribute.Fields.TEXT: 1,
                },
            )
            if active_dp and active_dp.get(UserExtendedAttribute.Fields.ID):
                attr_id = active_dp.get(UserExtendedAttribute.Fields.ID)
                attribute_operations.append(
                    UpdateOne(
                        {UserExtendedAttribute.Fields.ID: attr_id},
                        {
                            "$set": {
                                UserExtendedAttribute.Fields.TEXT: upload_result.data,
                                UserExtendedAttribute.Fields.EXTERNAL_ID: dp_attribute.id,
                            }
                        },
                    )
                )
            else:
                active_dp = UserExtendedAttribute(
                    _id=str(ObjectId()),
                    entity_id=command.id,
                    type_id=ExtendedAttributeType.Text.value,
                    key=UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP,
                    text=upload_result.data,
                    external_id=dp_attribute.id,
                )
                attribute_operations.append(InsertOne(active_dp.model_dump()))
            await user_attribute_coll.bulk_write(attribute_operations)
            self._mixpanel.set_user_profile(command.id, {"$avatar": upload_result.data})
            response = UploadProfileDpResponse(
                upload_url=upload_result.data, upload_dp_id=str(dp_attribute.id)
            )
            await remove_user_cache_async(self._cache_store, command.id)
            if not command.remove_bg:
                return GenericResult(succeeded=True, data=response)

            success, rembg_img = remove_image_bg(image_bytes)
            if not success or not isinstance(rembg_img, BytesIO):
                response.removebg_error = str(rembg_img)
                return GenericResult(succeeded=True, data=response)

            success, webp_bytes = convert_image_to_webp(rembg_img)
            if success and isinstance(webp_bytes, BytesIO):
                rembg_img = webp_bytes

            filename = f"{str(ObjectId())}.{'webp' if success else 'png'}"
            upload_result = await self._bunny_storage.upload_file_async(
                rembg_img, file_name=filename
            )
            if not upload_result.succeeded or upload_result.data is None:
                response.removebg_error = ",".join(upload_result.messages or [])
                return GenericResult(succeeded=True, data=response)

            try:
                bgcolor = self._settings.get_removebg_color()
                dp_attribute = UserExtendedAttribute(
                    _id=str(ObjectId()),
                    entity_id=command.id,
                    key=UserExtendedAttribute.Keys.PROFILE_DP,
                    type_id=ExtendedAttributeType.Json.value,
                    Json=type_to_json(
                        ProfileDpJsonModel(
                            image_url=upload_result.data,
                            is_bg_removed=True,
                            bg_color=bgcolor,
                        )
                    ),
                )
                await self._user_attribute_repo.insert_async(dp_attribute)
                response.removebg_bgcolor = bgcolor
                response.removebg_url = upload_result.data
                response.removebg_dp_id = dp_attribute.id

                return GenericResult(succeeded=True, data=response)

            except Exception as e:
                response.removebg_error = str(e)
                return GenericResult(succeeded=True, data=response)

        except Exception as e:
            return GenericResult.fail(
                ["An unexpected error occurred while uploading profile DP.", str(e)]
            )


class RemoveProfileDpCommandHandler(BaseCommandHandler):
    def __init__(self, user_attribute_repo: Repository[UserExtendedAttribute]) -> None:
        self._user_attribute_repo = user_attribute_repo

    async def handle(self, command: RemoveProfileDpCommand) -> Result:
        try:
            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            cursor = user_attribute_coll.find(
                {
                    "$or": [
                        {
                            UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP
                        },
                        {UserExtendedAttribute.Fields.ID: command.photo_id},
                    ],
                    UserExtendedAttribute.Fields.ENTITY_ID: command.id,
                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                },
                {
                    UserExtendedAttribute.Fields.ID: 1,
                    UserExtendedAttribute.Fields.KEY: 1,
                    UserExtendedAttribute.Fields.EXTERNAL_ID: 1,
                },
            )
            entities = await cursor.to_list()
            if not any(
                x
                for x in entities
                if x.get(UserExtendedAttribute.Fields.KEY)
                == UserExtendedAttribute.Keys.PROFILE_DP
            ):
                return Result.fail(
                    [
                        f"No profile image found with the given photo ID [{command.photo_id}]."
                    ]
                )

            if any(
                x
                for x in entities
                if x.get(UserExtendedAttribute.Fields.KEY)
                == UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP
                and x.get(UserExtendedAttribute.Fields.EXTERNAL_ID) == command.photo_id
            ):
                return Result.fail(["Active profile image cannot be deleted."])

            await user_attribute_coll.update_one(
                {UserExtendedAttribute.Fields.ID: command.photo_id},
                {"$set": {UserExtendedAttribute.Fields.IS_ACTIVE: False}},
            )

            return Result(
                succeeded=True, messages=["Profile image deleted successfully."]
            )
        except Exception as e:
            return Result.fail(
                [
                    "An unexpected error occurred while trying to remove the profile image.",
                    str(e),
                ]
            )


class ProfileImageBGRemoveCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        settings: Settings,
        cache_store: ICacheStore,
        bunny_storage: IBunnyStorage,
        user_attribute_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._settings = settings
        self._cache_store = cache_store
        self._bunny_storage = bunny_storage
        self._user_attribute_repo = user_attribute_repo

    async def handle(
        self, command: ProfileImageBGRemoveCommand
    ) -> GenericResult[ProfileImageBGRemoveResponse]:
        try:
            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            entity = await user_attribute_coll.find_one(
                {
                    UserExtendedAttribute.Fields.ID: command.photo_id,
                    UserExtendedAttribute.Fields.ENTITY_ID: command.id,
                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                    UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.PROFILE_DP,
                },
                {UserExtendedAttribute.Fields.JSON_VAL: 1},
            )
            if not entity:
                return GenericResult.fail(
                    [
                        f"No active profile image found for the given photo ID [{command.photo_id}]."
                    ]
                )

            dp_model = json_to_type(
                ProfileDpJsonModel, entity.get(UserExtendedAttribute.Fields.JSON_VAL)
            )
            if not dp_model:
                return GenericResult.fail(
                    [
                        f"The profile image data for photo ID [{command.photo_id}] is corrupted or invalid."
                    ]
                )

            try:
                download_response = http_get(dp_model.image_url)
                download_response.raise_for_status()
            except Exception as e:
                return GenericResult.fail(
                    [f"Failed to download the profile image: {str(e)}"]
                )

            image_bytes = BytesIO(download_response.content)

            success, rembg_img = remove_image_bg(image_bytes)
            if not success or not isinstance(rembg_img, BytesIO):
                return GenericResult.fail([f"Background removal failed: {rembg_img}"])

            success, webp_bytes = convert_image_to_webp(rembg_img)
            if success and isinstance(webp_bytes, BytesIO):
                rembg_img = webp_bytes

            filename = f"{str(ObjectId())}.{'webp' if success else 'png'}"
            upload_result = await self._bunny_storage.upload_file_async(
                rembg_img, file_name=filename
            )
            if not upload_result.succeeded or upload_result.data is None:
                return GenericResult.fail(upload_result.messages)

            bgcolor = self._settings.get_removebg_color()
            dp_attribute = UserExtendedAttribute(
                _id=str(ObjectId()),
                entity_id=command.id,
                key=UserExtendedAttribute.Keys.PROFILE_DP,
                type_id=ExtendedAttributeType.Json.value,
                external_id=command.photo_id,
                Json=type_to_json(
                    ProfileDpJsonModel(
                        image_url=upload_result.data,
                        is_bg_removed=True,
                        bg_color=bgcolor,
                    )
                ),
            )

            await self._user_attribute_repo.insert_async(dp_attribute)
            await remove_user_cache_async(self._cache_store, command.id)

            return GenericResult(
                succeeded=True,
                data=ProfileImageBGRemoveResponse(
                    id=dp_attribute.id, url=upload_result.data, bg_color=bgcolor
                ),
            )
        except Exception as e:
            return GenericResult.fail(
                [
                    "An error occurred while processing the profile image background removal.",
                    str(e),
                ]
            )


class ChangeLanguageCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        cache_store: ICacheStore,
        language_repo: Repository[Language],
        user_attribute_repo: Repository[UserExtendedAttribute],
        mixpanel: IMixpanelClient,
    ) -> None:
        self._cache_store = cache_store
        self._language_repo = language_repo
        self._user_attribute_repo = user_attribute_repo
        self._mixpanel = mixpanel

    async def handle(self, command: ChangeLanguageCommand) -> Result:
        try:
            _LOGGER.debug("Processing ChangeLanguageCommand:\n%s", pformat(command))

            # Fetch active language
            if not (
                entities := await self._language_repo.get_all_async(
                    func=lambda x: {
                        **x,
                        Language.Fields.IS_ACTIVE: True,
                        Language.Fields.ID: command.language_id,
                    },
                    include_deleted=False,
                )
            ):
                _LOGGER.debug(
                    "No active language found for ID: %s", command.language_id
                )
                return Result.fail(
                    ["No active language found for the given language ID."]
                )

            if not (lang_entity := next(iter(entities), None)):
                _LOGGER.warning(
                    "Language entity list is non-empty, but the first item is None. ID: %s",
                    command.language_id,
                )
                return Result.fail(["Unexpected error retrieving the language entity."])

            # Prepare update or insert operation
            user_attribute_coll = self._user_attribute_repo.get_async_collection()
            attribute_operations: List[Union[InsertOne, UpdateOne]] = []

            active_lang_attr = await user_attribute_coll.find_one(
                {
                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                    UserExtendedAttribute.Fields.ENTITY_ID: command.id,
                    UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.ACTIVE_LANGUAGE_ID,
                },
                {
                    UserExtendedAttribute.Fields.ID: 1,
                    UserExtendedAttribute.Fields.TEXT: 1,
                },
            )
            if active_lang_attr and active_lang_attr.get(
                UserExtendedAttribute.Fields.ID
            ):
                attr_id = active_lang_attr.get(UserExtendedAttribute.Fields.ID)
                attribute_operations.append(
                    UpdateOne(
                        {UserExtendedAttribute.Fields.ID: attr_id},
                        {
                            "$set": {
                                UserExtendedAttribute.Fields.TEXT: command.language_id
                            }
                        },
                    )
                )
                _LOGGER.debug("Updating user attribute with ID: %s", attr_id)
            else:
                active_lang_attr = UserExtendedAttribute(
                    _id=str(ObjectId()),
                    entity_id=command.id,
                    type_id=ExtendedAttributeType.Text.value,
                    key=UserExtendedAttribute.Keys.ACTIVE_LANGUAGE_ID,
                    text=command.language_id,
                )
                attribute_operations.append(InsertOne(active_lang_attr.model_dump()))
                _LOGGER.debug(
                    "Inserting new user attribute:\n%s", pformat(active_lang_attr)
                )

            await user_attribute_coll.bulk_write(attribute_operations)
            _LOGGER.debug("User attribute changes committed successfully.")

            self._mixpanel.set_user_profile(
                command.id,
                {
                    "language_id": command.language_id,
                    "language_name": lang_entity.name,
                    "language_alt_name": lang_entity.alt_name,
                },
            )
            await remove_user_cache_async(self._cache_store, command.id)

            return Result(True, ["Language updated successfully."])

        except Exception as e:
            _LOGGER.exception("Error while processing ChangeLanguageCommand.")
            return Result.fail(
                [
                    "Failed to update language preference. Please try again later.",
                    str(e),
                ]
            )
