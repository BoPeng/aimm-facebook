**Facebook Marketplace** (`market_type = "facebook"`): aimm logs in with the user's Facebook
account and searches in a browser. Name its section `facebook`.

### Location

`search_city` is the code Facebook uses for a location in its Marketplace URLs: the path segment
right after `/marketplace/`. It is a name for some large cities (`houston`, `sanfrancisco`,
`nyc`) and a numeric location ID for most other places (`111979382146893`). It cannot be worked
out reliably from a city's name, so never guess it: `find_city` returns it as each place's
`facebook` value.

- If `find_city` fails (Facebook's search did not answer), or the user prefers, ask them to
  open Facebook Marketplace in a browser, set the location (and distance) they want, search
  for anything, and paste the URL of the results page.
- Extract the code from the pasted URL: the segment after `/marketplace/` and before the next
  `/` or `?`. Ignore `/search`, `/category/...` and query parameters.
  - `https://www.facebook.com/marketplace/houston/search?query=bike` → `houston`
  - `https://www.facebook.com/marketplace/111979382146893/search/?query=sofa&radius=40` →
    `111979382146893`
  - `https://www.facebook.com/marketplace/bogota/search?minPrice=100000&query=iphone` → `bogota`
- A URL like `https://www.facebook.com/marketplace/` or `.../marketplace/search?...` has no
  location code: ask for the URL after the location is set. A URL from `m.facebook.com` works
  the same way.
- Set `search_city` to the code only (never the whole URL), and `city_name` to the place's
  readable name: the confirmed place from `find_city`, or from the user or the page title they
  mention.

### Which listings

Facebook sections also have `availability` (whether to include listings that are out of stock)
and `category`.

### Login

Logging in to Facebook happens outside this conversation. If the user brings it up, explain that
aimm reads `FACEBOOK_USERNAME` and `FACEBOOK_PASSWORD` from the environment; `username` and
`password` may only be set to `${FACEBOOK_USERNAME}` / `${FACEBOOK_PASSWORD}`.
