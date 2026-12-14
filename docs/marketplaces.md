# Marketplace: aimm-facebook

## Set up

Add a section to `~/.aimm/config.toml`. There is no username or password: aimm searches
without logging in (see [Searching with and without a login](#searching-with-and-without-a-login)).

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

Then `aimm run`.

## Searching with and without a login

aimm does not log in to Facebook. Facebook shows a few Marketplace pages to visitors, behind a
"See more on Facebook" pop-up that aimm ignores: the listings are on the page, and aimm reads
them the same way. If you want better results, you can log in yourself, and aimm uses your
session.

| | Without a login (the default) | After you log in |
| --- | --- | --- |
| Setup | none | a Facebook account; CAPTCHAs and codes on a new login |
| Listings per search | about 15 | the whole results page, as Facebook loads it |
| Search radius | Facebook's default (40 miles); `radius` is ignored | `radius` is set on the account |
| Listing title, price, description, location | yes | yes |
| Seller name, rating, items sold | no (shown as unspecified): seller filters cannot apply | yes |
| Risk to your account | none: there is no account | Facebook may restrict an account that a program uses |
| If Facebook wants a login | the search finds nothing and aimm says so | aimm says so, and the search finds nothing until you log in again |

Searching without a login is meant to work well enough for most searches. Facebook decides how
much it shows visitors, and may ask for a login sooner or later: aimm then logs a warning
(`Facebook asked for a login`) and the search returns nothing until you log in.

To log in:

1. Pause aimm (the web UI's Pause button): a search that runs meanwhile would navigate the
   page you are using.
2. Open the **Browser** page (or use the Chromium window aimm opened), type `facebook.com` and
   log in, finishing any CAPTCHA or code. If Facebook keeps asking for a CAPTCHA, turn on
   two-factor authentication for your Facebook account (Accounts Center, Password and
   security): Facebook then asks you to confirm the login on your phone, which users found
   ends the repeated CAPTCHAs.
3. Resume aimm. The searches use the logged-in browser, and aimm saves the session in
   `~/.aimm/facebook-session.json` (readable only by you), so a restart stays logged in.

Earlier versions logged in with `username` and `password` (or `FACEBOOK_USERNAME` and
`FACEBOOK_PASSWORD`). Those options are gone: delete them from your config.

Facebook's own search filters are options of the marketplace and item sections: `condition`,
`date_listed`, `delivery_method`, `availability`, `category` and `sort_by`. Regions of
several cities (`search_region = "usa"`) and translations of Facebook's page labels
(`language = "es"`, with `[translation.<language>]` sections) are built in, and can be added
to.

With [aimm-configure](https://github.com/BoPeng/aimm-configure) installed, the configure
chat knows these options and has a tool, `facebook.options_from_url`: paste the URL of a
Marketplace search you set up on Facebook, and it reads the location code, the search phrase,
the price range and the filters from it, without opening Facebook.

## Limiting how often Facebook is searched

Whoever runs aimm can set `AIMM_FACEBOOK_MIN_SEARCH_INTERVAL` (e.g. `30m`) in its environment,
to keep scheduled searches at the pace of a person. A config whose `search_interval` or
`start_at` would search Facebook more often is then refused. "Search now" is not limited. The configure chat
(aimm-configure) is told the minimum and cannot set anything shorter.
