# Data sources, ethics, and limitations

## Access principles

Caffeine Scout prefers documented official APIs, then explicit public product pages with
structured data. JavaScript rendering is a last permitted-page fallback, not an anti-bot
technique.

The crawler:

1. checks `robots.txt` for the requested path;
2. fetches anonymous public HTML with conservative pacing;
3. parses recursive schema.org product offers and narrowly scoped public hydration data;
4. renders the same anonymous page with ordinary Playwright only when needed;
5. may observe public same/first-party product JSON loaded by that page without replaying
   private requests or collecting authorization state.

It stops on explicit robots disallow rules, 401/403/429 responses, CAPTCHAs, login walls,
and access-denied content. It does not use stealth plugins, proxy rotation, automated
login, authenticated pages, or CAPTCHA workarounds.

Defaults limit same-domain concurrency to one, wait at least three seconds between
requests, cache successful pages for 12 hours, and cap source page counts. The explicit
robots, CAPTCHA, and access-denial safeguards cannot be disabled.

## Source capability notes

### Demo and MockSource

The portfolio demo is deterministic and makes no HTTP request. All demo retailer labels
include `(Demo)` and all product links use `example.com`. MockSource is also available for
offline CLI use and parser-independent tests.

### JSON-LD product pages

`JsonLdProductPageSource` accepts exact configured URLs and parses schema.org `Product`,
`ProductGroup`, `Offer`, `AggregateOffer`, and nested price specifications. Parser tests
use saved fixtures. A configured retailer page is not claimed to be live-tested merely
because the generic parser supports its markup shape.

### Target, CVS, and ACME

These adapters use bounded public catalog discovery. Target produced a permitted public
result on July 22, 2026. CVS returned HTTP 403 during that run and stopped. ACME remains
experimental and disabled because no permitted current price was verified. See
[`LIVE_SCAN_EVIDENCE.md`](../LIVE_SCAN_EVIDENCE.md).

### GNC, The Vitamin Shoppe, and GIANT

The example configuration contains public discovery or exact-page samples and nearby
store context for ZIP 19103. Those entries are disabled until the user confirms access
and current behavior. Their presence is not a claim that automation presently works.

### Amazon

Amazon support is an isolated official-API skeleton. It remains disabled, validates
environment credentials, and does not scrape Amazon account or product pages. Completing
it requires approved API access and implementation against the current official catalog
contract.

## Price and location limitations

- Public prices can change between scan and purchase.
- Anonymous pages may omit selected-store pricing, inventory, distance, or fulfillment.
- Availability remains `unknown` unless the source explicitly establishes it.
- Membership and subscription conditions are shown and penalized, not hidden.
- A coupon counts only when it is immediate and represented by the offer.
- Product caffeine varies; unknown values remain unknown rather than guessed.

Always follow retailer terms, applicable law, credential policies, and request limits.
Disable a source when its access expectations are unclear or change.
