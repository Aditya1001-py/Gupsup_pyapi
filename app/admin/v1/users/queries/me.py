from pydantic import Field
from datetime import datetime
from typing import List, Optional
from fastapi import HTTPException
from starlette.status import HTTP_500_INTERNAL_SERVER_ERROR

from .....data.repository import Repository
from .....data.models.role import Role, RoleClaim
from .....data.models.user import User, UserExtendedAttribute, UserRole
from .....schemas.queries import ByIdFilter
from .....schemas.responses import BaseResponse
from .....core.base import BaseQueryHandler, UniqueId
from .....core.logging import get_logger

_LOGGER = get_logger(__name__)


class MeQuery(ByIdFilter):
    """Represent the user me query with caching filter."""

    def model_post_init(self, __context):
        super().model_post_init(__context)
        self.bypass_cache = True


class _Role(BaseResponse):
    id: UniqueId = Field(..., description="")
    name: str = Field(..., description="")
    read_only: bool = Field(default=False, description="")
    claim_count: int = Field(default=0, description="")


class _DashboardConfig(BaseResponse):
    default_date_range: str = Field(default="last7days", description="")
    widgets: List[str] = Field(default_factory=list, description="")


class MeResponse(BaseResponse):
    id: UniqueId = Field(..., description="Unique identifier of the user")
    display_name: str = Field(..., description="Full display name shown in the UI")
    first_name: str = Field(..., description="User's given/first name")
    last_name: str = Field(..., description="User's family/last name")
    dialcode: Optional[str] = Field(
        default=None, description="Country/region dial code for the phone number"
    )
    phone_number: Optional[str] = Field(
        default=None, description="Primary contact phone number"
    )
    email_id: Optional[UniqueId] = Field(
        default=None, description="Registered email address of the user"
    )
    profile_dp: Optional[str] = Field(
        default=None, description="Profile display picture URL"
    )
    profile_dp_id: Optional[UniqueId] = Field(
        default=None, description="Identifier of the profile display picture in storage"
    )
    created_at: datetime = Field(
        ..., description="Timestamp when the user account was created"
    )
    roles: List[_Role] = Field(
        default_factory=list,
        description="List of roles assigned to the user with permissions",
    )
    theme_style: Optional[str] = Field(
        default=None,
        description="Preferred UI theme style for the user (e.g., light/dark)",
    )
    dashboard_config: _DashboardConfig = Field(
        default_factory=_DashboardConfig,
        description="User's dashboard customization and default settings",
    )


