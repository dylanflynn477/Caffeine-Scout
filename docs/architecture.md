# Architecture deep dive

Caffeine Scout is organized around a validated domain boundary. Retailer adapters own
retrieval and translation; shared application code owns every comparison rule.

## Runtime data flow

1. `config.py` loads YAML, environment overrides, source policies, brands, and scoring.
2. `service.py` builds enabled `RetailerSource` adapters and runs them concurrently.
3. Each adapter returns source-native `RawOffer` values or a concise source error.
4. `normalization.py` filters irrelevant products, extracts product dimensions, computes
   effective price, validates the final `Offer`, and builds a comparison fingerprint.
5. Equivalent same-retailer offers are deduplicated by completeness and collection time.
6. `database.py` supplies prior prices for the configured history window.
7. `scoring.py` produces the bounded score, label, and inspectable component breakdown.
8. SQLAlchemy records the scan, offers, products, retailers, stores, and source errors.
9. `presentation.py` and `web_app.py` render the same results for different interfaces.

## Module ownership

| Module | Responsibility |
|---|---|
| `models.py` | Pydantic contracts for requests, offers, status, errors, and history |
| `config.py` | YAML/environment loading and policy validation |
| `crawler.py` | Robots decisions, pacing, caching, refusal detection, permitted fallbacks |
| `sources/*` | Retailer-specific retrieval and translation to `RawOffer` |
| `normalization.py` | Parsing, exclusions, Decimal price math, validation, fingerprints |
| `service.py` | Concurrent orchestration, isolation, history lookup, scoring, persistence |
| `scoring.py` | Canonical Deal Score formula and explanation |
| `database.py` | SQLAlchemy schema, snapshots, history, scan and source-error recording |
| `dashboard.py` | Pure filtering, metrics, chart, and explanation transformations |
| `demo.py` | Deterministic in-memory dataset passed through the real engine |
| `presentation.py` | Rich tables plus JSON and CSV serialization |
| `web_app.py` | Streamlit interaction and visual composition |

## Adapter contract

```python
class RetailerSource(ABC):
    name: str

    @abstractmethod
    async def search(self, request: SearchRequest) -> list[RawOffer]: ...

    async def healthcheck(self) -> SourceStatus: ...
```

The permissive `RawOffer` model is the validation boundary, not a shortcut around shared
logic. Adapters should preserve native product names, IDs, conditions, price evidence,
and collection time. They should not calculate a Deal Score or write snapshots.

## Effective-price invariants

```text
effective price = listed price + unavoidable shipping - immediate coupon
price per can   = effective price / normalized purchase quantity
```

Subscription, membership, rebate, and store-credit benefits are conditions unless the
offer explicitly represents them. A `Buy 5 for $12` offer is a five-item, $12 purchase;
it is never modeled as one $2.40 can.

## Deal Score model

The Deal Score is a deterministic, bounded 0-100 comparison metric. Its positive
components are absolute price value (55 points), savings against a sufficiently sampled
historical median (25), advertised discount (10), and convenience or availability (10).
Shipping, conditional pricing, uncertain parsing, and stale or low-confidence evidence
apply explicit penalties.

Advertised-discount credit is proportional. The default configuration awards the full
10 points at a 25% advertised discount, so a genuine 10% discount earns 4 points. Values
at or above the threshold are capped at 10, and absent or zero discounts earn none. The
threshold is configured with `scoring.advertised_discount_full_credit_percent`.

## Persistence model

SQLite tables cover:

- `products`: stable fingerprints and normalized identity;
- `retailers`: canonical retailer records;
- `stores`: address and retailer-specific store identity;
- `offer_snapshots`: normalized observations at collection time;
- `scan_runs`: attempt/success counts and scan timing;
- `source_errors`: isolated adapter failures associated with a run.

Every successfully normalized offer is a timestamped snapshot. Complete duplicates are
not written twice within one scan. History queries provide latest, low, median, previous
change, and chart-ready observations.

## Failure model

Source tasks are gathered concurrently. Exceptions become `SourceError` records and do
not cancel sibling tasks. Individual malformed records are quarantined without making a
whole source appear successful by accident. Unsupported structured pricing and explicit
access refusals retain distinct diagnostics.

## Demo/live boundary

`demo.py` uses an in-memory SQLite database, fixed timestamps, and a local source object.
The offers still pass through `service.scan`, normalization, score history, alerts, and
persistence. `web_app.py` loads this mode by default. A live scan requires selecting Live
Scan and clicking its explicit action; importing or opening the dashboard cannot contact
a retailer.

## Compatibility note

The Deal Score rename is intentionally clean: legacy scoring names are not accepted as
aliases. Existing databases created with the earlier column names should be exported and
recreated, or migrated explicitly, before upgrading. Machine-readable consumers should
likewise use `deal_score` and `deal_label`.
