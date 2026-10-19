### Setting up

aimm searches Facebook Marketplace (aimm logs in with the user's Facebook account). Name its
section after it (`[marketplace.facebook]`).

### Listings and sellers

`explain_listing`, `evaluate_listing` and `check_seller` take Facebook links: a listing
(`/marketplace/item/<id>`) or a seller's profile (`/marketplace/profile/<id>`). Facebook pages
are opened in the monitor's browser, with its Facebook login: only while the monitor runs on
this computer.

### Problems with the Facebook login

Facebook keeps asking for a CAPTCHA, or the login never finishes: suggest turning on two-factor
authentication for their Facebook account (Accounts Center, Password and security), so that
Facebook asks them to confirm the login on their phone; users found that this ends repeated
CAPTCHAs. aimm saves the session after a login, so a restart does not log in again. In Docker,
the login is completed in the web UI's browser view (**Open browser**).