class MeQueryHandler(BaseQueryHandler):
    def __init__(
        self,
        user_repo: Repository[User],
        user_attribute_repo: Repository[UserExtendedAttribute],
    ) -> None:
        self._user_repo = user_repo
        self._user_attribute_repo = user_attribute_repo

    async def handle(self, query: MeQuery) -> MeResponse:
        _LOGGER.info("Handling MeQuery: %s", query)
        try:
            pipeline = [
                {
                    "$match": {
                        User.Fields.ID: query.id,
                        User.Fields.IS_ACTIVE: True,
                        User.Fields.DELETED: False,
                    }
                },
                {
                    "$project": {
                        User.Fields.ID: 1,
                        User.Fields.DISPLAY_NAME: 1,
                        User.Fields.FIRST_NAME: 1,
                        User.Fields.LAST_NAME: 1,
                        User.Fields.PHONE_NUMBER: 1,
                        User.Fields.DIALCODE: 1,
                        User.Fields.EMAIL_ID: 1,
                        User.Fields.CREATED_AT: 1,
                    }
                },
                {
                    "$lookup": {
                        "from": UserExtendedAttribute.__collection__,
                        "localField": User.Fields.ID,
                        "foreignField": UserExtendedAttribute.Fields.ENTITY_ID,
                        "pipeline": [
                            {
                                "$match": {
                                    UserExtendedAttribute.Fields.IS_ACTIVE: True,
                                    "$or": [
                                        {
                                            UserExtendedAttribute.Fields.KEY: {
                                                "$in": [
                                                    UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP
                                                ]
                                            }
                                        }
                                    ],
                                }
                            }
                        ],
                        "as": "attributes",
                    }
                },
                {
                    "$lookup": {
                        "from": UserRole.__collection__,
                        "localField": User.Fields.ID,
                        "foreignField": UserRole.Fields.USER_ID,
                        "pipeline": [
                            {"$match": {UserRole.Fields.DELETED: False}},
                            {
                                "$lookup": {
                                    "from": Role.__collection__,
                                    "localField": UserRole.Fields.ROLE_ID,
                                    "foreignField": Role.Fields.ID,
                                    "pipeline": [
                                        {
                                            "$match": {
                                                Role.Fields.DELETED: False,
                                                Role.Fields.IS_ACTIVE: True,
                                            }
                                        },
                                        {"$project": {Role.Fields.NAME: 1}},
                                    ],
                                    "as": "role",
                                }
                            },
                            {
                                "$unwind": {
                                    "path": "$role",
                                    "preserveNullAndEmptyArrays": False,
                                }
                            },
                            {
                                "$project": {
                                    UserRole.Fields.ID: 0,
                                    "id": f"${UserRole.Fields.ROLE_ID}",
                                    "name": f"$role.{Role.Fields.NAME}",
                                    "readOnly": f"${UserRole.Fields.IS_READ_ONLY}",
                                }
                            },
                            {
                                "$lookup": {
                                    "from": RoleClaim.__collection__,
                                    "localField": "id",
                                    "foreignField": RoleClaim.Fields.ROLE_ID,
                                    "pipeline": [
                                        {"$match": {RoleClaim.Fields.DELETED: False}},
                                        {"$count": "claimCount"},
                                    ],
                                    "as": "claimData",
                                }
                            },
                            {
                                "$addFields": {
                                    "claimCount": {
                                        "$ifNull": [
                                            {
                                                "$arrayElemAt": [
                                                    "$claimData.claimCount",
                                                    0,
                                                ]
                                            },
                                            0,
                                        ]
                                    }
                                }
                            },
                            {
                                "$project": {
                                    "id": 1,
                                    "name": 1,
                                    "readOnly": 1,
                                    "claimCount": 1,
                                }
                            },
                        ],
                        "as": "roles",
                    }
                },
            ]

            _LOGGER.debug("Running aggregation pipeline: %s", pipeline)
            cursor = self._user_repo.get_async_collection().aggregate(pipeline)
            if not (entity := next(iter(await cursor.to_list(None)), None)):
                raise ValueError(
                    f"User with ID[{query.id}] does not exist or is inactive."
                )

            response = MeResponse(
                id=entity.get(User.Fields.ID),
                display_name=entity.get(User.Fields.DISPLAY_NAME),
                first_name=entity.get(User.Fields.FIRST_NAME),
                last_name=entity.get(User.Fields.LAST_NAME),
                dialcode=entity.get(User.Fields.DIALCODE),
                phone_number=entity.get(User.Fields.PHONE_NUMBER),
                email_id=entity.get(User.Fields.EMAIL_ID),
                created_at=entity.get(User.Fields.CREATED_AT),
                roles=[
                    _Role(
                        id=x.get("id"),
                        name=x.get("name"),
                        read_only=x.get("readOnly", False),
                        claim_count=x.get("claimCount", 0),
                    )
                    for x in entity.get("roles", [])
                ],
            )

            # Process extended attributes
            attributes = entity.get("attributes", [])
            _LOGGER.debug("Found %d active extended attributes", len(attributes))
            for it in attributes:
                ent = self._user_attribute_repo.to_entity(it)
                if not ent:
                    continue

                if ent.key == UserExtendedAttribute.Keys.ACTIVE_PROFILE_DP:
                    response.profile_dp = ent.text
                    response.profile_dp_id = ent.external_id

            return response

        except Exception as exc:
            _LOGGER.exception("Failed to handle MeQuery: %s", exc)
            raise HTTPException(
                status_code=HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc) or "Unexpected server error",
            )
