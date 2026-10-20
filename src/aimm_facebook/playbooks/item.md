- If the user pastes a Marketplace search URL for the item, read it with
  `facebook.options_from_url` and set what it returns on the item: `search_phrases` (add a few
  other phrases for the same thing), `min_price` / `max_price`, `condition`, `category`,
  `date_listed`, `delivery_method`, `availability`, `sort_by`. Set its `search_city` on the
  item only if it differs from the marketplace's.
- The radius in a URL means nothing to aimm: ask the user for the distance, in the unit
  Facebook shows (miles in the US), and set `radius` if it differs from the marketplace's.
- Facebook's search matches loosely: `antikeywords` (e.g. `"wanted"`, `"ISO"`, `"for parts"`)
  and a clear `description` keep unrelated listings away from the AI.
- `category` only if everything the item searches is in one Facebook category; a free-stuff
  category ignores prices.
