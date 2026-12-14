### Setting up

aimm searches Facebook Marketplace without logging in. Name its section after it
(`[marketplace.facebook]`). There is no username or password option.

### Listings and sellers

`explain_listing`, `evaluate_listing` and `check_seller` take Facebook links: a listing
(`/marketplace/item/<id>`) or a seller's profile (`/marketplace/profile/<id>`). Facebook pages
are opened in the monitor's browser, with the Facebook login the user made there, if any: only while the monitor runs on
this computer.

### Logging in to Facebook

Without a login Facebook shows about 15 listings per search, no seller details and its default
radius, and may ask for a login. To log in, the user pauses aimm, opens facebook.com on the web
UI's **Browser** page (or in the window aimm opened), logs in, and resumes; aimm saves the
session, so a restart does not log in again. If Facebook keeps asking for a CAPTCHA: suggest
turning on two-factor authentication for their Facebook account (Accounts Center, Password and
security), so that Facebook asks them to confirm the login on their phone; users found that this
ends repeated CAPTCHAs.
