from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, Path
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_CONTENT,
    HTTP_401_UNAUTHORIZED,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ....core.base import UniqueId
from ....schemas.context import UserContext
from ....container import resolve, Container
from ....container import get_container, authorize
from ....schemas.responses import (
    MessageResponse,
    PaginatedResponse,
    MediaTypes,
    ApiErrorResponses,
)
from .queries_handler import (
    UserMeQuery,
    UserMeResponse,
    UserMeQueryHandler,
    PaginatedProfilePhotosQuery,
    PaginatedProfielDpItem,
    PaginatedProfilePhotosQueryHandler,
    PaginatedPostersQuery,
    PaginatedPosterItem,
    PaginatedPostersQueryHandler,
)
from .commands_handler import (
    SignupCommand,
    SignupCommandHandler,
    ChangeStateCommand,
    ChangeStateCommandHandler,
    ChangeDistrictCommand,
    ChangeDistrictCommandHandler,
    ChangePartyCommand,
    ChangePartyCommandHandler,
    ChangeLeaderCommand,
    ChangeLeaderCommandHandler,
    ChangeTemplateCommand,
    ChangeTemplateCommandHandler,
    ModifyCommand,
    ModifyCommandHandler,
    UploadProfileDpCommand,
    UploadProfileDpResponse,
    UploadProfileDpCommandHandler,
    RemoveProfileDpCommand,
    RemoveProfileDpCommandHandler,
    ProfileImageBGRemoveCommand,
    ProfileImageBGRemoveResponse,
    ProfileImageBGRemoveCommandHandler,
    ChangeLanguageCommand,
    ChangeLanguageCommandHandler,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    path="/me",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def me_async(
    tasks: BackgroundTasks,
    filters: UserMeQuery = Depends(),
    container: Container = Depends(get_container),
) -> UserMeResponse:
    """
    Retrieves the authenticated user's profile data, including personal details, political party affiliations, and social media links.

    This endpoint provides the user with their profile information, which includes personal data, political party affiliations,
    social media links, and other relevant details. The response is customized based on the query filters provided.
    If any errors occur during the data retrieval or validation process, an appropriate error message is returned.

    Responses:
      - 200: The user profile data is successfully retrieved.
      - 400: The request failed due to validation errors or invalid input.
      - 401: Unauthorized access to the profile retrieval endpoint.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    filters.id = str(user_ctx.id)

    handler = resolve(UserMeQueryHandler, container)
    handler.tasks = tasks

    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.get(
    path="/profile-photos",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def profile_photos_async(
    filters: PaginatedProfilePhotosQuery = Depends(),
    container: Container = Depends(get_container),
) -> PaginatedResponse[PaginatedProfielDpItem]:
    """
    Retrieve paginated list of user profile photos.

    This endpoint returns a paginated list of profile display pictures (DPs) uploaded by the
    authenticated user. It allows users to view or manage their previously uploaded profile photos.

    Query Parameters:
      - pageIndex (int): The index of the page to retrieve (starting from 1).
      - pageSize (int): Number of items to return per page.

    Responses:
      - 200 OK: Successfully returned the paginated profile photos.
      - 400 Bad Request: Invalid input or processing error occurred.
      - 401 Unauthorized: Request was not authenticated.
      - 422 Unprocessable Entity: Provided query parameters failed validation.
      - 500 Internal Server Error: Unexpected error while processing the request.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(PaginatedProfilePhotosQueryHandler, container)

    filters.id = UniqueId(user_ctx.id)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.get(
    path="/posters",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def posters_async(
    filters: PaginatedPostersQuery = Depends(),
    container: Container = Depends(get_container),
) -> PaginatedResponse[PaginatedPosterItem]:
    """
    Retrieve paginated list of posters created by the authenticated user.

    This endpoint returns a paginated list of posters uploaded or created by the user. 
    It helps in managing and browsing user-generated poster content.

    Query Parameters:
      - pageIndex (int): The index of the page to retrieve (starting from 1).
      - pageSize (int): The number of posters to include in each page.

    Responses:
      - 200 OK: Successfully returned the paginated posters.
      - 400 Bad Request: Invalid input or request processing failed.
      - 401 Unauthorized: Authentication credentials were missing or invalid.
      - 422 Unprocessable Entity: Query parameter validation failed.
      - 500 Internal Server Error: Unexpected error occurred while processing the request.
    """

    user_ctx = resolve(UserContext, container)
    handler = resolve(PaginatedPostersQueryHandler, container)

    filters.id = UniqueId(user_ctx.id)
    result = await handler.handle(filters)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.post(
    path="/signup",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def signup_async(
    container: Container = Depends(get_container),
    command: SignupCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Handles the user signup process by completing the user's profile setup.

    This endpoint allows an authenticated user to complete their signup process.
    It updates the user's profile information, including attributes such as designation,
    WhatsApp status, and referral code. If the signup has already been completed,
    a validation message will be returned to inform the user.

    Responses:
      - 200: The signup process is successfully completed and the user's profile is updated.
      - 400: The signup failed due to validation errors or invalid input.
      - 401: Unauthorized access to the signup endpoint.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(SignupCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/change-state",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def change_state_async(
    container: Container = Depends(get_container),
    command: ChangeStateCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Updates the user's state selection.

    This endpoint allows an authenticated user to change their state selection.
    It validates the provided state ID, ensures the state is active, and updates
    the user's state if it hasn't already been selected. If the operation fails,
    an error response is returned.

    Responses:
      - 200: The state change is successful.
      - 400: The state change failed due to validation errors or invalid input.
      - 401: Unauthorized access.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(ChangeStateCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/change-district",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def change_district_async(
    container: Container = Depends(get_container),
    command: ChangeDistrictCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Updates the user's district selection.

    This endpoint allows an authenticated user to change their district selection.
    It validates the provided district ID, ensures the district is active, and updates
    the user's district if it hasn't already been selected. If the operation fails,
    an error response is returned.

    Responses:
      - 200: The district change is successful.
      - 400: The district change failed due to validation errors or invalid input.
      - 401: Unauthorized access.

    Dependencies:
      - Authorization is required to access this endpoint.
    """

    user_ctx = resolve(UserContext, container)
    handler = resolve(ChangeDistrictCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/change-party",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def change_party_async(
    tasks: BackgroundTasks,
    container: Container = Depends(get_container),
    command: ChangePartyCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Updates the user's party selection.

    This endpoint allows an authenticated user to change their party selection.
    It validates the provided party ID, ensures the party is active and valid for the user's state,
    and updates the user's selection if no conflicts exist. If the operation fails,
    appropriate error messages are returned.

    Responses:
      - 200: The party change is successful.
      - 400: The party change failed due to validation errors or invalid input.
      - 401: Unauthorized access.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    command.id = UniqueId(user_ctx.id)

    handler = resolve(ChangePartyCommandHandler, container)
    handler.tasks = tasks

    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/change-leaders",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def change_leaders_async(
    container: Container = Depends(get_container),
    command: ChangeLeaderCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Updates the user's selected leaders.

    This endpoint allows an authenticated user to update their leader selection for the current party and state.
    It validates the provided leader IDs, ensuring they are active and valid.
    If the operation is successful, it updates the user's leader selection.
    If any validation fails or the provided leader IDs are invalid, appropriate error messages are returned.

    Responses:
      - 200: The leader change is successful.
      - 400: The leader change failed due to validation errors or invalid input.
      - 401: Unauthorized access.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(ChangeLeaderCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/change-template",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def change_template_async(
    container: Container = Depends(get_container),
    command: ChangeTemplateCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Updates the user's template configuration.

    This endpoint allows an authenticated user to update their template settings,
    which may include greeting templates, political templates, and other associated configuration details.
    The provided data is validated, and if valid, it updates the user's template configurations accordingly.
    If there are any validation errors or if the template data is not valid, appropriate error messages are returned.

    Responses:
      - 200: The template configuration is successfully updated.
      - 400: The template change failed due to validation errors or invalid input.
      - 401: Unauthorized access.

    Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(ChangeTemplateCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/change-language",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def change_language_async(
    container: Container = Depends(get_container),
    command: ChangeLanguageCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Updates the user's preferred language.

    This endpoint allows an authenticated user to change their active language preference.
    The system verifies the provided language ID and updates the user's language attribute accordingly.

    ### Responses:
    - **200 OK**: Language updated successfully.
    - **400 Bad Request**: Invalid language ID or failed update.
    - **401 Unauthorized**: Unauthorized access.
    - **422 Unprocessable Entity**: Validation error in the input data.
    - **500 Internal Server Error**: Error occurred during processing.

    ### Dependencies:
    - Requires valid user authentication.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(ChangeLanguageCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.patch("/", deprecated=True)
@router.patch(
    path="",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def modify_async(
    container: Container = Depends(get_container),
    command: ModifyCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Update User Profile and Configuration.

    This endpoint allows an authenticated user to modify their profile and associated configurations.
    The modifications may include personal details (e.g., display name, designation, phone number,
    email ID) and social links, as well as updating template settings for greetings or political templates.

    ### Request Body:
    - **command (ModifyCommand)**: Contains the fields to be updated. Only provided fields will be modified.
      - `display_name`: Optional, the user's display name.
      - `designation`: Optional, the user's designation.
      - `dialcode`: Optional, country dial code for the phone number.
      - `phone_number`: Optional, the user's phone number (must be unique).
      - `email_id`: Optional, the user's email address (must be unique).
      - `primary_dp`: Optional, URL to the user's display picture.
      - `social_links`: Optional, an object containing:
        - `facebook`: Optional, Facebook profile link.
        - `instagram`: Optional, Instagram profile link.
        - `youtube`: Optional, YouTube channel link.
        - `twitter`: Optional, Twitter profile link.

    ### Responses:
    - **200 OK**: Profile and configuration updated successfully. Returns the updated user data.
    - **400 Bad Request**: The modification failed due to validation errors (e.g., duplicate phone number or email).
    - **401 Unauthorized**: Access denied. Authorization is required to use this endpoint.
    - **422 Unprocessable Entity**: Validation error in the request payload.

    ### Notes:
    - Any field not provided in the request body will remain unchanged.
    - Proper validation ensures that unique fields (like phone number or email) do not conflict with existing users.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(ModifyCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/profile-photos",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def upload_profile_image_async(
    container: Container = Depends(get_container),
    command: UploadProfileDpCommand = Body(..., media_type=MediaTypes.JSON),
) -> UploadProfileDpResponse:
    """
    Uploads or updates the user's profile image.

    This endpoint allows an authenticated user to upload or update their profile photo.
    The request must include valid data, and the operation is subject to authentication and validation rules.

    ### Request Body:
    - **command (UploadProfileDpCommand)**: The command object containing the details.
      - `display_name`: Optional, the user's display name.
      - `designation`: Optional, the user's designation.
      - `dialcode`: Optional, country dial code for the phone number.
      - `phone_number`: Optional, the user's phone number (must be unique).

    ### Responses:
    - **200 OK**: The profile photo was successfully uploaded or updated. Returns an object with the upload details.
    - **400 Bad Request**: The upload failed due to validation errors or invalid input.
      Returns a detailed error message.
    - **401 Unauthorized**: The user is not authenticated or lacks proper permissions.
    - **422 Unprocessable Entity**: Validation failed for the provided data.

    ### Dependencies:
      - Authorization is required to access this endpoint.
    """

    user_ctx = resolve(UserContext, container)
    handler = resolve(UploadProfileDpCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data


@router.delete(
    deprecated=True,
    path="/profile-photos",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def delete_profile_image_async(
    container: Container = Depends(get_container),
    command: RemoveProfileDpCommand = Body(..., media_type=MediaTypes.JSON),
) -> MessageResponse:
    """
    Deletes the user's profile photo.

    This endpoint allows an authenticated user to delete their profile photo.
    The request must include valid data, and the operation is subject to authentication and validation rules.

    ### Request Body:
    - **command (RemoveProfileDpCommand)**: The command object containing the photo ID.
      - `photo_id` (str): The unique identifier of the profile photo to be removed.

    ### Responses:
    - **200 OK**: The profile photo was successfully deleted. Returns a success message.
    - **400 Bad Request**: The delete operation failed due to validation errors or invalid input.
      Returns a detailed error message.
    - **401 Unauthorized**: The user is not authenticated or lacks proper permissions.
    - **422 Unprocessable Entity**: Validation failed for the provided data.

    ### Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(RemoveProfileDpCommandHandler, container)

    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.delete(
    path="/profile-photos/{photoId}",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def delete_profile_photo_async(
    container: Container = Depends(get_container),
    photo_id: UniqueId = Path(
        ...,
        alias="photoId",
        min_length=24,
        max_length=24,
        description="Unique identifier of the photo.",
    ),
) -> MessageResponse:
    """
    Deletes the user's profile photo.

    This endpoint allows an authenticated user to delete their profile photo.

    ### **Path Parameter:**
    - **`photoId` (str)** - The unique identifier of the profile photo to be removed.

    ### Responses:
    - **200 OK**: The profile photo was successfully deleted. Returns a success message.
    - **400 Bad Request**: The delete operation failed due to validation errors or invalid input.
      Returns a detailed error message.
    - **401 Unauthorized**: The user is not authenticated or lacks proper permissions.
    - **422 Unprocessable Entity**: Validation failed for the provided data.

    ### Dependencies:
      - Authorization is required to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(RemoveProfileDpCommandHandler, container)

    command = RemoveProfileDpCommand(photo_id=photo_id)
    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return MessageResponse.from_result(result)


@router.post(
    path="/profile-photos/{photoId}/remove-bg",
    responses={
        HTTP_400_BAD_REQUEST: ApiErrorResponses.BAD_REQUEST,
        HTTP_401_UNAUTHORIZED: ApiErrorResponses.UNAUTHORIZED,
        HTTP_422_UNPROCESSABLE_CONTENT: ApiErrorResponses.VALIDATION_ERROR,
        HTTP_500_INTERNAL_SERVER_ERROR: ApiErrorResponses.INTERNAL_SERVER_ERROR,
    },
    dependencies=[Depends(authorize())],
)
async def profile_photo_remove_background_async(
    container: Container = Depends(get_container),
    photo_id: UniqueId = Path(
        ...,
        alias="photoId",
        min_length=24,
        max_length=24,
        description="Unique identifier of the photo.",
    ),
) -> ProfileImageBGRemoveResponse:
    """
    Removes the background from a user's profile image.

    This endpoint allows an authenticated user to remove the background from their profile picture.
    The request must include a valid `photo_id`, and the operation is subject to authentication and validation rules.

    ### Path Parameters:
    - **photoId**: A unique 24-character identifier of the profile image.

    ### Responses:
    - **200 OK**: Background successfully removed, returning the updated image URL and metadata.
    - **400 Bad Request**: The request failed due to validation errors or an invalid image.
    - **401 Unauthorized**: Authentication is required.
    - **422 Unprocessable Entity**: The request contains invalid parameters.

    ### Dependencies:
    - The user must be authenticated to access this endpoint.
    """
    user_ctx = resolve(UserContext, container)
    handler = resolve(ProfileImageBGRemoveCommandHandler, container)

    command = ProfileImageBGRemoveCommand(photo_id=photo_id)
    command.id = UniqueId(user_ctx.id)
    result = await handler.handle(command)

    if not result.succeeded or result.data is None:
        raise HTTPException(status_code=HTTP_400_BAD_REQUEST, detail=result.messages)

    return result.data
