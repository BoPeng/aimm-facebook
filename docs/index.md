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

## What it provides

- [Marketplace](marketplaces.md): search Facebook Marketplace: setup, and limiting how often it is searched
