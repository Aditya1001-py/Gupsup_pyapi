from pydantic import Field
from ....schemas.responses import BaseResponse


class AddDeviceResponse(BaseResponse):
    """
    Represents the response model for device registration.

    Attributes:
      device_id (str): A unique identifier for the device.
    """

    device_id: str = Field(..., description="A unique identifier for the device.")


class RemoveDeviceResponse(BaseResponse):
    """
    Represents the response model for device registration.

    Attributes:
      device_id (str): A unique identifier for the device.
    """

    device_id: str = Field(..., description="A unique identifier for the device.")
