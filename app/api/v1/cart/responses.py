from typing import Dict, Optional
from pydantic import Field
from ....schemas.responses import BaseResponse
from ....data.models.gateway import PaymentGatewayType


class RazorpayPrefillOption(BaseResponse):
    contact: Optional[str] = Field(
        default=None, description="The contact number to prefill in the payment form."
    )
    email: Optional[str] = Field(
        default=None, description="The email address to prefill in the payment form."
    )
    method: Optional[str] = Field(
        default=None, description="The payment method to prefill."
    )


class RazorpayThemeOption(BaseResponse):
    hide_topbar: bool = Field(
        default=False,
        alias="hide_topbar",
        description="Flag to hide the top bar on the payment form.",
    )
    color: Optional[str] = Field(
        default=None, description="Theme color of the payment form."
    )
    backdrop_color: Optional[str] = Field(
        default=None,
        alias="backdrop_color",
        description="Backdrop color of the payment modal.",
    )


class RazorpayModalOption(BaseResponse):
    backdropclose: bool = Field(
        default=False,
        description="Allow closing the modal by clicking on the backdrop.",
    )
    escape: bool = Field(
        default=False, description="Allow closing the modal using the escape key."
    )
    handleback: bool = Field(
        default=True, description="Handle the browser back button within the modal."
    )
    confirm_close: bool = Field(
        default=False,
        alias="confirm_close",
        description="Prompt the user for confirmation before closing the modal.",
    )
    animation: bool = Field(default=True, description="Enable animation in the modal.")


class RazorpayReadonlyOption(BaseResponse):
    contact: bool = Field(default=True, description="Make the contact field readonly.")
    email: bool = Field(default=True, description="Make the email field readonly.")
    name: bool = Field(default=True, description="Make the name field readonly.")


class RazorpayHiddenOption(BaseResponse):
    contact: bool = Field(default=True, description="Hide the contact field.")
    email: bool = Field(default=True, description="Hide the email field.")


class RazorpayRetryOption(BaseResponse):
    enabled: bool = Field(
        default=True, description="Enable retry option for the payment."
    )
    max_count: int = Field(
        default=5, alias="max_count", description="Maximum number of retries allowed."
    )


class RazorpayConfigDisplayOption(BaseResponse):
    language: str = Field(
        default="en", description="Language setting for the payment display."
    )


class RazorpayConfigOption(BaseResponse):
    display: RazorpayConfigDisplayOption = Field(
        default_factory=RazorpayConfigDisplayOption,
        description="Configuration for display settings.",
    )


class RazorpayCheckoutOption(BaseResponse):
    key: str = Field(..., description="The Razorpay API key.")
    amount: Optional[int] = Field(
        default=None, description="The payment amount in smallest currency unit."
    )
    currency: str = Field(default="INR", description="The currency for the payment.")
    name: str = Field(default="DrawFix", description="The merchant or business name.")
    description: Optional[str] = Field(
        default=None, description="Description of the payment."
    )
    image: Optional[str] = Field(
        default="https://drawfixpub.b-cdn.net/logos/drawfix-logo-128x128-tiny.png",
        description="URL of the image to display in the payment form.",
    )
    order_id: Optional[str] = Field(
        default=None,
        alias="order_id",
        description="The order ID associated with the payment.",
    )
    prefill: RazorpayPrefillOption = Field(
        default_factory=RazorpayPrefillOption,
        description="Prefill information for the payment form.",
    )
    notes: Dict[str, str] = Field(
        default_factory=dict, description="Custom notes for the payment."
    )
    show_coupons: bool = Field(
        default=False,
        alias="show_coupons",
        description="Determines whether to show the coupons to customer on the checkout.",
    )
    theme: RazorpayThemeOption = Field(
        default_factory=RazorpayThemeOption,
        description="Theme settings for the payment form.",
    )
    modal: RazorpayModalOption = Field(
        default_factory=RazorpayModalOption,
        description="Modal settings for the payment.",
    )
    subscription_id: Optional[str] = Field(
        default=None,
        alias="subscription_id",
        description="Subscription ID for recurring payments.",
    )
    subscription_card_change: bool = Field(
        default=False,
        alias="subscription_card_change",
        description="Flag to allow card change during subscription.",
    )
    recurring: bool = Field(
        default=False, description="Flag for recurring payment setup."
    )
    callback_url: Optional[str] = Field(
        default=None, alias="callback_url", description="Callback URL for the payment."
    )
    redirect: bool = Field(
        default=False, description="Flag to enable redirect after payment."
    )
    customer_id: Optional[str] = Field(
        default=None, alias="customer_id", description="Customer ID for the payment."
    )
    remember_customer: bool = Field(
        default=False,
        alias="remember_customer",
        description="Flag to remember customer details.",
    )
    timeout: int = Field(
        default=1200, description="Timeout duration for the payment form in seconds."
    )
    readonly: RazorpayReadonlyOption = Field(
        default_factory=RazorpayReadonlyOption,
        description="Readonly settings for the payment form.",
    )
    hidden: RazorpayHiddenOption = Field(
        default_factory=RazorpayHiddenOption,
        description="Hidden settings for the payment form.",
    )
    send_sms_hash: bool = Field(
        default=True,
        alias="send_sms_hash",
        description="Flag to enable sending SMS hash for UPI payments.",
    )
    allow_rotation: bool = Field(
        default=False,
        alias="allow_rotation",
        description="Flag to allow screen rotation during payment.",
    )
    retry: RazorpayRetryOption = Field(
        default_factory=RazorpayRetryOption,
        description="Retry settings for the payment.",
    )
    config: RazorpayConfigOption = Field(
        default_factory=RazorpayConfigOption,
        description="Additional configuration settings for the payment.",
    )


class ValidateCartResponse(BaseResponse):
    gateway_type: PaymentGatewayType = Field(
        default=PaymentGatewayType.RAZORPAY, description="The payment gateway type."
    )
    gateway_id: str = Field(..., description="")
    razorpay_options: Optional[RazorpayCheckoutOption] = Field(
        default=None, description="Options specific to Razorpay gateway."
    )
