"""Deterministic, clearly labeled portfolio data built through the real engine."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from caffeine_scout.config import AppConfig
from caffeine_scout.dashboard import DashboardData, SourceHealthView
from caffeine_scout.database import Repository
from caffeine_scout.models import Offer, RawOffer, RetailerSource, SearchRequest
from caffeine_scout.normalization import normalize_offer, offer_fingerprint
from caffeine_scout.scoring import calculate_deal_score
from caffeine_scout.service import scan

DEMO_NOW = datetime(2026, 8, 1, 16, 0, tzinfo=UTC)


class PortfolioDemoSource(RetailerSource):
    """Offline source used only for the recruiter-facing deterministic demo."""

    name = "portfolio-demo"

    def __init__(self, offers: list[RawOffer]) -> None:
        self._offers = offers

    async def search(self, request: SearchRequest) -> list[RawOffer]:
        requested = {brand.casefold() for brand in request.brands}
        offers = [
            offer
            for offer in self._offers
            if not requested or (offer.canonical_brand or "").casefold() in requested
        ]
        if request.online_only:
            offers = [offer for offer in offers if offer.fulfillment_type == "online"]
        if request.pickup_only:
            offers = [offer for offer in offers if offer.fulfillment_type == "pickup"]
        return offers


def build_demo_dashboard_data(config: AppConfig) -> DashboardData:
    """Create an in-memory historical dataset without touching retailer websites."""
    demo_config = config.model_copy(update={"database_url": "sqlite:///:memory:"})
    repository = Repository(demo_config.database_url)
    _seed_historical_observations(demo_config, repository)
    result = asyncio.run(
        scan(
            demo_config,
            repository,
            sources=[PortfolioDemoSource(_current_demo_offers())],
            now=DEMO_NOW,
        )
    )
    retailers = sorted({offer.retailer for offer in result.offers})
    source_health = (
        *(
            SourceHealthView(
                name=retailer,
                status="demo",
                detail="Deterministic portfolio fixture; no retailer request was made",
            )
            for retailer in retailers
        ),
        SourceHealthView(
            name="Live retailer adapters",
            status="skipped",
            detail="Live access is opt-in and never runs when the dashboard opens",
        ),
    )
    return DashboardData(
        mode="demo",
        status_label="Demo Market",
        scan_result=result,
        history=tuple(repository.price_history()),
        source_health=source_health,
    )


def _seed_historical_observations(config: AppConfig, repository: Repository) -> None:
    price_series = (
        (28, ("21.99", "25.99", "22.99", "29.49")),
        (21, ("20.99", "24.49", "21.49", "28.49")),
        (14, ("20.49", "22.99", "19.99", "27.49")),
        (7, ("19.99", "21.99", "18.49", "26.49")),
    )
    for days_ago, prices in price_series:
        observed_at = DEMO_NOW - timedelta(days=days_ago)
        scan_id = repository.start_scan(config.location.zip_code, 1, observed_at)
        scored: list[Offer] = []
        for raw in _historical_raw_offers(observed_at, prices):
            offer = normalize_offer(raw, config)
            history = repository.historical_prices(
                offer_fingerprint(offer),
                config.scoring.history_window_days,
                now=observed_at,
            )
            score, label = calculate_deal_score(
                offer,
                config.scoring,
                history,
                now=observed_at,
            )
            scored.append(offer.model_copy(update={"deal_score": score, "deal_label": label}))
        repository.record_offers(scan_id, scored)
        repository.finish_scan(scan_id, observed_at, 1, len(scored))


def _historical_raw_offers(
    observed_at: datetime, prices: tuple[str, str, str, str]
) -> list[RawOffer]:
    alani, ghost, c4, monster = prices
    return [
        _raw_case(
            "hist-alani",
            "Target (Demo)",
            "Alani Nu Energy Drink Cherry Slush, 12 fl oz Cans, Pack of 12",
            "Alani Nu",
            "Cherry Slush",
            alani,
            12,
            12,
            observed_at,
        ),
        _raw_case(
            "hist-ghost",
            "GNC (Demo)",
            "GHOST Energy Zero Sugar, Sour Patch Kids Redberry, 16oz (12 Pack)",
            "Ghost",
            "Sour Patch Kids Redberry",
            ghost,
            12,
            16,
            observed_at,
        ),
        _raw_case(
            "hist-c4",
            "The Vitamin Shoppe (Demo)",
            "C4 Performance Energy Drink Variety Pack, 12 Count",
            "C4",
            "Variety Pack",
            c4,
            12,
            12,
            observed_at,
        ),
        _raw_case(
            "hist-monster",
            "Neighborhood Market (Demo)",
            "Monster Energy Original - 12pk/16 fl oz Cans",
            "Monster",
            "Original",
            monster,
            12,
            16,
            observed_at,
        ),
    ]


def _current_demo_offers() -> list[RawOffer]:
    return [
        _raw_case(
            "current-alani",
            "Target (Demo)",
            "Alani Nu Energy Drink Cherry Slush, 12 fl oz Cans, Pack of 12",
            "Alani Nu",
            "Cherry Slush",
            "18.49",
            12,
            12,
            DEMO_NOW,
            coupon="2.00",
            advertised_discount=15,
            fulfillment="pickup",
            in_stock=True,
            notes=["$2 instant demo coupon applied"],
        ),
        _raw_case(
            "current-ghost",
            "GNC (Demo)",
            "GHOST Energy Zero Sugar, Sour Patch Kids Redberry, 16oz (12 Pack)",
            "Ghost",
            "Sour Patch Kids Redberry",
            "19.49",
            12,
            16,
            DEMO_NOW,
            advertised_discount=18,
            fulfillment="pickup",
            in_stock=True,
        ),
        _raw_case(
            "current-c4",
            "The Vitamin Shoppe (Demo)",
            "C4 Performance Energy Drink Variety Pack, 12 Count",
            "C4",
            "Variety Pack",
            "13.99",
            12,
            12,
            DEMO_NOW,
            advertised_discount=35,
            fulfillment="pickup",
            in_stock=True,
            notes=["Portfolio demo clearance price"],
        ),
        _raw_case(
            "current-monster",
            "Neighborhood Market (Demo)",
            "Monster Energy Original - 12pk/16 fl oz Cans",
            "Monster",
            "Original",
            "24.99",
            12,
            16,
            DEMO_NOW,
            fulfillment="delivery",
            in_stock=True,
        ),
        _raw_case(
            "shipping-alani",
            "Energy Direct (Demo)",
            "Alani Nu Energy Drink Cosmic Stardust, 12 fl oz Cans, Pack of 12",
            "Alani Nu",
            "Cosmic Stardust",
            "20.99",
            12,
            12,
            DEMO_NOW,
            shipping="5.99",
            fulfillment="online",
            in_stock=True,
            notes=["Unavoidable shipping included in effective price"],
        ),
        _raw_case(
            "member-ghost",
            "Warehouse Club (Demo)",
            "GHOST Energy Orange Cream, 16 oz Cans, Pack of 12",
            "Ghost",
            "Orange Cream",
            "18.50",
            12,
            16,
            DEMO_NOW,
            fulfillment="pickup",
            in_stock=True,
            membership=True,
            notes=["Paid club membership required"],
        ),
        _raw_case(
            "subscription-c4",
            "GNC (Demo)",
            "C4 Smart Energy Peach Mango, 12 oz Cans, Pack of 12",
            "C4",
            "Peach Mango",
            "21.99",
            12,
            12,
            DEMO_NOW,
            fulfillment="online",
            in_stock=True,
            subscription=True,
            notes=["Subscription condition shown; no subscription discount applied"],
        ),
        RawOffer(
            source="portfolio-demo",
            retailer="Target (Demo)",
            source_product_id="multibuy-monster",
            product_name="Monster Energy Zero Ultra, 12 oz single can",
            canonical_brand="Monster",
            flavor="Zero Ultra",
            pack_count=1,
            can_size_oz=12,
            listed_price=Decimal("2.69"),
            promotion_text="Buy 5 for $12",
            promotion_required_quantity=5,
            promotion_total=Decimal("12.00"),
            promotional_unit_price=Decimal("2.40"),
            fulfillment_type="pickup",
            in_stock=True,
            url="https://example.com/demo/monster-zero-ultra-multibuy",
            collected_at=DEMO_NOW,
            data_confidence=0.96,
            notes=["Simulated multi-buy; requires purchasing five cans"],
        ),
        _raw_case(
            "unavailable-alani",
            "Neighborhood Market (Demo)",
            "Alani Nu Energy Drink Hawaiian Shaved Ice, 12 oz single can",
            "Alani Nu",
            "Hawaiian Shaved Ice",
            "2.79",
            1,
            12,
            DEMO_NOW,
            fulfillment="pickup",
            in_stock=False,
            notes=["Simulated item is currently unavailable"],
        ),
        _raw_case(
            "uncertain-monster",
            "Energy Direct (Demo)",
            "Monster Ultra Strawberry Dreams, 16 oz Cans, 12 Pack",
            "Monster",
            "Ultra Strawberry Dreams",
            "23.99",
            12,
            16,
            DEMO_NOW,
            fulfillment="online",
            in_stock=None,
            confidence=0.65,
            notes=["Availability was not explicit in the simulated source"],
        ),
    ]


def _raw_case(
    product_id: str,
    retailer: str,
    product_name: str,
    brand: str,
    flavor: str,
    price: str,
    pack_count: int,
    can_size_oz: float,
    collected_at: datetime,
    *,
    coupon: str = "0",
    shipping: str = "0",
    advertised_discount: float | None = None,
    fulfillment: str = "online",
    in_stock: bool | None = True,
    membership: bool = False,
    subscription: bool = False,
    confidence: float = 0.98,
    notes: list[str] | None = None,
) -> RawOffer:
    return RawOffer.model_validate(
        {
            "source": "portfolio-demo",
            "retailer": retailer,
            "source_product_id": product_id,
            "product_name": product_name,
            "canonical_brand": brand,
            "flavor": flavor,
            "pack_count": pack_count,
            "can_size_oz": can_size_oz,
            "listed_price": Decimal(price),
            "coupon_value": Decimal(coupon),
            "shipping_cost": Decimal(shipping),
            "advertised_discount_percent": advertised_discount,
            "fulfillment_type": fulfillment,
            "in_stock": in_stock,
            "membership_required": membership,
            "subscription_required": subscription,
            "url": f"https://example.com/demo/{product_id}",
            "collected_at": collected_at,
            "data_confidence": confidence,
            "notes": notes or [],
        }
    )
