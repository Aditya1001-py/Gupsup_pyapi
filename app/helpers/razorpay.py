from logging import getLogger
from abc import ABC, abstractmethod
from typing import Any, List, Optional, Tuple, Union
from bson import ObjectId
from razorpay import Client as RazorpayClient
from requests.sessions import Session
from ..core.base import UniqueId
from ..data.repository import Repository
from ..data.models.gateway import PaymentGatewayType, PaymentGateway, RazorpayWebhook
from ..core.utils import datetime_now
from .models.razorpay import RazorpayCreateSubscription

_LOGGER = getLogger(__name__)


class IRazorpay(ABC):

    @abstractmethod
    async def get_gateways(
        self,
        gateway_id: Optional[UniqueId] = None,
        scan_parent: bool = False,
        include_inactives: bool = False,
    ) -> List[PaymentGateway]:
        """
        Retrieve a list of payment gateways based on the provided filters.

        Parameters:
          gateway_id (Optional[UniqueId]): The unique ID of the gateway to retrieve.
            If not provided, all gateways are returned.
          scan_parent (bool): If True, the search will include gateways whose
            PARENT_ID matches the provided gateway ID. Default is False.
          include_inactives (bool): If True, the search will include inactive
            gateways as well. Default is False.

        Returns:
          GenericResult[List[PaymentGateway]]: A result object containing the list
          of matching PaymentGateway entities, or an empty list if no gateways
          match the criteria.

        Raises:
          NotImplementedError: If the method is not implemented by the subclass.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_active_gateway(
        self,
        gateways: Optional[List[PaymentGateway]] = None,
        gateway_id: Optional[UniqueId] = None,
        scan_parent: bool = False,
        include_inactives: bool = False,
    ) -> PaymentGateway:
        """
        Retrieve a single active payment gateway based on the provided criteria.

        Parameters:
          gateways (Optional[List[PaymentGateway]]): An optional list of PaymentGateway
            objects to search from. If not provided, gateways will be fetched using
            the `get_gateways` method based on the provided filters.
          gateway_id (Optional[UniqueId]): The unique ID of the desired gateway. If not provided,
            the method will attempt to find the first suitable active gateway.
          scan_parent (bool): If True, the search will also consider gateways whose
            PARENT_ID matches the provided gateway ID. Default is False.
          include_inactives (bool): If True, inactive gateways will be included in the search.
            Default is False.

        Returns:
          PaymentGateway: The first matching active PaymentGateway object.

        Raises:
          ValueError: If no suitable gateway is found based on the provided criteria.
          NotImplementedError: If the method is not implemented by the subclass.

        Notes:
          - The search prioritizes gateways as follows:
            1. Active gateway with matching ID.
            2. Any gateway with matching ID or active status.
            3. Any inactive gateway if `include_inactives` is True.

          - This method is intended to be overridden by subclasses to provide custom
            gateway retrieval logic based on the application's specific requirements.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_client(
        self,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
        scan_parent_gateways: bool = False,
        include_inactive_gateways: bool = False,
    ) -> Tuple[RazorpayClient, PaymentGateway]:
        """
        Retrieve a Razorpay client and the associated payment gateway.

        Parameters:
          gateway (Optional[Union[PaymentGateway, UniqueId]]): An existing PaymentGateway
            instance or the unique gateway ID to use. If not provided, the method will
            attempt to find an active gateway using the `get_active_gateway` method.s.
          scan_parent_gateways (bool): If True, the search for an active gateway will
            include parent gateways if a matching child is not found. Default is False.
          include_inactive_gateways (bool): If True, inactive gateways will be included
            in the search if no active gateway is found. Default is False.

        Returns:
          Tuple[RazorpayClient,PaymentGateway]: A tuple containing the initialized
            RazorpayClient instance and the associated PaymentGateway object.

        Raises:
          ValueError: If no suitable gateway is found or if the provided gateway is a string
            and no matching gateway is found.
          NotImplementedError: If the method is not implemented by the subclass.

        Notes:
          - If a gateway object is not provided, this method will attempt to find an
            active gateway based on the provided parameters.
          - The RazorpayClient is initialized using the gateway's API key and secret
            for authentication.
          - This method must be implemented by subclasses to provide custom client
            retrieval logic based on the application's specific requirements.
        """
        raise NotImplementedError()

    @abstractmethod
    async def verify_webhook_signature(
        self,
        payload: str,
        signature: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[bool, Optional[PaymentGateway]]:
        """
        Verifies the Razorpay webhook signature against the provided payload and signature.

        Parameters:
          payload (str): The raw JSON payload received from the Razorpay webhook.
          signature (str): The signature provided in the Razorpay webhook request headers.
          gateway (Optional[Union[PaymentGateway, UniqueId]]): An existing PaymentGateway
            instance or the unique gateway ID to use. If not provided, the method will
            attempt to find an active gateway using the `get_client` method.

        Returns:
          Tuple[bool,Optional[PaymentGateway]]: A tuple containing:
            - A boolean indicating whether the signature is valid.
            - The associated PaymentGateway object if available.

        Raises:
          NotImplementedError: If the method is not implemented by the subclass.

        Notes:
          - If the gateway has no webhook secret, the method will return (False, gateway)
            without attempting verification.
          - This method supports both active and inactive gateways to allow verification
            of legacy webhook events.
          - It relies on the `verify_webhook_signature` utility provided by the Razorpay SDK.
        """
        raise NotImplementedError()

    @abstractmethod
    async def verify_subscription_signature(
        self,
        payment_id: str,
        subscription_id: str,
        signature: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[bool, Optional[PaymentGateway]]:
        raise NotImplementedError()

    @abstractmethod
    async def create_subscription(
        self,
        model: RazorpayCreateSubscription,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[PaymentGateway, Any]:
        """
        Creates a new subscription on the Razorpay platform using the provided model
        and gateway information.

        Parameters:
          model (RazorpayCreateSubscription): The subscription model containing the
            plan ID, quantity, total count, and additional metadata required to create
            the subscription.
          gateway (Optional[Union[PaymentGateway, UniqueId]]): An existing PaymentGateway
            object or the unique gateway ID to use. If not provided, the method will
            attempt to find an active gateway using the `get_client` method.

        Returns:
          GenericResult[Tuple[PaymentGateway,Any]]: A result object containing the
            associated PaymentGateway and the Razorpay subscription response. The result
            will indicate success or failure based on the API response.

        Raises:
          ValueError: If the specified gateway is not found or is inactive.
          NotImplementedError: If the method is not implemented by the subclass.
          Exception: For any unexpected errors encountered during the subscription
            creation process.

        Notes:
          - The gateway ID from the provided model will be included in the subscription
            notes for traceability.
          - Addons, if present, will be correctly formatted based on the presence of
            item IDs.
          - This method must be implemented by subclasses to provide custom subscription
            creation logic based on the application's specific requirements.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_subscription_invoices(
        self,
        rzp_subscription_id: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[List[Any], PaymentGateway]:
        """
        Retrieves all invoices associated with the specified Razorpay subscription ID.

        Parameters:
          rzp_subscription_id (str): The unique identifier of the Razorpay subscription
            for which to fetch invoices.
          gateway (Optional[Union[PaymentGateway, UniqueId]]): An existing PaymentGateway
            instance or the unique gateway ID to use. If not provided, the method will
            attempt to find an active gateway using the `get_client` method.

        Returns:
          GenericResult[Tuple[List[Any], PaymentGateway]]: A result object containing:
            - A list of invoices associated with the subscription.
            - The associated PaymentGateway object.

        Raises:
          NotImplementedError: If the method is not implemented by the subclass.
          Exception: For any unexpected errors encountered during invoice retrieval.

        Notes:
          - This method attempts to find an active gateway if a specific gateway is not
            provided, including scanning parent gateways if necessary.
          - Returns a failed GenericResult in case of errors, with a descriptive message
            for easier debugging.
          - Invoices are returned as a list of raw Razorpay API responses.
        """
        raise NotImplementedError()

    @abstractmethod
    async def get_subscription(
        self,
        rzp_subscription_id: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[Any, PaymentGateway]:
        raise NotImplementedError()


class RazorpayError(Exception):
    """Custom exception for Razorpay-related errors."""

    pass


class Razorpay(IRazorpay):

    def __init__(
        self,
        gateway_repo: Repository[PaymentGateway],
        razorpay_webhook_repo: Repository[RazorpayWebhook],
    ) -> None:
        self._request_session = Session()
        self._gateway_repo = gateway_repo
        self._razorpay_webhook_repo = razorpay_webhook_repo

    async def get_gateways(
        self,
        gateway_id: Optional[UniqueId] = None,
        scan_parent: bool = False,
        include_inactives: bool = False,
    ) -> List[PaymentGateway]:

        query = {
            PaymentGateway.F.TYPE_ID: PaymentGatewayType.RAZORPAY.value,
        }
        and_filters = []
        if not include_inactives:  # Only include active gateways
            query[PaymentGateway.F.IS_ACTIVE] = True
            and_filters.append(
                {
                    "$or": [
                        {PaymentGateway.F.EXPIRED_AT: {"$exists": False}},
                        {PaymentGateway.F.EXPIRED_AT: {"$gte": datetime_now()}},
                    ]
                }
            )

        # Handle gateway ID and parent scanning
        if gateway_id:
            if scan_parent:
                and_filters.append(
                    {
                        "$or": [
                            {PaymentGateway.F.ID: gateway_id},
                            {PaymentGateway.F.PARENT_ID: gateway_id},
                        ]
                    }
                )
            else:
                query[PaymentGateway.F.ID] = gateway_id

        if len(and_filters) > 0:
            query["$and"] = and_filters

        gateways = await self._gateway_repo.find_async(query, False)
        if not gateways:
            raise RazorpayError("No gateways found matching the provided criteria.")

        gateways.sort(key=lambda x: (x.id != gateway_id, not x.is_active))
        return gateways

    async def get_active_gateway(
        self,
        gateways: Optional[List[PaymentGateway]] = None,
        gateway_id: Optional[UniqueId] = None,
        scan_parent: bool = False,
        include_inactives: bool = False,
    ) -> PaymentGateway:

        # Fetch gateways if not provided
        if gateways is None or len(gateways) == 0:
            gateways = await self.get_gateways(
                gateway_id=gateway_id,
                include_inactives=include_inactives,
                scan_parent=scan_parent,
            )

        # Attempt to find an active gateway with the specified ID
        gateway = next(
            (x for x in gateways if x.id == gateway_id and x.is_active), None
        )

        # Fallback to the first matching ID or active gateway
        if not gateway:
            gateway = next(
                (
                    x
                    for x in gateways
                    if x.id == gateway_id or (x.id != gateway_id and x.is_active)
                ),
                None,
            )

        # Final fallback to any inactive gateway if allowed
        if not gateway and include_inactives:
            gateway = next((x for x in gateways if x.id != gateway_id), None)

        if not gateway:
            raise RazorpayError(
                "No active gateway found matching the provided criteria."
            )

        return gateway

    async def get_client(
        self,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
        scan_parent_gateways: bool = False,
        include_inactive_gateways: bool = False,
    ) -> Tuple[RazorpayClient, PaymentGateway]:

        # Fetch gateway if only an ID is provided
        if isinstance(gateway, (UniqueId, ObjectId)) or gateway is None:
            gateway = await self.get_active_gateway(
                gateway_id=(
                    gateway if isinstance(gateway, (UniqueId, ObjectId)) else None
                ),
                scan_parent=scan_parent_gateways,
                include_inactives=include_inactive_gateways,
            )

        rzp = RazorpayClient(
            session=self._request_session, auth=(gateway.api_key, gateway.api_secret)
        )
        return rzp, gateway

    async def verify_webhook_signature(
        self,
        payload: str,
        signature: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[bool, Optional[PaymentGateway]]:

        try:
            # Retrieve the client and associated gateway
            rzp, gateway = await self.get_client(
                gateway=gateway,
                scan_parent_gateways=True,
                include_inactive_gateways=True,
            )

            verified = rzp.utility.verify_webhook_signature(payload, signature, gateway.webhook_secret)  # type: ignore
            return (verified, gateway)

        except RazorpayError:
            raise

        except Exception:
            _LOGGER.exception(
                "An unexpected error occurred during webhook verification. Options: %s",
                {
                    "gatewayId": (
                        gateway.id
                        if gateway and isinstance(gateway, PaymentGateway)
                        else "N/A"
                    ),
                    "payload": payload,
                    "signature": signature,
                },
            )
            return (False, None)

    async def verify_subscription_signature(
        self,
        payment_id: str,
        subscription_id: str,
        signature: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[bool, Optional[PaymentGateway]]:

        try:
            # Retrieve the client and associated gateway
            rzp, gateway = await self.get_client(
                gateway=gateway,
                scan_parent_gateways=True,
                include_inactive_gateways=True,
            )

            verified = rzp.utility.verify_subscription_payment_signature(  # type: ignore
                {  # type: ignore
                    "razorpay_subscription_id": subscription_id,
                    "razorpay_payment_id": payment_id,
                    "razorpay_signature": signature,
                    "secret": gateway.api_secret,
                }
            )
            return (verified, gateway)

        except RazorpayError:
            raise

        except Exception:
            _LOGGER.exception(
                "An unexpected error occurred during webhook verification. Options: %s",
                {
                    "gatewayId": (
                        gateway.id
                        if gateway and isinstance(gateway, PaymentGateway)
                        else "N/A"
                    ),
                    "subscriptionId": subscription_id,
                    "paymentId": payment_id,
                    "signature": signature,
                },
            )
            return (False, None)

    async def create_subscription(
        self,
        model: RazorpayCreateSubscription,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[PaymentGateway, Any]:

        try:
            # Retrieve Razorpay client and associated gateway
            rzp, gateway = await self.get_client(
                gateway=gateway, scan_parent_gateways=True
            )

            # Prepare subscription options
            options = {
                "plan_id": model.plan_id,
                "customer_notify": 0,
                "quantity": model.quantity,
                "total_count": model.total_count,
            }

            if model.notes:
                model.notes.gateway_id = str(gateway.id)
                options["notes"] = model.notes.to_rzp_notes()

            if model.start_at:
                options["start_at"] = int(model.start_at.timestamp())

            if model.addons:
                if any("itemId" in addon for addon in model.addons):
                    options["addons"] = [
                        {"item_id": x.get("itemId"), "quantity": x.get("quantity")}
                        for x in model.addons
                    ]
                else:
                    options["addons"] = [{"item": x} for x in model.addons]

            subscription = rzp.subscription.create(options)  # type: ignore
            return (gateway, subscription)

        except RazorpayError:
            raise

        except Exception:
            _LOGGER.exception(
                "An error occered while creating subscription in razorpay. Options: %s",
                {
                    "options": locals().get("options", {}),
                    "gatewayId": (
                        gateway.id
                        if gateway and isinstance(gateway, PaymentGateway)
                        else "N/A"
                    ),
                },
            )
            raise RazorpayError(
                "An error occered while creating subscription in razorpay."
            )

    async def get_subscription(
        self,
        rzp_subscription_id: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[Any, PaymentGateway]:

        try:

            rzp, gateway = await self.get_client(
                gateway=gateway, scan_parent_gateways=True
            )

            # Fetch the invoices for the subscription
            response = rzp.subscription.fetch(subscription_id=rzp_subscription_id)  # type: ignore
            return (response, gateway)

        except RazorpayError:
            raise

        except Exception:
            _LOGGER.exception(
                "An error occurred while fetching subscription. Options: %s",
                {
                    "rzpSubscriptionId": rzp_subscription_id,
                    "gatewayId": (
                        gateway.id if isinstance(gateway, PaymentGateway) else gateway
                    ),
                },
            )
            raise RazorpayError("An error occurred while fetching subscription.")

    async def get_subscription_invoices(
        self,
        rzp_subscription_id: str,
        gateway: Optional[Union[PaymentGateway, UniqueId]] = None,
    ) -> Tuple[List[Any], PaymentGateway]:

        try:
            # Retrieve the Razorpay client and associated gateway
            rzp, gateway = await self.get_client(
                gateway=gateway, scan_parent_gateways=True
            )

            # Fetch the invoices for the subscription
            response = rzp.invoice.all({"subscription_id": rzp_subscription_id})  # type: ignore
            invoices = response.get("items", [])

            return (invoices, gateway)

        except RazorpayError:
            raise

        except Exception:
            _LOGGER.exception(
                "An error occurred while fetching subscription invoices. Options: %s",
                {
                    "rzp_subscription_id": rzp_subscription_id,
                    "gateway_id": (
                        gateway.id if isinstance(gateway, PaymentGateway) else gateway
                    ),
                },
            )
            raise RazorpayError(
                "An error occurred while fetching subscription invoices."
            )
