**Facebook Marketplace** (`market_type = "facebook"`): aimm searches in a browser
without logging in: a visitor sees fewer listings (about 15 per search), no seller details (so no
seller filters), and Facebook's default 40-mile radius, unless the user logged in by hand. Name its section `facebook`.

### Location

`search_city` is the code Facebook uses for a location in its Marketplace URLs: the path segment
right after `/marketplace/`. It is a name for some large cities (`houston`, `sanfrancisco`,
`nyc`) and a numeric location ID for most other places (`111979382146893`). It cannot be worked
out reliably from a city's name, so never guess it: the place lookup (`find_location`) returns it as each place's
`facebook` value.

- If the place lookup fails (Facebook's search did not answer), or the user prefers, ask them to
  open Facebook Marketplace in a browser, set the location (and distance) they want, search
  for anything, and paste the URL of the results page.
- Read the pasted URL with `facebook.options_from_url`: it returns the location code and the
  filters the user set on that page, without opening Facebook. Without the tool, the code is
  the segment after `/marketplace/` and before the next `/` or `?` (ignore `/search`,
  `/category/...` and query parameters).
  - `https://www.facebook.com/marketplace/houston/search?query=bike` → `houston`
  - `https://www.facebook.com/marketplace/111979382146893/search/?query=sofa&radius=40` →
    `111979382146893`
  - `https://www.facebook.com/marketplace/bogota/search?minPrice=100000&query=iphone` → `bogota`
- A URL like `https://www.facebook.com/marketplace/` or `.../marketplace/search?...` has no
  location code: ask for the URL after the location is set. A URL from `m.facebook.com` works
  the same way.
- Set `search_city` to the code only (never the whole URL), and `city_name` to the place's
  readable name: the confirmed place from the place lookup, or from the user or the page title they
  mention.

### Which listings

Facebook sections also have Facebook's own search filters: `condition` (`new`, `used_like_new`,
`used_good`, `used_fair`), `date_listed` (1, 7 or 30 days), `delivery_method` (`local_pick_up`,
`shipping`), `availability` (whether to include listings that are out of stock), `category` and
`sort_by` (`suggested`, `new`, `price_ascend`, `price_descend`, `distance_ascend`).
`date_listed`, `delivery_method` and `availability` take one or two values: the first search of
an item uses the first, later searches the second.

### Login

Logging in to Facebook happens outside this conversation. If the user brings it up, explain that
aimm does not log in: it searches as a visitor. A user who wants better results pauses aimm, logs
in to Facebook on the web UI's **Browser** page, and resumes; aimm keeps that session. There is
no username or password option.
