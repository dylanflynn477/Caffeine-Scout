# Caffeine Scout

**Location-aware price intelligence for energy drinks.**

Caffeine Scout normalizes inconsistent retailer offers into comparable unit economics,
tracks historical pricing, and ranks offers using an explainable 0–100 Deal Score. It
provides the same validated business logic through a Rich command-line interface and a
Streamlit analytics application.

<p>
  <a href="https://github.com/dylanflynn477/Caffeine-Scout/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/dylanflynn477/Caffeine-Scout/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white">
  <img alt="Ruff" src="https://img.shields.io/badge/lint-Ruff-261230?logo=ruff&logoColor=white">
  <img alt="mypy strict" src="https://img.shields.io/badge/types-mypy%20strict-2A6DB2">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-green"></a>
</p>

<p align="center">
  <img src="assets/dashboard.png" alt="Caffeine Scout analytics dashboard using deterministic demo data" width="100%">
</p>

## Technical highlights

- **Typed domain modeling.** Pydantic models define the boundary between source-native
  `RawOffer` data and validated, normalized `Offer` records.
- **Comparable unit economics.** Decimal-based calculations account for pack quantity,
  immediate coupons, unavoidable shipping, and required multi-buy quantities.
- **Fault-isolated ingestion.** Async retailer adapters run concurrently; one source
  failure is recorded without cancelling healthy sources.
- **Explainable ranking.** A deterministic Deal Score combines absolute price,
  historical savings, advertised discount, convenience, and explicit penalties.
- **Historical persistence.** SQLAlchemy and SQLite store products, retailers, stores,
  price snapshots, scan runs, and source errors.
- **Shared application core.** The CLI, JSON/CSV exports, alerts, and Streamlit interface
  all use the same normalization, scoring, and persistence services.

## The problem

Retailer listings are rarely directly comparable. One price may represent a single can,
another a 12-pack, and another a promotion that requires buying five units. Shipping,
checkout coupons, memberships, subscriptions, product size, and availability further
change the economics.

Caffeine Scout converts those conditions into a consistent effective price and price per
can. It rejects powders, supplements, packets, and malformed records; fingerprints
equivalent products for deduplication; and retains conditions that should inform a buying
decision without treating them as universal discounts.

```text
effective price = listed price + unavoidable shipping - immediate coupon
price per can   = effective price / required purchase quantity
```

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="Caffeine Scout data pipeline architecture" width="100%">
</p>

```mermaid
flowchart LR
    A["RetailerSource adapters"] --> B["Concurrent scan service"]
    B --> C["RawOffer validation boundary"]
    C --> D["Normalize, filter, deduplicate"]
    D --> E["Historical price lookup"]
    E --> F["Explainable Deal Score"]
    F --> G["SQLAlchemy / SQLite"]
    F --> H["Rich CLI"]
    G --> I["Streamlit analytics"]
    B -. isolated failure .-> J["Source errors"]
```

Retailer-specific modules own retrieval and translation into `RawOffer`. Shared code owns
filtering, product parsing, currency math, validation, deduplication, history, scoring,
alerts, and persistence. This separation keeps retailer quirks outside the domain model
and makes every output internally consistent.

See [Architecture](docs/architecture.md) for module ownership, persistence, and adapter
contracts.

## Quick start

Python 3.12 or newer is required.

### uv

```bash
uv venv
uv pip install -e ".[dev]"
uv run playwright install chromium
uv run caffeine-scout dashboard
```

### pip

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m playwright install chromium
caffeine-scout dashboard
```

Playwright is only needed by enabled sources that require a permitted JavaScript-rendered
page. The deterministic demo, MockSource, static parsers, and all automated tests run
without live retailer access.

Common CLI operations:

```bash
caffeine-scout scan
caffeine-scout scan --brand "Alani Nu"
caffeine-scout scan --minimum-score 80
caffeine-scout scan --format json
caffeine-scout scan --format csv
caffeine-scout history --brand Ghost
caffeine-scout sources
caffeine-scout init-config
```

Copy [`config.example.yaml`](config.example.yaml) with `caffeine-scout init-config` and
adjust the neutral sample ZIP, brands, thresholds, and enabled sources. Every stateful
command accepts `--config`; `CAFFEINE_SCOUT_CONFIG` is also supported. Optional secrets
belong in environment variables or a local `.env`, never checked-in YAML.

## Demo mode and live mode

The dashboard opens in **Demo Market** mode. Its fixed timestamps and synthetic retailer
records are passed through the real scan, normalization, scoring, alert, and SQLAlchemy
code paths using an in-memory database. It makes no network requests and does not expose
the configured location.

**Live Scan** is a separate, explicit action. It displays the user-supplied location and
runs only enabled adapters. Live retailer behavior is inherently transient, so source
errors and unsupported pricing are visible rather than hidden. The project never bypasses
robots restrictions, CAPTCHAs, authentication, rate limits, or access controls.

## Adding a retailer adapter

New integrations implement the `RetailerSource` contract in `src/caffeine_scout/sources/`
and translate retailer-native evidence into `RawOffer`; they do not calculate scores or
write database records. Start from `RetailerTemplateSource`, add a dedicated Pydantic
configuration block, and register the adapter in `service.build_sources`.

Keep retrieval policy explicit. Use the shared crawler for robots decisions, pacing,
caching, refusal detection, and the permitted HTTPX-to-Playwright fallback. Return public
product evidence and conditions as faithfully as possible, leaving pack parsing, brand
matching, exclusions, price math, deduplication, and scoring to the shared pipeline. Add
saved HTML or JSON fixtures for successful parsing, unsupported pages, malformed records,
and source failure; tests must not depend on a live retailer. Finally, document whether
the adapter is fixture-tested, dated live-validated, experimental, or credential-gated.

## Deal Score

The Deal Score is clamped to `0..100` and maps to labels from Market Price through Extreme
Discount.

| Component | Maximum | Rule |
|---|---:|---|
| Absolute price value | 55 | Linear map from configured ordinary to incredible price per can |
| Historical savings | 25 | Savings against the recent median after enough prior samples |
| Advertised discount | 10 | Proportional credit up to a configurable full-credit percentage |
| Convenience | 10 | No unavoidable shipping and confirmed availability |
| Penalties | subtractive | Shipping, membership, subscription, confidence, and staleness |

The dashboard decomposition calls the same `explain_deal_score` function used during a
scan. The default configuration reaches full advertised-discount credit at 25%; a 10%
discount therefore earns 4 of 10 points, while discounts at or above 25% earn 10.

## Testing and engineering quality

The offline suite covers pack and size parsing, aliases, exclusions, Decimal price math,
coupons, shipping, multi-buy promotions, deduplication, persistence, historical medians,
every score-label boundary, proportional advertised discounts, malformed source data,
partial source failures, parser fixtures, exports, dashboard transformations, and
demo/live separation.

```bash
ruff format --check .
ruff check .
mypy src
pytest
```

CI runs these gates on Python 3.12. The package uses strict mypy settings, Ruff for lint
and formatting, and grouped weekly Dependabot maintenance for Python and GitHub Actions.

## Documentation

- [Architecture](docs/architecture.md)
- [Data sources, access boundaries, and limitations](docs/data-sources.md)
- [Dated source validation evidence](docs/source-validation.md)
- [Deployment](docs/deployment.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

The included Target, CVS, ACME, JSON-LD, and Amazon modules have different maturity and
access requirements. Configured examples are not claims of current retailer support;
the source documentation distinguishes fixture-tested parsing, dated live validation,
experimental adapters, and credential-gated work.

## License

[MIT](LICENSE) © 2026 Dylan Flynn.
