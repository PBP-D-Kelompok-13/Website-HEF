from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from requests import HTTPError, Response, Timeout
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from main.models import SavedRecipe


EXTERNAL_RECIPE = {
    "id": 78, "title": "Carrot soup", "readyInMinutes": 25, "servings": 3,
    "healthScore": 82, "diets": ["vegan"], "cuisines": ["mediterranean"],
    "summary": "<p>Carrot &amp; ginger soup</p>",
    "extendedIngredients": [{"name": "carrot", "amount": 200, "unit": "g", "original": "200 g carrots"}],
    "analyzedInstructions": [{"steps": [{"step": "Simmer."}]}],
    "nutrition": {
        "nutrients": [{"name": "Calories", "amount": 250, "unit": "kcal"}],
        "caloricBreakdown": {"percentCarbs": 70, "percentProtein": 10, "percentFat": 20},
    },
}


class RecipeDiscoveryAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create(username="reader", email="reader@example.com", date_of_birth=date(2000, 1, 1))
        cls.other = users.create(username="cook", email="cook@example.com", date_of_birth=date(2000, 1, 1))
        cls.token = Token.objects.create(user=cls.owner)
        cls.other_bookmark = SavedRecipe.objects.create(
            user=cls.other, source=SavedRecipe.Source.SPOONACULAR, spoonacular_id=78,
            title="Other user's bookmark", ingredients="Carrot",
        )

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        self.discover_url = reverse("api:recipe_discover")
        self.detail_url = reverse("api:recipe_spoonacular_detail", kwargs={"spoonacular_id": 78})
        self.save_url = reverse("api:recipe_spoonacular_save", kwargs={"spoonacular_id": 78})
        self.suggestions_url = reverse("api:recipe_ingredient_suggestions")

    @patch("main.recipe_discovery_api.search_spoonacular_recipes")
    def test_discover_filters_paginates_and_only_returns_own_bookmark(self, search):
        search.return_value = {"results": [EXTERNAL_RECIPE], "totalResults": 15}
        filters = {"query": "carrot", "diet": "vegan", "max_ready_time": 30, "offset": 6, "sort": "time"}
        result = self.client.get(self.discover_url, filters)
        self.assertEqual(result.status_code, 200, result.data)
        search.assert_called_once_with(
            query="carrot", diet="vegan", max_ready_time=30, offset=6, sort="time",
        )
        self.assertEqual(result.data["next_offset"], 12)
        self.assertIsNone(result.data["results"][0]["saved_id"])
        self.assertEqual(result.data["results"][0]["category"], "Mediterranean")

        owned = SavedRecipe.objects.create(
            user=self.owner, source=SavedRecipe.Source.SPOONACULAR, spoonacular_id=78,
            title="My bookmark", ingredients="Carrot",
        )
        marked = self.client.get(self.discover_url, {**filters, "offset": 12})
        self.assertEqual(marked.data["results"][0]["saved_id"], owned.pk)
        self.assertIsNone(marked.data["next_offset"])
        invalid = self.client.get(self.discover_url, {"offset": 1000, "diet": "all"})
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(search.call_count, 2)

    @patch("main.recipe_discovery_api.get_spoonacular_recipe", return_value=EXTERNAL_RECIPE)
    def test_detail_and_idempotent_bookmark_sync_with_website(self, provider):
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["description"], "Carrot & ginger soup")
        self.assertIsNone(response.data["saved_id"])
        self.assertEqual(response.data["nutrition"]["caloric_breakdown"]["carbs"], 70)

        created = self.client.post(self.save_url)
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["instruction_steps"], ["Simmer."])
        self.assertEqual(created.data["ingredient_items"][0]["original"], "200 g carrots")
        pk = created.data["id"]
        existing = self.client.post(self.save_url)
        self.assertEqual(existing.status_code, 200)
        self.assertEqual(existing.data["id"], pk)
        self.assertEqual(provider.call_count, 2)

        self.client.force_login(self.owner)
        website = self.client.get(reverse("main:recipe_detail", kwargs={"pk": pk}))
        self.assertContains(website, "Carrot soup")
        self.assertContains(website, "Simmer.")
        removed = self.client.delete(reverse("api:recipe_detail", kwargs={"pk": pk}))
        self.assertEqual(removed.status_code, 204)
        self.assertTrue(SavedRecipe.objects.filter(pk=self.other_bookmark.pk).exists())

    @patch("main.recipe_discovery_api.search_spoonacular_ingredients")
    def test_suggestions_skip_short_queries_and_normalize_provider_results(self, search):
        self.assertEqual(self.client.get(self.suggestions_url, {"query": "c"}).data, {"results": []})
        search.assert_not_called()
        search.return_value = [{"name": " carrot "}, {"name": ""}, {}, None]
        response = self.client.get(self.suggestions_url, {"query": "ca"})
        self.assertEqual(response.data, {"results": [{"name": "carrot"}]})

    @patch("main.recipe_discovery_api.get_spoonacular_recipe")
    def test_provider_404_and_outage_return_json_without_writing(self, provider):
        upstream = Response()
        upstream.status_code = 404
        provider.side_effect = HTTPError(response=upstream)
        self.assertEqual(self.client.get(self.detail_url).status_code, 404)

        provider.side_effect = Timeout
        response = self.client.post(self.save_url)
        self.assertEqual(response.status_code, 502)
        self.assertIn("detail", response.json())
        self.assertFalse(SavedRecipe.objects.filter(user=self.owner).exists())

    def test_discover_and_suggestions_require_authentication(self):
        self.client.credentials()
        for url in (self.discover_url, self.detail_url, self.suggestions_url):
            self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.post(self.save_url).status_code, 401)

    @patch("main.views.get_spoonacular_recipe", return_value=EXTERNAL_RECIPE)
    @patch("main.recipe_discovery_api.get_spoonacular_recipe", return_value=EXTERNAL_RECIPE)
    def test_bookmark_created_on_the_website_is_visible_to_the_api(self, api_provider, web_provider):
        self.client.force_login(self.owner)
        web_url = reverse("main:recipe_save_spoonacular", kwargs={"spoonacular_id": 78})
        self.assertEqual(self.client.post(web_url).status_code, 302)
        detail = self.client.get(self.detail_url)
        self.assertEqual(detail.status_code, 200)
        saved = SavedRecipe.objects.get(user=self.owner, spoonacular_id=78)
        self.assertEqual(detail.data["saved_id"], saved.pk)
        api_provider.assert_called_once()
        web_provider.assert_called_once()

    @patch("main.recipe_discovery_api.search_spoonacular_recipes")
    def test_pagination_stops_at_the_provider_offset_limit(self, search):
        search.return_value = {"results": [EXTERNAL_RECIPE], "totalResults": 5000}
        response = self.client.get(self.discover_url, {"offset": 900})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["next_offset"])
