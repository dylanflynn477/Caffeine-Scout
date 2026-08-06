<p align="center">
  <img src="assets/social-preview.png" alt="Caffeine Scout — open-source energy-drink price intelligence" width="100%">
</p>

<h1 align="center">Caffeine Scout</h1>

<p align="center"><strong>Find energy-drink deals before your wallet gets mugged.</strong></p>

<p align="center">
  <a href="https://github.com/dylanflynn477/Caffeine-Scout/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/dylanflynn477/Caffeine-Scout/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white">
  <img alt="Ruff" src="https://img.shields.io/badge/lint-Ruff-261230?logo=ruff&logoColor=white">
  <img alt="mypy strict" src="https://img.shields.io/badge/types-mypy%20strict-2A6DB2">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-green"></a>
</p>

> **Live demo:** not deployed yet. The default local dashboard is a deterministic,
> no-network demo and takes about a minute to launch. See [Deploy](#deploy) to publish
> your own copy.

Caffeine Scout is a Python price-intelligence product for energy drinks. It turns
messy retailer listings—single cans, 12-packs, shipping, coupons, memberships, and
multi-buy promotions—into comparable prices per can, keeps historical snapshots, and
explains every deal with a deterministic 0–100 **Robbery Index**.

The initial market is ZIP `19103` and the initial brands are Alani Nu, Ghost, C4, and
Monster. Both are configuration, not hard-coded product assumptions.

## 30-second tour

```bash
python -m pip install -e .
caffeine-scout dashboard
```

The browser opens in **Demo Data** mode. No retailer request happens on startup. You can
filter nine normalized offers across six clearly labeled demo retailers, inspect the
exact score components, and explore four weeks of history. Live access is a separate,
explicit button.

<p align="center">
  <img src="assets/dashboard.png" alt="Caffeine Scout Streamlit dashboard in deterministic demo mode" width="100%">
</p>

### Why this is technically interesting

- **One domain model, two interfaces.** The Rich CLI and Streamlit dashboard use the
  same Pydantic offers, Decimal price math, SQLAlchemy history, and scoring function.
- **Comparable prices from inconsistent products.** Shared normalization extracts brand,
  flavor, pack count, can size, caffeine, coupons, shipping, and promotion quantity.
- **Failure is data, not a crash.** Async adapters run concurrently and report isolated
  source errors while healthy sources finish.
- **A score you can audit.** The dashboard shows absolute value, historical savings,
  advertised discount, convenience, and every applied penalty.
- **A useful demo with zero setup risk.** The portfolio dataset passes through the real
  normalization, scoring, deduplication, and persistence pipeline without using a
  network connection.
- **Ethical access by design.** Robots decisions, conservative pacing, refusal detection,
  caching, and hard stops for CAPTCHAs/authentication live below the adapters.

## Why I built it

I wanted to turn a mundane purchase decision into a small but credible data product.
Retailer prices look comparable until one listing is a single can, another requires five
items, another hides shipping, and a fourth only applies to subscribers. That made the
problem a good test of domain modeling, fault-tolerant ingestion, honest data provenance,
and product design—not just web parsing.

The deliberately silly name “Robbery Index” is the interface; the implementation stays
serious. Currency uses `Decimal`, malformed offers are quarantined, historical points are
time-windowed, and the score is deterministic and bounded.

## Product highlights

| Capability | What it demonstrates |
|---|---|
| Location-aware scanning | Configurable ZIP, distance, fulfillment, and store metadata |
| Pack normalization | Robust extraction of cases, single cans, sizes, and multi-buy quantity |
| Effective price | Listed price + unavoidable shipping − immediate coupon |
| Robbery Index | Absolute, historical, discount, convenience, and penalty components |
| Price history | Products, retailers, stores, snapshots, scan runs, and source errors in SQLite |
| Resilient ingestion | Concurrent adapters with per-source failure boundaries |
| Multiple outputs | Rich terminal, Streamlit dashboard, JSON, and CSV |
| Safe defaults | Offline demo first; live sources disabled or explicitly activated |

The CLI remains a first-class interface:

<p align="center">
  <img src="assets/cli-demo.svg" alt="Caffeine Scout Rich terminal output from deterministic demo data" width="100%">
</p>

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="Caffeine Scout architecture diagram" width="100%">
</p>

Retailer modules may only translate permitted public data into `RawOffer` values. Shared
application code owns normalization, validation, deduplication, price math, history,
scoring, alerts, and persistence. This keeps retailer quirks from leaking into the core.

```mermaid
flowchart LR
    A["RetailerSource adapters"] --> B["Concurrent scan service"]
    B --> C["RawOffer validation boundary"]
    C --> D["Normalize + filter + dedupe"]
    D --> E["Historical median"]
    E --> F["Robbery Index"]
    F --> G["SQLAlchemy / SQLite"]
    F --> H["Rich CLI"]
    G --> I["Streamlit dashboard"]
    B -. isolated failure .-> J["Source errors"]
```

Read the [architecture deep dive](docs/architecture.md) for module ownership, data flow,
database tables, and the adapter contract.

## Quick start

Python 3.12 or newer is required.

### With uv

```bash
uv venv
uv pip install -e ".[dev]"
uv run playwright install chromium
uv run caffeine-scout dashboard
```

### With pip

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m playwright install chromium
caffeine-scout dashboard
```

Playwright is only used when an enabled, permitted public page genuinely requires
JavaScript. The demo, MockSource, static fixture tests, and ordinary JSON-LD parsing do
not require a browser.

### CLI examples

```bash
caffeine-scout scan
caffeine-scout scan --brand "Alani Nu"
caffeine-scout scan --online-only
caffeine-scout scan --pickup-only
caffeine-scout scan --minimum-score 80
caffeine-scout scan --format json
caffeine-scout scan --format csv
caffeine-scout history --brand Ghost
caffeine-scout sources
caffeine-scout diagnose-source target
caffeine-scout init-config
```

## Configuration

The checked-in [`config.example.yaml`](config.example.yaml) targets ZIP `19103`, enables
the offline mock, and provides conservative samples for public retailer adapters.

```bash
caffeine-scout init-config
caffeine-scout scan --config config.yaml
caffeine-scout dashboard --config config.yaml
```

Every stateful command accepts `--config`. `CAFFEINE_SCOUT_CONFIG` is also supported.
Secrets belong in environment variables or a local `.env`; see [`.env.example`](.env.example).
Amazon credentials are optional and demo mode needs none.

## How the Robbery Index works

The score is clamped to `0..100` and maps to six labels from Market Price through
Extreme Discount.

| Component | Maximum | Rule |
|---|---:|---|
| Absolute price value | 55 | Linear map from configured ordinary to incredible price per can |
| Historical savings | 25 | Savings versus the recent median after enough prior samples exist |
| Advertised discount | 10 | Genuine advertised percentage, independently capped |
| Convenience | 10 | Fulfillment convenience and confirmed availability |
| Penalties | subtractive | Shipping, membership, subscription, uncertainty, confidence, staleness |

The explainer in the dashboard calls the same `explain_robbery_score` function as a scan;
there is no second “presentation formula.” Multi-buy offers retain their required
quantity, and subscription or membership discounts are never silently treated as cash.

## Data sources and honest limitations

| Source | Default | Current claim |
|---|---|---|
| Portfolio demo / MockSource | Enabled | Deterministic and fully offline |
| Target | Enabled in example | Public Monster retrieval was verified July 22, 2026; access is transient |
| CVS | Enabled in example | Refused the verified run with HTTP 403; the adapter stopped |
| ACME | Disabled | Experimental; no successful live-price claim |
| Exact JSON-LD pages | URLs disabled | Parser is fixture-tested; each retailer page must be evaluated before enabling |
| GNC / Vitamin Shoppe / GIANT links | Disabled | Discovery/configuration samples, not claims of current automated access |
| Amazon | Disabled | Official API skeleton only; credentials and implementation work remain |

The dated [live retrieval evidence](LIVE_SCAN_EVIDENCE.md) records what actually worked,
what failed, collection conditions, and the best observed price. Retailer markup,
robots rules, availability, and terms can change at any time. Recheck an offer before
purchasing.

## Ethics and retailer terms

Caffeine Scout does not bypass CAPTCHAs, authentication, paywalls, rate limits, robots
restrictions, or anti-bot controls. It does not automate retailer logins, rotate proxies,
replay private endpoints, inspect session secrets, or scrape authenticated Amazon pages.

The crawler makes bounded, paced public requests; caches successful pages; stops on
explicit refusals; and records the reason. Users remain responsible for checking retailer
terms and disabling an adapter when automated access is not permitted. See the
[data-source and ethics notes](docs/data-sources.md).

## Testing and quality

The suite currently contains **82 offline tests** covering normalization, Decimal price
math, promotions, deduplication, scoring boundaries, persistence, parser fixtures,
partial failures, dashboard transforms, empty states, exports, and demo/live separation.

```bash
ruff format --check .
ruff check .
mypy src
pytest
```

CI runs the same gates on Python 3.12. Strict mypy is enabled for the package and
Dependabot watches Python and GitHub Actions dependencies.

## Deploy

The safest public portfolio deployment is the deterministic demo; live scans remain
opt-in inside the app.

### Streamlit Community Cloud

1. Fork the repository and choose `streamlit_app.py` as the entry point.
2. Deploy from the branch you want to showcase.
3. Add environment values in the platform's secret manager only if needed.
4. Leave live retailer sources disabled unless you have reviewed access and terms.

The root `requirements.txt`, `streamlit_app.py`, and `.streamlit/config.toml` are ready
for that flow.

### Docker

```bash
docker build -t caffeine-scout .
docker run --rm -p 8501:8501 caffeine-scout
```

The container intentionally targets the demo dashboard and does not install a Playwright
browser. See [deployment notes](docs/deployment.md) for live-adapter considerations.

## Add a retailer adapter

1. Copy `src/caffeine_scout/sources/template.py`.
2. Implement `RetailerSource.search(SearchRequest) -> list[RawOffer]`.
3. Keep retailer selectors, rate limits, public access, and error translation isolated.
4. Register typed configuration and the adapter in `build_sources`.
5. Add saved HTML/JSON fixtures—tests must never contact a live retailer.
6. Document price, stock, coupon, membership, and failure semantics.

Adapters do not calculate final prices or scores. Shared normalization is what makes
their offers comparable. Full contribution guidance is in [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap

- Publish the deterministic dashboard and add its real URL above.
- Add an adapter capability matrix and per-source observability counters.
- Implement approved notification sinks for Discord, Slack, and email.
- Add product-level trend selection and export from the dashboard.
- Complete Amazon's official catalog integration after API access is available.
- Expand verified, permitted local-retailer coverage around Philadelphia.

## Case study: what I learned

The hardest part was not parsing a price; it was deciding what that price meant. A cheap
single can is not a cheap case, “free shipping” is not universal, and a subscriber price
is not available to everyone. I learned to push those decisions into explicit models and
shared invariants instead of scattering assumptions across scrapers.

I also learned that credibility improves when failure is visible. The app separates
demo, live, skipped, refused, and unsupported states; preserves raw source boundaries;
and records dated evidence rather than claiming a retailer “works.” The result feels more
like a small production data product than a scraping script—and that was the goal.

## License

[MIT](LICENSE) © 2026 Dylan Flynn.
