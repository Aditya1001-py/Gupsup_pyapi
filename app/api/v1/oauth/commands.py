from pydantic import Field
from ....schemas.commands import BaseCommand


class GoogleOAuthCommand(BaseCommand):
    """
    Request body schema for authenticating a user via Google OAuth.

    This command carries the ID token received from Google's OAuth flow,
    which is verified to authenticate or register the user.

    Attributes:
      - id_token (str): The Google-issued ID token used for verifying the user's identity.
    """

    id_token: str = Field(
        ...,
        description="Google-issued ID token used to verify and authenticate the user.",
    )


class RefreshTokenCommand(BaseCommand):
    """
    Request body schema for refreshing an OAuth access token.

    This command includes the current access token and the corresponding refresh token,
    which are used to request a new token pair from the authentication system.

    Attributes:
      - token (str): The access token previously issued to the user.
      - refresh_token (str): The associated refresh token used to renew access.
    """

    token: str = Field(..., description="Previously issued access token.")
    refresh_token: str = Field(
        ..., description="Refresh token used to renew the access token."
    )
