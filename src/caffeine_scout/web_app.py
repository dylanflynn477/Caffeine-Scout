"""Recruiter-facing Streamlit dashboard for Caffeine Scout."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import streamlit as st

from caffeine_scout.config import AppConfig, load_config
from caffeine_scout.dashboard import (
    DashboardData,
    OfferFilters,
    filter_offers,
    history_chart,
    live_data_requires_action,
    offer_rows,
    retailer_price_chart,
    robbery_distribution,
    score_breakdown_for_offer,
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
        status_label="Live Scan",
        scan_result=result,
        history=tuple(repository.price_history()),
        source_health=source_health_from_scan(result, [source.name for source in sources]),
    )


def _inject_theme() -> None:
    st.markdown(
        """
        <style>
        :root { --scout-yellow: #ffd23f; --scout-green: #52d273; --scout-red: #ff6b5e; }
        .stApp { background: #0a1220; color: #f5f0e8; }
        [data-testid="stHeader"] { background: #0a1220; }
        [data-testid="stSidebar"] { background: #111b2c; }
        [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3, [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] label { color: #dce6f3 !important; }
        .scout-hero {
            padding: 2.4rem 2.6rem; border: 1px solid #26364f; border-radius: 22px;
            background: linear-gradient(125deg, #101c30 0%, #0c1727 60%, #2b2412 100%);
            margin-bottom: 1.35rem;
        }
        .scout-eyebrow { color: var(--scout-yellow); font-weight: 800; letter-spacing: .12em; }
        .scout-hero h1 { color: #fffaf1; font-size: 3.2rem; line-height: 1; margin: .35rem 0; }
        .scout-hero p { color: #bbc7d8; max-width: 770px; font-size: 1.06rem; }
        .scout-pill {
            display: inline-block; margin: .65rem .5rem 0 0; padding: .35rem .7rem;
            border-radius: 999px; background: #17263d; color: #dce6f3; font-size: .82rem;
        }
        .scout-pill.demo { background: #4a3c08; color: #ffe687; }
        .scout-card {
            background: #111b2c; border: 1px solid #26364f; border-radius: 16px;
            padding: 1rem 1.1rem; height: 100%;
        }
        .scout-card h4 { color: #ffd23f; margin: 0 0 .45rem; }
        .scout-muted { color: #9eacc0; }
        div[data-testid="stMetric"] {
            background: #111b2c; border: 1px solid #26364f; padding: .9rem 1rem;
            border-radius: 15px;
        }
        [data-testid="stMetric"] [data-testid="stMetricLabel"] p {
            color: #aebbd0 !important;
        }
        div[data-testid="stMetricValue"] { color: #fffaf1; font-size: 1.75rem; }
        div[data-testid="stDataFrame"] { border: 1px solid #26364f; border-radius: 14px; }
        .stButton > button[kind="primary"] { background: #ffd23f; color: #101520; border: 0; }
        a { color: #ffd23f !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _hero(config: AppConfig, data: DashboardData) -> None:
    result = data.scan_result
    timestamp = result.completed_at.strftime("%b %d, %Y at %I:%M %p UTC")
    status_class = "demo" if data.mode == "demo" else ""
    st.markdown(
        f"""
        <section class="scout-hero">
          <div class="scout-eyebrow">LOCATION-AWARE PRICE INTELLIGENCE</div>
          <h1>Caffeine Scout</h1>
          <p><strong>Find energy-drink deals before your wallet gets mugged.</strong><br>
          Normalized pack pricing, historical context, and one mathematically consistent
          Robbery Index&mdash;built into a resilient retailer pipeline.</p>
          <span class="scout-pill {status_class}">{data.status_label}</span>
          <span class="scout-pill">ZIP {config.location.zip_code}</span>
          <span class="scout-pill">Updated {timestamp}</span>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _sidebar_filters(data: DashboardData) -> OfferFilters:
    offers = data.scan_result.offers
    st.sidebar.subheader("Filter the market")
    brands = st.sidebar.multiselect("Brands", sorted({offer.canonical_brand for offer in offers}))
    retailers = st.sidebar.multiselect("Retailers", sorted({offer.retailer for offer in offers}))
    fulfillment = st.sidebar.multiselect(
        "Fulfillment", sorted({offer.fulfillment_type for offer in offers})
    )
    upper_price = max((float(offer.price_per_can) for offer in offers), default=3.0)
    maximum_price = st.sidebar.slider(
        "Maximum price per can", 0.5, max(3.5, upper_price), max(3.5, upper_price), 0.05
    )
    minimum_score = st.sidebar.slider("Minimum Robbery Index", 0, 100, 0, 5)
    search = st.sidebar.text_input("Search product or flavor")
    sort_label = st.sidebar.selectbox(
        "Sort offers", ("Best score", "Lowest price per can", "Lowest effective price")
    )
    sort_map = {
        "Best score": "score",
        "Lowest price per can": "price_per_can",
        "Lowest effective price": "effective_price",
    }
    return OfferFilters(
        brands=frozenset(brands),
        retailers=frozenset(retailers),
        fulfillment_types=frozenset(fulfillment),
        maximum_price_per_can=Decimal(str(maximum_price)),
        minimum_score=minimum_score,
        search_text=search,
        sort_by=sort_map[sort_label],  # type: ignore[arg-type]
    )


def _summary(config: AppConfig, offers: list[Offer]) -> None:
    summary = summarize_offers(offers, config.alerts)
    best = summary.best_deal
    columns = st.columns(6)
    columns[0].metric("Best score", str(best.robbery_score if best else "--"))
    columns[1].metric(
        "Best / can",
        f"${summary.lowest_price_per_can:.2f}" if summary.lowest_price_per_can else "--",
    )
    columns[2].metric("Offers", summary.offer_count)
    columns[3].metric("Retailers", summary.active_retailers)
    columns[4].metric(
        "Average / can",
        f"${summary.average_price_per_can:.2f}" if summary.average_price_per_can else "--",
    )
    columns[5].metric("Deal alerts", summary.alert_count)


def _offer_table(offers: list[Offer]) -> None:
    st.subheader("Normalized offers")
    st.caption(
        "Every price includes unavoidable shipping and immediate coupons, then normalizes "
        "the pack into a comparable price per can."
    )
    if not offers:
        st.info("No offers match those filters. Widen the price or score range to keep scouting.")
        return
    st.dataframe(
        offer_rows(offers),
        hide_index=True,
        use_container_width=True,
        column_config={
            "Listed": st.column_config.NumberColumn(format="$%.2f"),
            "Effective": st.column_config.NumberColumn(format="$%.2f"),
            "Per can": st.column_config.NumberColumn(format="$%.2f"),
            "Product URL": st.column_config.LinkColumn(display_text="View offer"),
            "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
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
        conditions.append("subscription condition")
    if offer.in_stock is False:
        conditions.append("currently unavailable")
    elif offer.in_stock is None:
        conditions.append("availability unknown")
    return ", ".join(conditions) or "No special conditions"


def _deal_explainer(config: AppConfig, data: DashboardData, offers: list[Offer]) -> None:
    st.subheader("Why this is (or is not) a deal")
    if not offers:
        st.caption("Choose filters that return an offer to inspect its score.")
        return
    selected_index = st.selectbox(
        "Inspect an offer",
        range(len(offers)),
        format_func=lambda index: (
            f"{offers[index].canonical_brand} — "
            f"{offers[index].flavor or offers[index].product_name} "
            f"at {offers[index].retailer}"
        ),
        label_visibility="collapsed",
    )
    offer = offers[selected_index]
    breakdown = score_breakdown_for_offer(
        offer, config.scoring, data.history, now=data.scan_result.completed_at
    )
    st.markdown(
        f"""
        <div class="scout-card">
          <h4>{breakdown.final_score}/100 · {breakdown.label}</h4>
          <div><strong>${offer.price_per_can:.2f} per can</strong> · ${offer.effective_price:.2f}
          effective for {offer.pack_count} · {offer.retailer}</div>
          <p class="scout-muted">{_conditions(offer)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    components = st.columns(5)
    components[0].metric("Absolute value", f"{breakdown.absolute_value_points:.1f}/55")
    components[1].metric("History", f"{breakdown.historical_savings_points:.1f}/25")
    components[2].metric("Advertised", f"{breakdown.advertised_discount_points:.1f}/10")
    components[3].metric("Convenience", f"{breakdown.convenience_points:.1f}/10")
    components[4].metric("Penalties", f"-{breakdown.penalty_points:.1f}")
    penalty_text = ", ".join(breakdown.penalty_reasons) or "None"
    st.caption(
        f"Penalty reasons: {penalty_text}. Confidence: {offer.data_confidence:.0%}. "
        "The displayed breakdown calls the same scoring function used by scans."
    )
    if offer.notes:
        st.caption("Notes: " + " · ".join(offer.notes))


def _charts(data: DashboardData, offers: list[Offer]) -> None:
    st.subheader("Market signals")
    left, right = st.columns((1.1, 1))
    retailer_rows = retailer_price_chart(offers)
    with left:
        st.markdown("**Average price per can by retailer**")
        if retailer_rows:
            st.bar_chart(retailer_rows, x="Retailer", y="Average price per can")
        else:
            st.caption("No retailer data for this filter.")
    with right:
        st.markdown("**Robbery Index distribution**")
        st.bar_chart(robbery_distribution(offers), x="Deal category", y="Offers")

    selected_brand = (
        st.selectbox(
            "Historical brand",
            sorted({point.brand for point in data.history}),
            index=0,
        )
        if data.history
        else None
    )
    st.markdown("**Historical price trend**")
    historical_rows = history_chart(data.history, brand=selected_brand)
    if historical_rows:
        st.line_chart(
            historical_rows,
            x="Observed",
            y="Price per can",
            color="Retailer",
        )
    else:
        st.caption("No historical observations are available yet.")


def _source_health(data: DashboardData) -> None:
    with st.expander("Source health and data provenance", expanded=False):
        for source in data.source_health:
            icon = {"successful": "✅", "failed": "❌", "skipped": "⏸️", "demo": "🧪"}[source.status]
            st.markdown(f"{icon} **{source.name}** — {source.detail}")
        if data.scan_result.errors:
            st.warning(
                "Source failures were isolated: "
                + "; ".join(f"{error.source}: {error.message}" for error in data.scan_result.errors)
            )


def _load_data(config: AppConfig, mode: str) -> DashboardData | None:
    if mode == "Demo Data":
        return build_demo_dashboard_data(config)
    if live_data_requires_action("live", "live_data" in st.session_state):
        st.info(
            "Live retailer access is deliberately opt-in. Review your enabled sources, robots "
            "policy, and credentials, then start a scan when you are ready."
        )
    if st.button("Run live scan", type="primary", use_container_width=True):
        with st.spinner("Checking enabled retailers without bypassing their access controls…"):
            try:
                st.session_state.live_data = _run_live_scan(config)
            except Exception as exc:
                st.error(f"The live scan could not finish: {exc}")
    value = st.session_state.get("live_data")
    return value if isinstance(value, DashboardData) else None


def main() -> None:
    st.set_page_config(
        page_title="Caffeine Scout",
        page_icon="⚡",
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

    st.sidebar.title("⚡ Caffeine Scout")
    mode = st.sidebar.radio("Data mode", ("Demo Data", "Live Scan"), index=0)
    st.sidebar.caption(
        "Demo mode is deterministic and never touches a retailer. Live scans only run after "
        "you click the button."
    )
    data = _load_data(config, mode)
    if data is None:
        st.title("Live market scan")
        st.caption("No retailer request has been made in this session.")
        return

    filters = _sidebar_filters(data)
    offers = filter_offers(data.scan_result.offers, filters)
    _hero(config, data)
    _summary(config, offers)
    st.divider()
    _offer_table(offers)
    st.divider()
    _deal_explainer(config, data, offers)
    st.divider()
    _charts(data, offers)
    _source_health(data)
    st.caption(
        "Portfolio demo data is visibly labeled. Live results depend on public retailer access "
        "and are never guaranteed. Caffeine Scout does not bypass CAPTCHAs or access controls."
    )


if __name__ == "__main__":
    main()
