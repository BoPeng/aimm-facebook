# Changelog

What changed in each release of aimm-facebook, newest first. The version is the one on
[PyPI](https://pypi.org/project/aimm-facebook/); each release also has a page on
[GitHub](https://github.com/BoPeng/aimm-facebook/releases).

## 0.1.3 (2026-12-14)

**Breaking: aimm no longer logs in to Facebook.**

- It searches Facebook Marketplace as a visitor, which gives about 15 listings per search, no seller
  details (so no seller filters) and Facebook's default radius.
- To get more, pause aimm, log in by hand on the web UI's Browser page, and resume. The first search
  after the login saves the session, so a restart stays logged in.
- The `username` and `password` options and the `FACEBOOK_USERNAME` and `FACEBOOK_PASSWORD`
  variables are gone, and a section that still sets `username` or `password` is refused:
  **delete them from your config.**
- A search that Facebook redirects to its login page finds nothing and logs how to log in by hand.
- Documentation for the shared documentation site: see [docs/marketplaces.md](docs/marketplaces.md).

Needs aimm-core 0.1.2 and aimm-browser 0.1.1.

## 0.1.2 (2026-12-07)

- A saved Facebook login for each account: the session is kept in
  `<account>-facebook-session.json`, so two accounts running side by side do not overwrite each
  other's login. The default account keeps its existing file.

Needs aimm-core 0.1.2 and aimm-browser 0.1.1.

## 0.1.1 (2026-12-07)

- Optional `AIMM_FACEBOOK_MIN_SEARCH_INTERVAL` (for example `30m`): a `search_interval` or
  `start_at` schedule shorter than this minimum is refused, and the configure chat is told about
  it. "Search now" is not limited.

## 0.1.0 (2026-12-07)

First release: Facebook Marketplace for aimm 1.0 and aimm-browser, with your own account, for
personal use.

- Search pages, search results, listing details, seller profiles and status checks.
- Facebook's own options: `condition`, `date_listed`, `delivery_method`, `availability`, `category`
  and `sort_by`.
- Translations of page labels, and guidance for aimm-configure and aimm-webui.
