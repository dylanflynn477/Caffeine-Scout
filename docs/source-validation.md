# Source validation record

This dated record documents one successful public-retailer retrieval. It is evidence of
the access and normalization pipeline, not a guarantee that retailer markup, pricing, or
access remains unchanged.

## Validation conditions

- Run date: July 22, 2026
- Location: user-configured five-mile market radius; public ZIP omitted
- Public source: Target
- Robots result: allowed
- HTTP result: 200
- Extraction method: anonymous Playwright-rendered public DOM
- Authentication, CAPTCHA, proxy, and anti-bot bypasses: none

Diagnostic command:

```bash
caffeine-scout diagnose-source target --config config.example.yaml
```

The configured Monster brand page yielded 17 raw public offers and the general energy
category yielded 10. The persisted brand scan stored 16 normalized offers: 15 live Target
offers and one clearly labeled MockSource comparison. CVS returned HTTP 403; that error
was recorded without stopping Target or MockSource.

## Best validated result

Three Target 12-packs tied at:

- Effective price: $25.49
- Pack: 12 cans × 16 fl oz
- Price per can: $2.1242
- Deal Score at collection time: 14, Market Price
- Collected: July 22, 2026 at approximately 6:08 PM EDT

Products:

- [Monster Energy Original 12-pack](https://www.target.com/p/monster-energy-original-12pk-16-fl-oz-cans/-/A-81782413)
- [Monster Ultra variety 12-pack](https://www.target.com/p/monster-ultra-variety-pack-including-zero-ultra-peachy-keen-strawberry-dreams-energy-drink-12pk-16-fl-oz-cans/-/A-90920426)
- [Monster Ultra VP 12-pack](https://www.target.com/p/monster-energy-ultra-vp-zero-ultra-ultra-blue-hawaiian-ultra-punk-punch-energy-drink-12pk-16-fl-oz/-/A-95017557)

The lower-priced MockSource comparison was not represented as a live retailer result.

## Observed limitations

Target did not expose fulfillment or confirmed store inventory in the anonymous cards,
so those values remained `unknown`. A later all-brand attempt returned no product DOM and
recorded `no_public_price_data_found`, demonstrating that public retailer rendering can
be transient. CVS returned HTTP 403 and the adapter stopped without attempting a bypass.

Recheck product URLs and collection timestamps before relying on any recorded price.
