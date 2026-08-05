# Contributing to Caffeine Scout

Thanks for helping make energy-drink pricing less chaotic. Small, focused pull requests
with fixtures and tests are the easiest to review.

## Development setup

Python 3.12 or newer is required.

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
python -m playwright install chromium
```

Before opening a pull request, run:

```bash
ruff format --check .
ruff check .
mypy src
pytest
```

## Retailer adapters

- Prefer official APIs and public structured data.
- Never bypass robots rules, CAPTCHAs, authentication, rate limits, or access controls.
- Keep retailer-specific selectors and response translation inside that adapter.
- Return `RawOffer` values; shared code owns normalization, pricing, scoring, and storage.
- Add saved HTML or JSON fixtures. Automated tests must not contact live websites.
- Document availability semantics, promotion requirements, and known limitations.

Start from `src/caffeine_scout/sources/template.py` and register the adapter in
`build_sources`. If permission or terms are unclear, keep the adapter disabled.

## Commit and pull-request notes

Use an imperative subject, explain behavior changes, and include the verification you
ran. Do not commit `.env`, `config.yaml`, retailer cookies, credentials, or live customer
data.
