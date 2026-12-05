import os

import requests
from django.core.exceptions import ImproperlyConfigured
from django.utils.html import strip_tags

API_BASE_URL = "https://api.spoonacular.com"
SPOONACULAR_ANALYZE_URL = f"{API_BASE_URL}/recipes/analyze"
RECIPE_PAGE_SIZE = 6
RECIPE_MAX_OFFSET = 900


def _api_key():
    key = os.getenv("SPOONACULAR_API_KEY", "").strip()
    if not key:
        raise ImproperlyConfigured("SPOONACULAR_API_KEY is not configured.")
    return key


def analyze_with_spoonacular(*, title, ingredients, instructions="", servings=1):
    api_ingredients = (
        [line.strip() for line in ingredients.splitlines() if line.strip()]
        if isinstance(ingredients, str) else ingredients
    )
    response = requests.post(
        SPOONACULAR_ANALYZE_URL,
        params={"apiKey": _api_key(), "includeNutrition": "true"},
        json={
            "title": title,
            "servings": servings,
            "ingredients": api_ingredients,
            "instructions": instructions,
        },
        timeout=12,
    )
    response.raise_for_status()
    return response.json()


def search_spoonacular_recipes(*, query="", diet="", max_ready_time=None, offset=0, sort="popularity"):
    params = {
        "apiKey": _api_key(),
        "query": query,
        "number": RECIPE_PAGE_SIZE,
        "offset": offset,
        "addRecipeInformation": "true",
        "addRecipeNutrition": "true",
        "sort": sort,
    }
    if sort == "time":
        params["sortDirection"] = "asc"
    if diet:
        params["diet"] = diet
    if max_ready_time:
        params["maxReadyTime"] = max_ready_time
    response = requests.get(f"{API_BASE_URL}/recipes/complexSearch", params=params, timeout=12)
    response.raise_for_status()
    return response.json()


def search_spoonacular_ingredients(query):
    response = requests.get(
        f"{API_BASE_URL}/food/ingredients/autocomplete",
        params={"apiKey": _api_key(), "query": query, "number": 8},
        timeout=8,
    )
    response.raise_for_status()
    return response.json()


def get_spoonacular_recipe(recipe_id):
    response = requests.get(
        f"{API_BASE_URL}/recipes/{int(recipe_id)}/information",
        params={"apiKey": _api_key(), "includeNutrition": "true"},
        timeout=12,
    )
    response.raise_for_status()
    return response.json()


def spoonacular_ingredient_items(data):
    return [
        {
            "name": item.get("name") or "",
            "amount": item.get("amount"),
            "unit": item.get("unit") or "",
            "original": item.get("original") or "",
        }
        for item in data.get("extendedIngredients") or []
        if isinstance(item, dict)
    ]


def spoonacular_saved_defaults(data):
    items = spoonacular_ingredient_items(data)
    nutrition = dict(data.get("nutrition") or {})
    if data.get("analyzedInstructions"):
        nutrition["analyzedInstructions"] = data["analyzedInstructions"]
    return {
        "title": (data.get("title") or "Saved recipe")[:120],
        "description": strip_tags(data.get("summary") or "")[:4000],
        "ingredients": "\n".join(item["original"] for item in items),
        "ingredient_items": items,
        "instructions": data.get("instructions") or "",
        "servings": data.get("servings") or 1,
        "ready_in_minutes": data.get("readyInMinutes"),
        "health_score": data.get("healthScore"),
        "diets": data.get("diets") or [],
        "nutrition": nutrition,
        "image_url": data.get("image") or "",
        "source_url": data.get("sourceUrl") or "",
    }
