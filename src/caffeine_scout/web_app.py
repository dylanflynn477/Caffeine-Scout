"""Streamlit analytics interface for Caffeine Scout."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import streamlit as st

from caffeine_scout.config import AppConfig, load_config
from caffeine_scout.dashboard import (
    DashboardData,
    OfferFilters,
    SortKey,
    deal_score_breakdown_for_offer,
    filter_offers,
    history_chart,
    live_data_requires_action,
    offer_rows,
    retailer_price_chart,
    source_health_from_scan,
    summarize_offers,
)
from caffeine_scout.database import Repository
from caffeine_scout.demo import build_demo_dashboard_data
from caffeine_scout.models import Offer
from caffeine_scout.service import build_sources
from caffeine_scout.service import scan as run_scan


def _run_live_scan(config: AppConfig) -> DashboardData:
    repository = Repository(config.database_url)
    sources = build_sources(config)
    result = asyncio.run(run_scan(config, repository, sources=sources))
    return DashboardData(
        mode="live",
        status_label="Live Retailer Scan",
        scan_result=result,
        history=tuple(repository.price_history()),
        source_health=source_health_from_scan(result, [source.name for source in sources]),
    )


def _inject_theme() -> None:
    """Apply a small, maintainable layer of analytical-product styling."""
    st.markdown(
        """
        <style>
        .block-container { max-width: 1380px; padding-top: 1.4rem; padding-bottom: 2rem; }
        [data-testid="stSidebar"] { border-right: 1px solid #d9dedb; }
        h1 { font-size: 2rem !important; letter-spacing: -.025em; margin-bottom: .15rem; }
        h2, h3 { letter-spacing: -.012em; }
        div[data-testid="stMetric"] { border-top: 2px solid #3f6b6d; padding-top: .55rem; }
        div[data-testid="stMetricLabel"] p { color: #596461; font-size: .82rem; }
        div[data-testid="stMetricValue"] { color: #1d2926; font-size: 1.55rem; }
        div[data-testid="stDataFrame"] { border: 1px solid #d9dedb; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _header(data: DashboardData) -> None:
    result = data.scan_result
    st.title("Caffeine Scout")
    st.markdown("Location-aware energy drink price intelligence")
    updated = result.completed_at.strftime("%b %d, %Y at %I:%M %p UTC")
    if data.mode == "demo":
        metadata = (
            f"Data source: deterministic demo · {len(result.offers)} offers · Updated {updated}"
        )
    else:
        metadata = (
            f"Data source: live retailer scan · ZIP {result.zip_code} · "
            f"{len(result.offers)} offers · Updated {updated}"
        )
    st.caption(metadata)


def _sidebar_filters(data: DashboardData) -> OfferFilters:
    offers = data.scan_result.offers
    st.sidebar.subheader("Filters")
    brands = st.sidebar.multiselect("Brands", sorted({offer.canonical_brand for offer in offers}))
    retailers = st.sidebar.multiselect("Retailers", sorted({offer.retailer for offer in offers}))
    fulfillment = st.sidebar.multiselect(
        "Fulfillment", sorted({offer.fulfillment_type for offer in offers})
    )
    upper_price = max((float(offer.price_per_can) for offer in offers), default=3.0)
    maximum_price = st.sidebar.slider(
        "Maximum price / can",
        0.5,
        max(3.0, upper_price),
        max(3.0, upper_price),
        0.05,
    )
    minimum_deal_score = st.sidebar.slider("Minimum Deal Score", 0, 100, 0, 5)
    search = st.sidebar.text_input("Product or flavor")
    sort_label = st.sidebar.selectbox(
        "Sort by",
        ("Highest Deal Score", "Lowest price / can", "Lowest effective price"),
    )
    sort_map: dict[str, SortKey] = {
        "Highest Deal Score": "deal_score",
        "Lowest price / can": "price_per_can",
        "Lowest effective price": "effective_price",
    }
    return OfferFilters(
        brands=frozenset(brands),
        retailers=frozenset(retailers),
        fulfillment_types=frozenset(fulfillment),
        maximum_price_per_can=Decimal(str(maximum_price)),
        minimum_deal_score=minimum_deal_score,
        search_text=search,
        sort_by=sort_map[sort_label],
    )


def _summary(config: AppConfig, offers: list[Offer]) -> None:
    summary = summarize_offers(offers, config.alerts)
    best = summary.best_deal
    columns = st.columns(4)
    columns[0].metric(
        "Best price / can",
        f"${summary.lowest_price_per_can:.2f}" if summary.lowest_price_per_can else "—",
    )
    columns[1].metric("Best Deal Score", str(best.deal_score) if best else "—")
    columns[2].metric("Offers compared", summary.offer_count)
    columns[3].metric("Retailers represented", summary.active_retailers)
    st.caption(f"{summary.alert_count} offers meet the configured alert criteria.")


def _offer_table(offers: list[Offer]) -> None:
    st.subheader("Normalized offers")
    st.caption(
        "Effective price includes unavoidable shipping and immediate coupons. "
        "Price per can is normalized to the required purchase quantity."
    )
    if not offers:
        st.info("No offers match the current filters.")
        return
    st.dataframe(
        offer_rows(offers),
        hide_index=True,
        use_container_width=True,
        height=390,
        column_config={
            "Effective price": st.column_config.NumberColumn(format="$%.2f"),
            "Price / can": st.column_config.NumberColumn(format="$%.2f"),
            "Deal Score": st.column_config.NumberColumn(format="%d"),
            "Product URL": st.column_config.LinkColumn(display_text="Open"),
        },
    )


def _conditions(offer: Offer) -> str:
    conditions: list[str] = []
    if offer.shipping_cost:
        conditions.append(f"${offer.shipping_cost:.2f} unavoidable shipping")
    if offer.coupon_value:
        conditions.append(f"${offer.coupon_value:.2f} immediate coupon")
    if offer.membership_required:
        conditions.append("paid membership required")
    if offer.subscription_required:
        conditions.append("subscription required")
    if offer.in_stock is False:
        conditions.append("unavailable")
    elif offer.in_stock is None:
        conditions.append("availability unknown")
    return "; ".join(conditions) or "No special conditions"


def _deal_score_breakdown(config: AppConfig, data: DashboardData, offers: list[Offer]) -> None:
    st.subheader("Deal Score breakdown")
    if not offers:
        st.caption("Return at least one offer to inspect its score.")
        return
    selected_index = st.selectbox(
        "Offer to inspect",
        range(len(offers)),
        format_func=lambda index: (
            f"{offers[index].canonical_brand} — "
            f"{offers[index].flavor or offers[index].product_name} · "
            f"{offers[index].retailer}"
        ),
    )
    offer = offers[selected_index]
    breakdown = deal_score_breakdown_for_offer(
        offer,
        config.scoring,
        data.history,
        now=data.scan_result.completed_at,
    )
    details, decomposition = st.columns((1.05, 1.4))
    with details:
        st.markdown(
            f"### {breakdown.final_score} / 100 — {breakdown.label}\n"
            f"**\\${offer.price_per_can:.2f} per can** · "
            f"\\${offer.effective_price:.2f} effective price · "
            f"{offer.pack_count} units"
        )
        st.caption(
            f"{offer.retailer} · {_conditions(offer)} · Data confidence {offer.data_confidence:.0%}"
        )
        if offer.notes:
            st.caption("Notes: " + " · ".join(offer.notes))
    with decomposition:
        st.dataframe(
            [
                {
                    "Component": "Absolute price value",
                    "Contribution": f"{breakdown.absolute_value_points:.1f} / 55",
                },
                {
                    "Component": "Historical savings",
                    "Contribution": f"{breakdown.historical_savings_points:.1f} / 25",
                },
                {
                    "Component": "Advertised discount",
                    "Contribution": f"{breakdown.advertised_discount_points:.1f} / 10",
                },
                {
                    "Component": "Convenience",
                    "Contribution": f"{breakdown.convenience_points:.1f} / 10",
                },
                {
                    "Component": "Penalties",
                    "Contribution": (
                        f"-{breakdown.penalty_points:.1f}" if breakdown.penalty_points else "0.0"
                    ),
                },
            ],
            hide_index=True,
            use_container_width=True,
        )
        reasons = ", ".join(breakdown.penalty_reasons) or "None"
        st.caption(f"Penalty reasons: {reasons}")


def _market_analysis(data: DashboardData, offers: list[Offer]) -> None:
    st.subheader("Market analysis")
    history_tab, retailer_tab = st.tabs(("Price history", "Retailer comparison"))
    with history_tab:
        selected_brand = (
            st.selectbox(
                "Brand history",
                sorted({point.brand for point in data.history}),
                index=0,
            )
            if data.history
            else None
        )
        historical_rows = history_chart(data.history, brand=selected_brand)
        if historical_rows:
            st.line_chart(
                historical_rows,
                x="Observed",
                y="Price per can",
                color="Retailer",
            )
        else:
            st.caption("No historical observations are available.")
    with retailer_tab:
        retailer_rows = retailer_price_chart(offers)
        if retailer_rows:
            st.bar_chart(retailer_rows, x="Retailer", y="Average price per can")
        else:
            st.caption("No retailer observations match the current filters.")


def _source_health(data: DashboardData) -> None:
    with st.expander("Source health and provenance", expanded=False):
        st.dataframe(
            [
                {
                    "Source": source.name,
                    "Status": source.status.title(),
                    "Detail": source.detail,
                }
                for source in data.source_health
            ],
            hide_index=True,
            use_container_width=True,
        )
        if data.scan_result.errors:
            st.warning(
                "Source failures were isolated: "
                + "; ".join(f"{error.source}: {error.message}" for error in data.scan_result.errors)
            )


def _load_data(config: AppConfig, mode: str) -> DashboardData | None:
    if mode == "Demo Market":
        return build_demo_dashboard_data(config)
    if live_data_requires_action("live", "live_data" in st.session_state):
        st.info(
            "No live request has been made. Review enabled sources and access policies, "
            "then start the scan when ready."
        )
    if st.button("Run live scan", type="primary", use_container_width=True):
        with st.spinner("Running enabled retailer sources..."):
            try:
                st.session_state.live_data = _run_live_scan(config)
            except Exception as exc:
                st.error(f"The live scan could not finish: {exc}")
    value = st.session_state.get("live_data")
    return value if isinstance(value, DashboardData) else None


def main() -> None:
    st.set_page_config(
        page_title="Caffeine Scout",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_theme()
    try:
        config = load_config()
    except Exception as exc:
        st.error(f"Caffeine Scout could not load its configuration: {exc}")
        st.code("caffeine-scout init-config")
        return

    st.sidebar.title("Caffeine Scout")
    mode = st.sidebar.radio("Data source", ("Demo Market", "Live Scan"), index=0)
    st.sidebar.caption(
        "The deterministic demo never contacts a retailer. Live sources run only after "
        "explicit confirmation."
    )
    data = _load_data(config, mode)
    if data is None:
        st.title("Caffeine Scout")
        st.markdown("Location-aware energy drink price intelligence")
        st.caption("Data source: live retailer scan · Not started")
        return

    filters = _sidebar_filters(data)
    offers = filter_offers(data.scan_result.offers, filters)
    _header(data)
    _summary(config, offers)
    _offer_table(offers)
    _deal_score_breakdown(config, data, offers)
    _market_analysis(data, offers)
    _source_health(data)
    st.caption(
        "Demo records are synthetic and labeled. Live results depend on permitted public "
        "retailer access; Caffeine Scout does not bypass access controls."
    )


if __name__ == "__main__":
    main()
