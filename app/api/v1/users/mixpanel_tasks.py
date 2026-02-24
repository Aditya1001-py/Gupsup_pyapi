from bson import ObjectId
from typing import Optional

from ....core.base import UniqueId
from ....core.logging import get_logger
from ....container import initialize_container, resolve
from ....helpers.mixpanel import IMixpanelClient
from ....data.repository import Repository
from ....data.models.subscription import Subscription, SubscriptionExtendedAttribute
from ....data.models.product import Product, ProductPlan
from ....data.models.user import UserExtendedAttribute, UserPoliticalParty
from ....data.models.base import ExtendedAttributeType
#from ....data.models.politicalparty import PoliticalParty
from ....data.models.countrystate import CountryState, CountryDistrict
from .responses import UserMeResponse

_LOGGER = get_logger(__name__)


async def set_user_profile(me: UserMeResponse, device_id: Optional[str] = None):
    container = initialize_container(True)

    try:
        mixpanel = resolve(IMixpanelClient, container)
        mixpanel.initialize(device_id)
        # mixpanel.identify(me.id)
        profile_props = {
            "$name": me.display_name,
            "$first_name": me.first_name,
            "$last_name": me.last_name,
            "$email": me.email_id,
            "has_premium_plan": me.has_premium_plan,
        }

        if me.phone_number:
            profile_props["$phone"] = f"{me.dialcode}{me.phone_number}"

        if me.profile_dp:
            profile_props["$avatar"] = me.profile_dp

        if me.party_data:
            party_props = {
                k: v
                for k, v in {
                    "political_party_id": me.party_data.party_id,
                    "political_party_name": me.party_data.party_name,
                    "country_state_id": me.party_data.state_id,
                    "country_state_name": me.party_data.state_name,
                    "country_district_id": me.party_data.district_id,
                    "country_district_name": me.party_data.district_name,
                }.items()
                if v is not None
            }
            profile_props.update(party_props)

        if me.has_premium_plan and me.premium_details:
            subscription_repo = resolve(Repository[Subscription], container)
            if not (
                subscription := await subscription_repo.get_by_id_async(
                    id=str(me.premium_details.subscription_id), include_deleted=False
                )
            ):
                raise ValueError(
                    f"Subscription not found for ID: {me.premium_details.subscription_id}"
                )

            product_repo = resolve(Repository[Product], container)
            if not (
                product := await product_repo.get_by_id_async(
                    me.premium_details.product_id
                )
            ):
                raise ValueError(
                    f"Product not found for ID: {me.premium_details.product_id}"
                )

            plan_ids = list(
                filter(None, [subscription.plan_id, subscription.trial_plan_id])
            )
            plan_repo = resolve(Repository[ProductPlan], container)
            if not (plans := await plan_repo.get_by_ids_async(plan_ids)):
                raise ValueError(f"No product plans found for IDs: {plan_ids}")

            if not (
                plan := next((p for p in plans if p.id == subscription.plan_id), None)
            ):
                raise ValueError(
                    f"Active plan (ID: {subscription.plan_id}) not found among retrieved plans."
                )

            premium_props = {
                "premium_product_type": me.premium_details.product_type.name,
                "premium_product_id": me.premium_details.product_id,
                "premium_product_title": product.title,
                "premium_plan_id": subscription.plan_id,
                "premium_plan_title": plan.title,
                "premium_plan_validity": subscription.validity,
                "premium_pricing_id": subscription.pricing_id,
                "premium_created_at": me.premium_details.created_at,
                "premium_started_at": me.premium_details.started_at,
                "premium_expired_at": me.premium_details.expired_at,
                "premium_is_free": me.premium_details.is_free,
                "premium_mode": me.premium_details.mode.name,
                "premium_status": me.premium_details.status.name,
                "premium_enrollment_id": me.premium_details.enrollment_id,
                "premium_subscription_id": me.premium_details.subscription_id,
                "premium_subscription_status": subscription.status.name,
            }

            subs_attr_repo = resolve(
                Repository[SubscriptionExtendedAttribute], container
            )
            attributes = await subs_attr_repo.get_all_async(
                func=lambda x: {
                    **x,
                    SubscriptionExtendedAttribute.Fields.IS_ACTIVE: True,
                    SubscriptionExtendedAttribute.Fields.KEY: SubscriptionExtendedAttribute.Keys.RAZORPAY_SUBSCRIPTION_ID,
                    SubscriptionExtendedAttribute.Fields.ENTITY_ID: subscription.id,
                },
                include_deleted=False,
            )
            if attr := next(iter(attributes), None):
                premium_props.update({"premium_razorpay_subscription_id": attr.text})

            if subscription.has_trial and (
                trial_plan := next(
                    (p for p in plans if p.id == subscription.trial_plan_id), None
                )
            ):
                premium_props.update(
                    {
                        "premium_trial_plan_id": subscription.trial_plan_id,
                        "premium_trial_plan_title": trial_plan.title,
                        "premium_trial_pricing_id": subscription.trial_pricing_id,
                        "premium_trial_validity": subscription.trial_validity,
                    }
                )

            premium_props = {k: v for k, v in premium_props.items() if v is not None}
            profile_props.update(premium_props)

        mp = mixpanel.get_client()
        mp.people_set_once(me.id, {"$created": me.created_at})
        mixpanel.set_user_profile(me.id, profile_props)

        user_attr_repo = resolve(Repository[UserExtendedAttribute], container)
        attrs = await user_attr_repo.get_all_async(
            func=lambda x: {
                **x,
                UserExtendedAttribute.Fields.KEY: UserExtendedAttribute.Keys.MIXPANEL_INITIALIZED,
                UserExtendedAttribute.Fields.IS_ACTIVE: True,
                UserExtendedAttribute.Fields.ENTITY_ID: me.id,
            },
            include_deleted=False,
        )

        if not (mxattr := next(iter(attrs), None)):
            mxattr = UserExtendedAttribute(
                _id=UniqueId(ObjectId()),
                entity_id=me.id,
                key=UserExtendedAttribute.Keys.MIXPANEL_INITIALIZED,
                type_id=ExtendedAttributeType.Boolean.value,
                boolean=True,
            )
            await user_attr_repo.insert_async(mxattr)
            return

        mxattr.boolean = True
        await user_attr_repo.update_async(mxattr)

    except Exception as exc:
        _LOGGER.exception(f"Failed to set Mixpanel profile for [ID:{me.id}].")


