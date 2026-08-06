# Security policy

## Supported versions

The latest `main` branch receives security fixes during active development.

## Report a vulnerability

Use GitHub's private vulnerability reporting when it is available. Otherwise, open a
non-sensitive issue asking the maintainer for a private contact channel. Do not publish
credentials, bypass techniques, private retailer responses, or personal location data.
Include reproduction steps, affected version or commit, impact, and a minimal safe proof
of concept in the private report.

## Credential and data handling

Caffeine Scout reads optional credentials from environment variables and never requires
them for demo mode. Keep `.env` and `config.yaml` local. The project does not support
CAPTCHA bypass, authenticated-account scraping, stealth plugins, proxy rotation, or
collection of browser session secrets. Reports requesting those behaviors will not be
implemented.
