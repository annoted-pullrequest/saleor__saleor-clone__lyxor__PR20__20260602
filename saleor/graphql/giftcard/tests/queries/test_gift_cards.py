import datetime
from decimal import Decimal

import graphene

from ....core.prices import Money
from ....giftcard.models import GiftCard, GiftCardTag
from ....tests.utils import get_graphql_content

QUERY_GIFT_CARDS = """
    query giftCards{
        giftCards(first: 10) {
            edges {
                node {
                    id
                    last4CodeChars
                }
            }
            totalCount
        }
    }
"""

QUERY_GIFT_CARD_SUMMARY = """
    query giftCardSummary($filter: GiftCardSummaryFilterInput) {
        giftCardSummary(filter: $filter) {
            currency
            totalCount
            activeCount
            inactiveCount
            expiredCount
            usedCount
            lowBalanceCount
            taggedCount
            totalInitialBalance {
                amount
                currency
            }
            totalCurrentBalance {
                amount
                currency
            }
            redeemedBalance {
                amount
                currency
            }
            averageCurrentBalance {
                amount
                currency
            }
        }
    }
"""


def test_query_gift_cards_by_staff(
    staff_api_client, gift_card, gift_card_created_by_staff, permission_manage_gift_card
):
    # given
    query = QUERY_GIFT_CARDS
    gift_card_id = graphene.Node.to_global_id("GiftCard", gift_card.pk)
    gift_card_created_by_staff_id = graphene.Node.to_global_id(
        "GiftCard", gift_card_created_by_staff.pk
    )

    # when
    response = staff_api_client.post_graphql(
        query, permissions=[permission_manage_gift_card]
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["giftCards"]["edges"]
    assert len(data) == 2
    assert data[0]["node"]["id"] == gift_card_created_by_staff_id
    assert data[0]["node"]["last4CodeChars"] == gift_card_created_by_staff.display_code
    assert data[1]["node"]["id"] == gift_card_id
    assert data[1]["node"]["last4CodeChars"] == gift_card.display_code


def test_query_gift_cards_by_app(
    app_api_client, gift_card, gift_card_created_by_staff, permission_manage_gift_card
):
    # given
    query = QUERY_GIFT_CARDS
    gift_card_id = graphene.Node.to_global_id("GiftCard", gift_card.pk)
    gift_card_created_by_staff_id = graphene.Node.to_global_id(
        "GiftCard", gift_card_created_by_staff.pk
    )

    # when
    response = app_api_client.post_graphql(
        query, permissions=[permission_manage_gift_card]
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["giftCards"]["edges"]
    assert len(data) == 2
    assert data[0]["node"]["id"] == gift_card_created_by_staff_id
    assert data[0]["node"]["last4CodeChars"] == gift_card_created_by_staff.display_code
    assert data[1]["node"]["id"] == gift_card_id
    assert data[1]["node"]["last4CodeChars"] == gift_card.display_code


def test_query_own_gift_cards(
    user_api_client, gift_card_used, gift_card_created_by_staff
):
    query = """
        query giftCards{
            me {
                giftCards(first: 10) {
                    edges {
                        node {
                            id
                            last4CodeChars
                            code
                        }
                    }
                    totalCount
                }
            }
        }
    """
    gift_card_id = graphene.Node.to_global_id("GiftCard", gift_card_used.pk)
    response = user_api_client.post_graphql(query)
    content = get_graphql_content(response)
    data = content["data"]["me"]["giftCards"]
    assert data["edges"][0]["node"]["id"] == gift_card_id
    assert data["edges"][0]["node"]["last4CodeChars"] == gift_card_used.display_code
    assert data["edges"][0]["node"]["code"] == gift_card_used.code
    assert data["totalCount"] == 1


def test_query_gift_card_summary_by_staff(
    staff_api_client,
    gift_card,
    gift_card_used,
    gift_card_created_by_staff,
    permission_manage_gift_card,
):
    # given
    query = QUERY_GIFT_CARD_SUMMARY
    variables = {"filter": {"currency": "USD"}}
    total_initial_balance = (
        gift_card.initial_balance.amount
        + gift_card_used.initial_balance.amount
        + gift_card_created_by_staff.initial_balance.amount
    )
    total_current_balance = (
        gift_card.current_balance.amount
        + gift_card_used.current_balance.amount
        + gift_card_created_by_staff.current_balance.amount
    )
    average_current_balance = total_current_balance / Decimal("3")

    # when
    response = staff_api_client.post_graphql(
        query, variables, permissions=[permission_manage_gift_card]
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["giftCardSummary"]
    assert data["currency"] == "USD"
    assert data["totalCount"] == 3
    assert data["activeCount"] == 3
    assert data["inactiveCount"] == 0
    assert data["expiredCount"] == 0
    assert data["usedCount"] == 1
    assert data["lowBalanceCount"] == 2
    assert data["taggedCount"] == 3
    assert data["totalInitialBalance"]["amount"] == float(total_initial_balance)
    assert data["totalInitialBalance"]["currency"] == "USD"
    assert data["totalCurrentBalance"]["amount"] == float(total_current_balance)
    assert data["totalCurrentBalance"]["currency"] == "USD"
    assert data["redeemedBalance"]["amount"] == float(
        total_initial_balance - total_current_balance
    )
    assert data["redeemedBalance"]["currency"] == "USD"
    assert data["averageCurrentBalance"]["amount"] == float(average_current_balance)
    assert data["averageCurrentBalance"]["currency"] == "USD"


def test_query_gift_card_summary_by_app(
    app_api_client,
    gift_card,
    gift_card_used,
    permission_manage_gift_card,
):
    # given
    query = QUERY_GIFT_CARD_SUMMARY
    variables = {"filter": {"currency": "USD", "lowBalanceThreshold": "80.00"}}
    total_initial_balance = gift_card.initial_balance.amount + (
        gift_card_used.initial_balance.amount
    )
    total_current_balance = gift_card.current_balance.amount + (
        gift_card_used.current_balance.amount
    )

    # when
    response = app_api_client.post_graphql(
        query, variables, permissions=[permission_manage_gift_card]
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["giftCardSummary"]
    assert data["currency"] == "USD"
    assert data["totalCount"] == 2
    assert data["activeCount"] == 2
    assert data["usedCount"] == 1
    assert data["lowBalanceCount"] == 2
    assert data["totalInitialBalance"]["amount"] == float(total_initial_balance)
    assert data["totalCurrentBalance"]["amount"] == float(total_current_balance)


def test_query_gift_card_summary_filters_by_tag(
    staff_api_client,
    gift_card,
    gift_card_created_by_staff,
    gift_card_used,
    permission_manage_gift_card,
):
    # given
    query = QUERY_GIFT_CARD_SUMMARY
    variables = {"filter": {"currency": "USD", "tag": "test-tag"}}
    total_initial_balance = (
        gift_card.initial_balance.amount
        + gift_card_created_by_staff.initial_balance.amount
    )

    # when
    response = staff_api_client.post_graphql(
        query, variables, permissions=[permission_manage_gift_card]
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["giftCardSummary"]
    assert data["currency"] == "USD"
    assert data["totalCount"] == 2
    assert data["activeCount"] == 2
    assert data["usedCount"] == 0
    assert data["taggedCount"] == 2
    assert data["totalInitialBalance"]["amount"] == float(total_initial_balance)


def test_query_gift_card_summary_counts_inactive_and_expired(
    staff_api_client,
    gift_card,
    customer_user,
    permission_manage_gift_card,
):
    # given
    query = QUERY_GIFT_CARD_SUMMARY
    yesterday = datetime.datetime.now(tz=datetime.UTC).date() - datetime.timedelta(
        days=1
    )
    expired_gift_card = GiftCard.objects.create(
        code="expired_summary",
        created_by=customer_user,
        created_by_email=customer_user.email,
        is_active=False,
        initial_balance=Money(25, "USD"),
        current_balance=Money(5, "USD"),
        expiry_date=yesterday,
    )
    tag = GiftCardTag.objects.create(name="summary-expired")
    expired_gift_card.tags.add(tag)
    variables = {"filter": {"currency": "USD", "lowBalanceThreshold": "5.00"}}

    # when
    response = staff_api_client.post_graphql(
        query, variables, permissions=[permission_manage_gift_card]
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["giftCardSummary"]
    assert data["currency"] == "USD"
    assert data["totalCount"] == 2
    assert data["activeCount"] == 1
    assert data["inactiveCount"] == 1
    assert data["expiredCount"] == 1
    assert data["lowBalanceCount"] == 1


def test_query_gift_card_summary_requires_permission(
    staff_api_client,
    gift_card,
):
    # given
    query = QUERY_GIFT_CARD_SUMMARY
    variables = {"filter": {"currency": gift_card.currency}}

    # when
    response = staff_api_client.post_graphql(query, variables)

    # then
    content = get_graphql_content(response, ignore_errors=True)
    assert len(content["errors"]) == 1
    assert content["data"]["giftCardSummary"] is None
