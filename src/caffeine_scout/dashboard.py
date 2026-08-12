"""Pure dashboard transformations shared by Streamlit and automated tests."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from caffeine_scout.alerts import matching_alerts
from caffeine_scout.config import AlertsConfig, ScoringConfig
from caffeine_scout.models import Offer, PriceHistoryPoint, ScanResult
from caffeine_scout.normalization import offer_fingerprint
from caffeine_scout.scoring import DealScoreBreakdown, explain_deal_score

DataMode = Literal["demo", "live"]
SortKey = Literal["deal_score", "effective_price", "price_per_can"]


@dataclass(frozen=True)
class OfferFilters:
    brands: frozenset[str] = frozenset()
    retailers: frozenset[str] = frozenset()
    fulfillment_types: frozenset[str] = frozenset()
    maximum_price_per_can: Decimal | None = None
    minimum_deal_score: int = 0
    search_text: str = ""
    sort_by: SortKey = "deal_score"


@dataclass(frozen=True)
class SummaryMetrics:
    best_deal: Offer | None
    lowest_price_per_can: Decimal | None
    offer_count: int
    active_retailers: int
    average_price_per_can: Decimal | None
    alert_count: int


@dataclass(frozen=True)
class SourceHealthView:
    name: str
    status: Literal["successful", "failed", "skipped", "demo"]
    detail: str


@dataclass(frozen=True)
class DashboardData:
    mode: DataMode
    status_label: str
    scan_result: ScanResult
    history: tuple[PriceHistoryPoint, ...]
    source_health: tuple[SourceHealthView, ...]


def filter_offers(offers: list[Offer], filters: OfferFilters) -> list[Offer]:
    query = filters.search_text.casefold().strip()
    selected = [
        offer
        for offer in offers
        if (not filters.brands or offer.canonical_brand in filters.brands)
        and (not filters.retailers or offer.retailer in filters.retailers)
        and (not filters.fulfillment_types or offer.fulfillment_type in filters.fulfillment_types)
        and (
            filters.maximum_price_per_can is None
            or offer.price_per_can <= filters.maximum_price_per_can
        )
        and (offer.deal_score or 0) >= filters.minimum_deal_score
        and (
            not query
            or query
            in " ".join(
                value
                for value in (
                    offer.product_name,
                    offer.flavor or "",
                    offer.product_line or "",
                    offer.canonical_brand,
                )
                if value
            ).casefold()
        )
    ]
    if filters.sort_by == "effective_price":
        return sorted(selected, key=lambda offer: (offer.effective_price, -_deal_score(offer)))
    if filters.sort_by == "price_per_can":
        return sorted(selected, key=lambda offer: (offer.price_per_can, -_deal_score(offer)))
    return sorted(selected, key=lambda offer: (-_deal_score(offer), offer.price_per_can))


def summarize_offers(offers: list[Offer], alerts_config: AlertsConfig) -> SummaryMetrics:
    if not offers:
        return SummaryMetrics(
            best_deal=None,
            lowest_price_per_can=None,
            offer_count=0,
            active_retailers=0,
            average_price_per_can=None,
            alert_count=0,
        )
    total = sum((offer.price_per_can for offer in offers), start=Decimal("0"))
    average = (total / len(offers)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return SummaryMetrics(
        best_deal=max(offers, key=lambda offer: (_deal_score(offer), -offer.price_per_can)),
        lowest_price_per_can=min(offer.price_per_can for offer in offers),
        offer_count=len(offers),
        active_retailers=len({offer.retailer for offer in offers}),
        average_price_per_can=average,
        alert_count=len(matching_alerts(offers, alerts_config)),
    )


def offer_rows(offers: list[Offer]) -> list[dict[str, object]]:
    return [
        {
            "Brand": offer.canonical_brand,
            "Product": offer.flavor or offer.product_line or offer.product_name,
            "Retailer": offer.retailer,
            "Pack": _pack_label(offer),
            "Effective price": float(offer.effective_price),
            "Price / can": float(offer.price_per_can),
            "Deal Score": offer.deal_score or 0,
            "Deal band": offer.deal_label or "Unscored",
            "Fulfillment": offer.fulfillment_type.title(),
            "Availability": _availability_label(offer),
            "Conditions": _condition_label(offer),
            "Product URL": offer.url,
        }
        for offer in offers
    ]


def retailer_price_chart(offers: list[Offer]) -> list[dict[str, object]]:
    grouped: dict[str, list[Decimal]] = {}
    for offer in offers:
        grouped.setdefault(offer.retailer, []).append(offer.price_per_can)
    return [
        {
            "Retailer": retailer,
            "Average price per can": float(
                (sum(prices, start=Decimal("0")) / len(prices)).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            ),
        }
        for retailer, prices in sorted(grouped.items())
    ]


def history_chart(
    history: tuple[PriceHistoryPoint, ...],
    *,
    brand: str | None = None,
    fingerprint: str | None = None,
) -> list[dict[str, object]]:
    points = [
        point
        for point in history
        if (brand is None or point.brand == brand)
        and (fingerprint is None or point.fingerprint == fingerprint)
    ]
    return [
        {
            "Observed": point.observed_at,
            "Price per can": float(point.price_per_can),
            "Retailer": point.retailer,
            "Product": point.product_name,
        }
        for point in sorted(points, key=lambda point: point.observed_at)
    ]


def deal_score_distribution(offers: list[Offer]) -> list[dict[str, object]]:
    labels = (
        "Extreme Discount",
        "High Discount",
        "Moderate Discount",
        "Slight Discount",
        "Barely Discounted",
        "Market Price",
    )
    counts = {label: 0 for label in labels}
    for offer in offers:
        counts[offer.deal_label or "Market Price"] += 1
    return [{"Deal category": label, "Offers": counts[label]} for label in labels]


def deal_score_breakdown_for_offer(
    offer: Offer,
    scoring_config: ScoringConfig,
    history: tuple[PriceHistoryPoint, ...],
    *,
    now: datetime,
) -> DealScoreBreakdown:
    fingerprint = offer_fingerprint(offer)
    prior_prices = [
        point.price_per_can
        for point in history
        if point.fingerprint == fingerprint and point.observed_at < offer.collected_at
    ]
    return explain_deal_score(offer, scoring_config, prior_prices, now=now)


def source_health_from_scan(
    result: ScanResult, attempted_sources: list[str]
) -> tuple[SourceHealthView, ...]:
    failures = {error.source: error.message for error in result.errors}
    return tuple(
        SourceHealthView(
            name=name,
            status="failed" if name in failures else "successful",
            detail=failures.get(name, "Completed without a source-level error"),
        )
        for name in attempted_sources
    )


def live_data_requires_action(mode: DataMode, has_live_result: bool) -> bool:
    """Make the no-automatic-live-request contract explicit and testable."""
    return mode == "live" and not has_live_result


def _deal_score(offer: Offer) -> int:
    return offer.deal_score or 0


def _pack_label(offer: Offer) -> str:
    return (
        f"{offer.pack_count} x {offer.can_size_oz:g} oz"
        if offer.can_size_oz is not None
        else f"{offer.pack_count} count"
    )


def _availability_label(offer: Offer) -> str:
    if offer.in_stock is True:
        return "Available"
    if offer.in_stock is False:
        return "Unavailable"
    return "Unknown"


def _condition_label(offer: Offer) -> str:
    conditions: list[str] = []
    if offer.shipping_cost:
        conditions.append(f"${offer.shipping_cost:.2f} shipping")
    if offer.coupon_value:
        conditions.append(f"${offer.coupon_value:.2f} coupon")
    if offer.membership_required:
        conditions.append("Membership required")
    if offer.subscription_required:
        conditions.append("Subscription required")
    return "; ".join(conditions) or "None"