async def set_user_party_detail(
    user_party: UserPoliticalParty, device_id: Optional[str] = None
):
    container = initialize_container(True)

    try:
        mixpanel = resolve(IMixpanelClient, container)
        mixpanel.initialize(device_id)
        mixpanel.identify(user_party.user_id)

        state_repo = resolve(Repository[CountryState], container)
        if not (state := await state_repo.get_by_id_async(user_party.state_id)):
            raise ValueError(
                f"State not found for ID: {user_party.state_id}. "
                "Cannot update Mixpanel profile without a valid state."
            )

        profile_props = {"country_state_id": state.id, "country_state_name": state.name}

        #party_repo = resolve(Repository[PoliticalParty], container)
        # if user_party.party_id and (
        #     #party := await party_repo.get_by_id_async(user_party.party_id)
        # ):
        #     profile_props.update(
        #         {
        #             #"political_party_id": party.id,
        #             "political_party_name": party.name,
        #         }
        #     )

        district_repo = resolve(Repository[CountryDistrict], container)
        if user_party.district_id and (
            district := await district_repo.get_by_id_async(user_party.district_id)
        ):
            profile_props.update(
                {
                    "country_district_id": district.id,
                    "country_district_name": district.name,
                }
            )

        profile_props = {k: v for k, v in profile_props.items() if v is not None}
        mixpanel.set_user_profile(user_party.user_id, profile_props)
        _LOGGER.info("Mixpanel party profile updated successfully.")

    except Exception as exc:
        _LOGGER.exception(
            f"Mixpanel party profile update failed for [ID:{user_party.user_id}]."
        )
