# aimm-facebook

A Facebook Marketplace plugin for [AI Marketplace Monitor](https://github.com/unitysvc-labs/ai-marketplace-monitor) (aimm).

**This is a personal project, provided for personal use only.** It is not part of AI
Marketplace Monitor, not released on PyPI, and not endorsed by or affiliated with Meta.
It logs in to Facebook with your own account and searches Facebook Marketplace in a browser
that aimm controls. Facebook's terms govern your account and what you do with it: you are
responsible for complying with them.

## Install

From source:

```bash
pip install git+https://github.com/BoPeng/aimm-facebook
playwright install chromium
```

## Set up

```toml
[marketplace.facebook]
username = "${FACEBOOK_USERNAME}"
password = "${FACEBOOK_PASSWORD}"
search_city = "houston"
```

## License

AGPL-3.0-or-later, like AI Marketplace Monitor, from which this code comes.
