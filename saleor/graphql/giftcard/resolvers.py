from decimal import Decimal

import prices
from django.db.models import Count, Q, Sum
from django.utils import timezone

from ...giftcard import models
from ..core.context import get_database_connection_name
from .filters import filter_gift_cards_for_summary


def resolve_gift_card(info, id):
    return (
        models.GiftCard.objects.using(get_database_connection_name(info.context))
        .filter(pk=id)
        .first()
    )


def resolve_gift_cards(info):
    return models.GiftCard.objects.using(
        get_database_connection_name(info.context)
    ).all()


def resolve_gift_card_tags(info):
    return models.GiftCardTag.objects.using(
        get_database_connection_name(info.context)
    ).all()


def resolve_gift_card_summary(info, filter=None):
    qs = resolve_gift_cards(info)
    qs = filter_gift_cards_for_summary(qs, filter)

    today = timezone.now().date()
    low_balance_threshold = Decimal("10.00")
    if filter and filter.get("low_balance_threshold") is not None:
        low_balance_threshold = filter["low_balance_threshold"]

    currency = _get_summary_currency(qs, filter)
    totals = qs.aggregate(
        total_count=Count("id"),
        active_count=Count(
            "id",
            filter=Q(is_active=True)
            & (Q(expiry_date__isnull=True) | Q(expiry_date__gte=today)),
        ),
        inactive_count=Count("id", filter=Q(is_active=False)),
        expired_count=Count("id", filter=Q(expiry_date__lte=today)),
        used_count=Count("id", filter=Q(used_by_email__isnull=False)),
        low_balance_count=Count(
            "id", filter=Q(current_balance_amount__lte=low_balance_threshold)
        ),
        tagged_count=Count("tags"),
        total_initial_balance=Sum("initial_balance_amount"),
        total_current_balance=Sum("current_balance_amount"),
    )

    total_count = totals["total_count"] or 0
    total_current_balance = totals["total_current_balance"] or Decimal("0.00")
    total_initial_balance = totals["total_initial_balance"] or Decimal("0.00")
    redeemed_balance = total_initial_balance - total_current_balance

    return {
        "currency": currency,
        "total_count": total_count,
        "active_count": totals["active_count"] or 0,
        "inactive_count": totals["inactive_count"] or 0,
        "expired_count": totals["expired_count"] or 0,
        "used_count": totals["used_count"] or 0,
        "low_balance_count": totals["low_balance_count"] or 0,
        "tagged_count": totals["tagged_count"] or 0,
        "total_initial_balance": _to_money(total_initial_balance, currency),
        "total_current_balance": _to_money(total_current_balance, currency),
        "redeemed_balance": _to_money(redeemed_balance, currency),
        "average_current_balance": _to_money(
            _get_average(total_current_balance, total_count), currency
        ),
    }


def _get_summary_currency(qs, filter):
    if filter and filter.get("currency"):
        return filter["currency"]

    return qs.order_by("currency").values_list("currency", flat=True).first()


def _to_money(amount, currency):
    if currency is None:
        return None
    return prices.Money(amount, currency)


def _get_average(amount, total_count):
    if not total_count:
        return Decimal("0.00")
    return amount / total_count
