from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from conftest import make_offer

from caffeine_scout.config import AppConfig
from caffeine_scout.dashboard import (
    OfferFilters,
    deal_score_breakdown_for_offer,
    deal_score_distribution,
    filter_offers,
    history_chart,
    live_data_requires_action,
    offer_rows,
    retailer_price_chart,
    source_health_from_scan,
    summarize_offers,
)
from caffeine_scout.demo import DEMO_NOW, build_demo_dashboard_data
from caffeine_scout.models import ScanResult, SourceError


def test_demo_data_uses_real_models_scoring_and_persistence(config: AppConfig) -> None:
    data = build_demo_dashboard_data(config)
    offers = data.scan_result.offers
    assert data.mode == "demo"
    assert data.status_label == "Demo Market"
    assert {offer.canonical_brand for offer in offers} == {
        "Alani Nu",
        "Ghost",
        "C4",
        "Monster",
    }
    assert len({offer.retailer for offer in offers}) >= 4
    assert len(data.history) >= 16
    assert all(offer.deal_score is not None for offer in offers)
    assert any(offer.shipping_cost > 0 for offer in offers)
    assert any(offer.membership_required for offer in offers)
    assert any(offer.subscription_required for offer in offers)
    assert any(offer.promotion_required_quantity for offer in offers)
    assert any(offer.in_stock is False for offer in offers)


def test_filter_sort_search_and_rows(config: AppConfig) -> None:
    offers = build_demo_dashboard_data(config).scan_result.offers
    filtered = filter_offers(
        offers,
        OfferFilters(
            brands=frozenset({"Monster"}),
            fulfillment_types=frozenset({"pickup"}),
            maximum_price_per_can=Decimal("2.50"),
            search_text="zero ultra",
            sort_by="price_per_can",
        ),
    )
    assert len(filtered) == 1
    assert filtered[0].promotion_required_quantity == 5
    assert offer_rows(filtered)[0]["Brand"] == "Monster"


def test_score_explanation_matches_final_score(config: AppConfig) -> None:
    data = build_demo_dashboard_data(config)
    offer = data.scan_result.offers[0]
    breakdown = deal_score_breakdown_for_offer(
        offer,
        config.scoring,
        data.history,
        now=DEMO_NOW,
    )
    assert breakdown.final_score == offer.deal_score
    assert breakdown.label == offer.deal_label
    assert breakdown.raw_score == (
        breakdown.absolute_value_points
        + breakdown.historical_savings_points
        + breakdown.advertised_discount_points
        + breakdown.convenience_points
        - breakdown.penalty_points
    )


def test_chart_preparation_is_labeled_and_historical(config: AppConfig) -> None:
    data = build_demo_dashboard_data(config)
    retailer_rows = retailer_price_chart(data.scan_result.offers)
    distribution = deal_score_distribution(data.scan_result.offers)
    c4_history = history_chart(data.history, brand="C4")
    assert retailer_rows and set(retailer_rows[0]) == {
        "Retailer",
        "Average price per can",
    }
    assert sum(int(row["Offers"]) for row in distribution) == len(data.scan_result.offers)
    assert len(c4_history) >= 5
    assert all(row["Price per can"] > 0 for row in c4_history)


def test_empty_dashboard_transformations(config: AppConfig) -> None:
    summary = summarize_offers([], config.alerts)
    assert summary.offer_count == 0
    assert summary.best_deal is None
    assert offer_rows([]) == []
    assert retailer_price_chart([]) == []
    assert history_chart(tuple()) == []
    assert sum(int(row["Offers"]) for row in deal_score_distribution([])) == 0


def test_partial_source_failure_is_compact() -> None:
    now = datetime.now(UTC)
    result = ScanResult(
        scan_id=1,
        zip_code="10001",
        started_at=now,
        completed_at=now,
        sources_attempted=2,
        successful_sources=1,
        offers=[make_offer()],
        errors=[SourceError(source="cvs", error_type="HTTPError", message="403 refused")],
    )
    health = source_health_from_scan(result, ["target", "cvs"])
    assert [(row.name, row.status) for row in health] == [
        ("target", "successful"),
        ("cvs", "failed"),
    ]
    assert "403" in health[1].detail


def test_demo_and_live_modes_are_separated() -> None:
    assert live_data_requires_action("demo", has_live_result=False) is False
    assert live_data_requires_action("live", has_live_result=False) is True
    assert live_data_requires_action("live", has_live_result=True) is False
