from datetime import date

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from main.models import SavedRecipe


class RecipeAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create(username="owner", email="owner@example.com", date_of_birth=date(2000, 1, 1))
        cls.other = users.create(username="other", email="other@example.com", date_of_birth=date(2000, 1, 1))
        cls.token = Token.objects.create(user=cls.owner)
        cls.recipe = SavedRecipe.objects.create(
            user=cls.owner, title="Pasta", ingredients="Tomato\nBasil", instructions="Stir\nServe",
        )
        cls.bookmark = SavedRecipe.objects.create(
            user=cls.owner, title="Apple salad", ingredients="Apple", source=SavedRecipe.Source.SPOONACULAR,
            spoonacular_id=12, health_score=82, nutrition={
                "nutrition": {"nutrients": [{"name": "Calories", "amount": 380, "unit": "kcal"}]},
                "analyzedInstructions": [{"steps": [{"step": "<b>Slice</b> the apple."}]}],
            },
        )
        cls.private = SavedRecipe.objects.create(user=cls.other, title="Private", ingredients="Rice")

    def setUp(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        self.list_url = reverse("api:recipe_list")

    def detail_url(self, recipe):
        return reverse("api:recipe_detail", kwargs={"pk": recipe.pk})

    def test_requires_login_and_hides_other_users_recipes(self):
        self.assertEqual(self.client.get(self.detail_url(self.private)).status_code, 404)
        self.client.credentials()
        self.assertEqual(self.client.get(self.list_url).status_code, 401)
        self.assertEqual(self.client.get(self.detail_url(self.recipe)).status_code, 401)

    def test_list_filters_sorts_and_paginates_owned_recipes(self):
        response = self.client.get(self.list_url, {"sort": "title", "limit": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(response.data["results"][0]["id"], self.bookmark.pk)
        self.assertIsNotNone(response.data["next"])
        filtered = self.client.get(self.list_url, {"query": "PASTA", "source": "own"})
        self.assertEqual([item["id"] for item in filtered.data["results"]], [self.recipe.pk])
        self.assertEqual(self.client.get(self.list_url, {"sort": "invalid"}).status_code, 400)

    def test_returns_legacy_ingredients_and_saved_spoonacular_analysis(self):
        own = self.client.get(self.detail_url(self.recipe)).json()
        self.assertEqual(own["ingredient_items"], [
            {"name": "Tomato", "amount_g": None}, {"name": "Basil", "amount_g": None},
        ])
        self.assertEqual(own["instruction_steps"], ["Stir", "Serve"])
        external = self.client.get(self.detail_url(self.bookmark)).json()
        self.assertEqual(external["health_score"], 82)
        self.assertEqual(external["nutrition"]["nutrients"][0]["amount"], 380)
        self.assertEqual(external["instruction_steps"], ["Slice the apple."])
