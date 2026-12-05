# Recipe Analyzer API

Base path `/api/v1/recipes/`. Use the website account token from `POST /api/v1/auth/token/` and send
`Authorization: Token <token>` on every Recipe Analyzer request. Use `Accept: application/json`
for JSON endpoints. Saved data belongs to the account that made the request and uses the same
database as the website.

| Method | Suffix after `/api/v1/recipes` | Behavior |
| --- | --- | --- |
| GET | `/` | List saved recipes with `query`, `source=own` or `spoonacular`, and `sort=newest`, `oldest`, or `title`. Uses `limit` and `offset`. |
| POST | `/` | Create a recipe and save a draft or run analysis. |
| GET | `/{id}/` | Get a saved recipe by its Website-HEF ID, including ingredients and steps. |
| PATCH, PUT | `/{id}/` | Edit a recipe you created. |
| DELETE | `/{id}/` | Delete an authored recipe or remove a saved Spoonacular recipe. Returns 204. |
| GET | `/{id}/photo/` | Retrieve the uploaded JPEG or PNG. Send the token to the HEF server. |
| GET | `/discover/` | Search Spoonacular with `query`, `diet`, `max_ready_time`, `sort`, and `offset`. |
| GET | `/spoonacular/{spoonacular_id}/` | Get a Spoonacular recipe and its current `saved_id` for this account. |
| POST | `/spoonacular/{spoonacular_id}/save/` | Save a Spoonacular recipe. A repeat request returns the existing recipe with 200. |
| GET | `/ingredient-suggestions/` | Get up to eight ingredient names for `query` of at least two characters. |

Saved lists have `count`, `next`, `previous`, and `results`. Discover responses have `count`,
`offset`, `next_offset`, and `results`. Discover supports `vegetarian`, `vegan`, and `gluten free`
(use URL encoding) and sorts by `popularity`, `healthiness`, or ascending `time`. A null
`next_offset` ends pagination. In Discover and Spoonacular detail, a non-null `saved_id` is the
Website-HEF ID to use for saved detail or removal. Nutrition includes `nutrients` and
`caloric_breakdown` when the provider has those data. `health_score` is a nutrition score.

Example JSON body for creating a draft

```json
{
  "title": "Roasted carrots",
  "servings": 2,
  "description": "A simple side dish.",
  "ingredient_items": [{"name": "Carrots", "amount_g": "250.00"}],
  "instructions": "Chop the carrots.\nRoast until tender.",
  "action": "draft"
}
```

Use `action=analyze` to request nutrition analysis. It is the default on create. When editing,
omitting `action` keeps the prior draft/analyzed mode. Supply 1–30 ingredient rows with weights
of 0.01–10,000 g and 1–50 servings. A draft clears any previous analysis on that recipe.
For uploads, send multipart form data with a `photo` file (JPEG or PNG, up to 10 MB) and
encode `ingredient_items` as a JSON string. Use `remove_photo: true` to clear a saved photo.
Fetch external `image_url` values without the HEF token.

Validation errors return 400 with field errors. An invalid or missing token returns 401.
Editing a bookmark returns 403. Missing recipes and recipes owned by another account return 404.
If a write overlaps another edit, the API returns 409. DRF returns 429 with `Retry-After` when
requests hit a per-user limit (20/min for authored writes, 30/min for Spoonacular recipe calls,
and 60/min for ingredient suggestions). These counters use the Django cache. Provider unavailability returns 502 with a JSON
`detail` message. The server uses `SPOONACULAR_API_KEY` for external requests.
