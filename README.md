# aimm-facebook

A Facebook Marketplace plugin for [AI Marketplace Monitor](https://github.com/BoPeng/aimm-core) (aimm).

**This is a personal project, provided for personal use only.** It is not part of AI
Marketplace Monitor, and not endorsed by or affiliated with Meta.
It searches Facebook Marketplace in a browser that aimm controls, without logging in to
Facebook. If you log in yourself, Facebook's terms govern your account and what you do with
it: you are responsible for complying with them.

## Install

```bash
pip install aimm-facebook
playwright install chromium
```

It brings [aimm-browser](https://github.com/BoPeng/aimm-browser), whose shared Chromium
it searches in.

## Documentation

Setup and options: **[aimm-facebook on the AI Marketplace Monitor documentation](https://ai-marketplace-monitor.readthedocs.io/en/latest/modular/aimm-facebook/index.html)**.

## Develop

```bash
uv venv .venv
uv pip install -p .venv/bin/python --no-sources -e ../aimm-core -e ../aimm-browser -e . \
  -e ../aimm-configure pytest pytest-asyncio pytest-playwright mypy types-requests
.venv/bin/python -m pytest
```

The tests never reach Facebook: pages are saved copies, rendered offline. Those that need a
real Chromium are skipped where it cannot be launched.

## License

AGPL-3.0-or-later, like AI Marketplace Monitor, from which this code comes.
