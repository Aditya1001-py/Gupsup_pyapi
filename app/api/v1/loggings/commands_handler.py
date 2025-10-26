from ....models.log import FFMpegLog
from ....models.base import RemoteEnvironment
from ....db.repository import Repository, ObjectId
from ....dtos.common import Result
from ....dtos.contexts import RequestContext, UserContext
from ....core.logging import get_logger
from ....core.base import BaseCommandHandler
from .commands import AddFFMpegLogCommand

_LOGGER = get_logger(__name__)


class AddFFMpegLogCommandHandler(BaseCommandHandler):
    def __init__(
        self,
        user_ctx: UserContext,
        request_ctx: RequestContext,
        ffmpeg_log_repo: Repository[FFMpegLog],
    ) -> None:
        self._user_ctx = user_ctx
        self._request_ctx = request_ctx
        self._ffmpeg_log_repo = ffmpeg_log_repo

    async def handle(self, command: AddFFMpegLogCommand) -> Result:
        _LOGGER.debug(
            "Handling AddFFMpegLogCommand from user_id=%s | command=%s",
            self._user_ctx.identity,
            command,
        )
        try:

            log = FFMpegLog(
                _id=str(ObjectId()),
                message=command.message,
                stack_trace=command.stack_trace,
                poster_id=command.poster_id,
                category_id=command.category_id,
                party_id=command.party_id,
                state_id=command.state_id,
                user_id=self._user_ctx.identity,
                environment=RemoteEnvironment.from_context(self._request_ctx),
                created_by=self._user_ctx.identity,
            )
            await self._ffmpeg_log_repo.insert_async(log)
            _LOGGER.debug(
                "Log entry inserted successfully | log_id=%s | user_id=%s",
                log.id,
                self._user_ctx.identity,
            )
            return Result(succeeded=True, messages=["Log Added succesfully."])

        except Exception as exc:
            _LOGGER.exception(
                "Failed to insert FFmpeg log | user_id=%s", self._user_ctx.identity
            )
            return Result.fail(
                ["Failed to record FFmpeg log. Please try again later.", str(exc)]
            )
