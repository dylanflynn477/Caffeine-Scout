"""Deterministic Deal Score scoring."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from statistics import median

from caffeine_scout.config import ScoringConfig
from caffeine_scout.models import Offer


@dataclass(frozen=True)
class DealScoreBreakdown:
    """Explainable components produced by the single canonical scoring formula."""

    absolute_value_points: Decimal
    historical_savings_points: Decimal
    advertised_discount_points: Decimal
    convenience_points: Decimal
    penalty_points: Decimal
    penalty_reasons: tuple[str, ...]
    raw_score: Decimal
    final_score: int
    label: str


def deal_label(score: int) -> str:
    if score >= 95:
        return "Extreme Discount"
    if score >= 85:
        return "High Discount"
    if score >= 70:
        return "Moderate Discount"
    if score >= 55:
        return "Slight Discount"
    if score >= 35:
        return "Barely Discounted"
    return "Market Price"


def historical_median(prices: list[Decimal]) -> Decimal | None:
    return Decimal(str(median(prices))) if prices else None


def explain_deal_score(
    offer: Offer,
    config: ScoringConfig,
    historical_prices: list[Decimal] | None = None,
    *,
    now: datetime | None = None,
) -> DealScoreBreakdown:
    incredible = config.incredible_price_per_can
    ordinary = config.ordinary_price_per_can
    absolute_ratio = (ordinary - offer.price_per_can) / (ordinary - incredible)
    absolute_points = 55 * max(Decimal("0"), min(Decimal("1"), absolute_ratio))

    history_points = Decimal("0")
    prices = historical_prices or []
    if len(prices) >= config.minimum_history_samples:
        baseline = historical_median(prices)
        if baseline and baseline > 0 and offer.price_per_can < baseline:
            savings_ratio = (baseline - offer.price_per_can) / baseline
            history_points = Decimal("25") * min(Decimal("1"), savings_ratio / Decimal("0.5"))

    advertised_discount = Decimal(str(offer.advertised_discount_percent or 0))
    discount_ratio = min(
        Decimal("1"),
        advertised_discount / config.advertised_discount_full_credit_percent,
    )
    discount_points = Decimal("10") * max(Decimal("0"), discount_ratio)
    convenience_points = Decimal("0")
    if offer.shipping_cost == 0:
        convenience_points += Decimal("5")
    if offer.in_stock is True:
        convenience_points += Decimal("5")

    penalties = Decimal("0")
    penalty_reasons: list[str] = []
    if offer.shipping_cost > 0:
        penalties += Decimal("5")
        penalty_reasons.append("Unavoidable shipping")
    if offer.membership_required:
        penalties += Decimal("5")
        penalty_reasons.append("Paid membership required")
    if offer.subscription_required:
        penalties += Decimal("5")
        penalty_reasons.append("Subscription required")
    if offer.data_confidence < 0.8:
        penalties += Decimal("5")
        penalty_reasons.append("Low-confidence source data")
    current_time = now or datetime.now(UTC)
    collected = offer.collected_at
    if collected.tzinfo is None:
        collected = collected.replace(tzinfo=UTC)
    if current_time - collected > timedelta(hours=24):
        penalties += Decimal("5")
        penalty_reasons.append("Data older than 24 hours")

    raw_score = absolute_points + history_points + discount_points + convenience_points - penalties
    score = max(0, min(100, int(raw_score.quantize(Decimal("1")))))
    return DealScoreBreakdown(
        absolute_value_points=absolute_points,
        historical_savings_points=history_points,
        advertised_discount_points=discount_points,
        convenience_points=convenience_points,
        penalty_points=penalties,
        penalty_reasons=tuple(penalty_reasons),
        raw_score=raw_score,
        final_score=score,
        label=deal_label(score),
    )


def calculate_deal_score(
    offer: Offer,
    config: ScoringConfig,
    historical_prices: list[Decimal] | None = None,
    *,
    now: datetime | None = None,
) -> tuple[int, str]:
    breakdown = explain_deal_score(
        offer,
        config,
        historical_prices,
        now=now,
    )
    return breakdown.final_score, breakdown.label
