from time import time
from bson import ObjectId
from ....models.flagged import FlagRecord
from ....dtos.common import GenericResult
from ....dtos.contexts import UserContext, RequestContext
from ....core.base import BaseCommandHandler
from ....core.logging import get_logger
from ....core.utils import datetime_now, parse_enum
from ....db.repository import Repository
from .commands import AddFlagRecordCommand
from .responses import AddFlagRecordResponse


_LOGGER = get_logger(__name__)


class AddFlagRecordCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        user_ctx: UserContext,
        request_ctx: RequestContext,
        flagrecord_repo: Repository[FlagRecord],
    ) -> None:

        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._flagrecord_repo = flagrecord_repo

    def _generate_case_id(self) -> str:
        date_str = datetime_now().strftime("%Y%m%d")
        unique_part = str(int(time() * 1_000_000))[-6:]
        return f"{date_str}{unique_part}"

    async def handle(
        self, command: AddFlagRecordCommand
    ) -> GenericResult[AddFlagRecordResponse]:
        _LOGGER.debug("Handling AddFlagRecordCommand: %s", command)

        try:
            case_id = self._generate_case_id()
            record = FlagRecord(
                _id=str(ObjectId()),
                type_id=command.type.value,
                poster_id=command.poster_id,
                poster_type_id=command.poster_type.value,
                message=command.message,
                category_id=command.category_id,
                state_id=command.state_id,
                party_id=command.party_id,
                case_id=case_id,
                created_by=self._user_ctx.identity,
                user_id=self._user_ctx.identity,
                ip_address=self._request_ctx.ip_address,
            )

            _LOGGER.debug(
                "Inserting FlagRecord with case_id=%s into repository", case_id
            )
            await self._flagrecord_repo.insert_async(record)
            response = AddFlagRecordResponse(
                case_id=record.case_id,
                message="Your case has been created successfully. We will contact you shortly.",
            )
            _LOGGER.debug("Successfully created FlagRecord: case_id=%s", record.case_id)
            return GenericResult(succeeded=True, data=response)
        except Exception as exc:
            _LOGGER.exception(
                "Failed to create FlagRecord for poster_id: %s", command.poster_id
            )
            return GenericResult.fail(
                [
                    "Unable to create case at the moment. Please try again later.",
                    str(exc),
                ]
            )
