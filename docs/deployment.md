# Deployment notes

## Recommended portfolio deployment

Deploy the deterministic dashboard. It is useful without a database service, secrets,
browser installation, or retailer traffic. The app creates its demo history in memory on
each run and labels every record as demo data.

For Streamlit Community Cloud, choose `streamlit_app.py` as the entry point. The platform
can install the root `requirements.txt`, which delegates to `pyproject.toml`.

## Docker

```bash
docker build -t caffeine-scout .
docker run --rm -p 8501:8501 caffeine-scout
```

The provided image omits Playwright's operating-system packages and browser because demo
mode does not need them. This keeps the portfolio image lightweight.

## Enabling live adapters in a deployment

Before enabling any live source:

- verify the current retailer terms and robots policy;
- configure a persistent SQLite volume or replace the repository backend intentionally;
- install Playwright Chromium and its system dependencies only if the adapter needs it;
- provide credentials through the platform's secret manager, never image layers;
- keep source page budgets, pacing, cache, and refusal stops in place;
- expect external pages to fail and monitor recorded source errors.

The application will still isolate a source failure, but production operation adds legal,
security, freshness, and observability responsibilities beyond the portfolio demo.
