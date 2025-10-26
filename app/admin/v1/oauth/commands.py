from pydantic import Field
from ....schemas.commands import BaseCommand


class VerifyPhoneCommand(BaseCommand):
    """
    Request body schema for authenticating a user via phone number.

    Attributes:
        dialcode (str): The international dialing code (default is "+91").
        phoneNumber (str): The user's phone number (excluding the dial code).
    """

    dialcode: str = Field(
        default="+91", description="International dialing code. Defaults to '+91'."
    )
    phone_number: str = Field(
        ..., description="Phone number of the user (without dial code)."
    )

    @property
    def provider_key(self) -> str:
        """
        Returns a unique key by combining the dial code and phone number.

        The dial code is normalized by removing any leading '+' symbol,
        ensuring the result is a plain numeric string.

        Returns:
          str: Normalized concatenation of dial code and phone number.
        """
        return f"{self.dialcode.lstrip('+')}{self.phone_number}"


class VerifyPhoneResendCommand(VerifyPhoneCommand):
    """
    Request body schema for resending OTP to a registered phone number.

    Attributes:
        dialcode (str): The international dialing code (default is "+91").
        phoneNumber (str): The user's phone number (without the dial code).
        requestId (str): Unique identifier of the previous OTP request.
    """

    request_id: str = Field(
        ..., description="Unique identifier of the previous OTP request."
    )


class VerifyPhoneSubmitCommand(VerifyPhoneCommand):
    """
    Request body schema for verifying an OTP sent to a registered phone number.

    Attributes:
        otp (str): One-Time Password sent to the user's phone number.
        dialcode (str): The international dialing code (default is "+91").
        phoneNumber (str): The user's phone number (without the dial code).
        requestId (str): Unique identifier of the previous OTP request.
    """

    otp: str = Field(
        ..., description="One-Time Password sent to the user's phone number."
    )
    request_id: str = Field(
        ..., description="Unique identifier of the previous OTP request."
    )


class SigninPasswordCommand(BaseCommand):
    """
    Request body schema for authenticating a user via username and password.

    This command carries the user's credentials, which are validated to authenticate the user.

    Attributes:
      username (str): The user's unique username or identifier.
      password (str): The user's password.
    """

    username: str = Field(..., description="The user's unique username or identifier.")
    password: str = Field(..., description="The user's password.")


class RefreshTokenCommand(BaseCommand):
    """
    Request body schema for refreshing an OAuth access token.

    This command includes the current access token and the corresponding refresh token,
    which are used to request a new token pair from the authentication system.

    Attributes:
      token (str): The access token previously issued to the user.
      refresh_token (str): The associated refresh token used to renew access.
    """

    token: str = Field(..., description="Previously issued access token.")
    refresh_token: str = Field(
        ..., description="Refresh token used to renew the access token."
    )
