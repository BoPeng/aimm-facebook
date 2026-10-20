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

It brings [aimm-browser](https://github.com/unitysvc-labs/aimm-browser), whose shared Chromium
it searches in.

## Set up

Set `FACEBOOK_USERNAME` and `FACEBOOK_PASSWORD` in the environment, and add a section to
`~/.ai-marketplace-monitor/config.toml`:

```toml
[marketplace.facebook]
search_city = "houston"   # the code after /marketplace/ in a Marketplace URL
radius = 40               # in the unit Facebook shows (miles in the US)

[item.bike]
search_phrases = "road bike"
max_price = 300
condition = ["used_like_new", "used_good"]
date_listed = 7
```

Then `aimm run`. aimm logs in, and saves the session in
`~/.ai-marketplace-monitor/facebook-session.json` (readable only by you), so that a restart
does not log in again. When Facebook asks for a CAPTCHA or a code, aimm says so in its log and
waits, up to 30 minutes, for you to finish logging in: in the Chromium window it opened, or on
the Browser page of aimm's web UI where aimm runs without a screen (e.g. in Docker).

Facebook's own search filters are options of the marketplace and item sections: `condition`,
`date_listed`, `delivery_method`, `availability`, `category` and `sort_by`. Regions of
several cities (`search_region = "usa"`) and translations of Facebook's page labels
(`language = "es"`, with `[translation.<language>]` sections) are built in, and can be added
to.

With [aimm-configure](https://github.com/unitysvc-labs/aimm-configure) installed, the configure
chat knows these options and has a tool, `facebook.options_from_url`: paste the URL of a
Marketplace search you set up on Facebook, and it reads the location code, the search phrase,
the price range and the filters from it, without opening Facebook.

## Develop

```bash
uv venv .venv
uv pip install -p .venv/bin/python --no-sources -e ../aimm -e ../aimm-browser -e . \
  -e ../aimm-configure pytest pytest-asyncio pytest-playwright mypy types-requests
.venv/bin/python -m pytest
```

The tests never reach Facebook: pages are saved copies, rendered offline. Those that need a
real Chromium are skipped where it cannot be launched.

## License

AGPL-3.0-or-later, like AI Marketplace Monitor, from which this code comes.
