from datetime import date
from tempfile import TemporaryDirectory
from unittest.mock import patch

from requests import Timeout

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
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

    def author_payload(self):
        return {
            "title": "Roasted vegetables",
            "servings": 2,
            "ingredient_items": [{"name": "Carrot", "amount_g": "125.50"}],
        }

    @patch("main.recipe_api_views.analyze_with_spoonacular")
    def test_saves_draft_then_analyzes_and_can_return_to_draft(self, analyze):
        payload = self.author_payload()
        response = self.client.post(self.list_url, {**payload, "action": "draft"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data["is_draft"])
        analyze.assert_not_called()
        recipe = SavedRecipe.objects.get(pk=response.data["id"])
        self.assertEqual(recipe.user, self.owner)
        self.assertEqual(recipe.ingredients, "Carrot — 125.50 g")

        analyze.return_value = {"healthScore": 65, "diets": ["vegan"], "nutrition": {"nutrients": []}}
        response = self.client.patch(self.detail_url(recipe), {"action": "analyze"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data["is_draft"])
        self.assertEqual(response.json()["health_score"], 65)
        analyze.assert_called_once_with(
            title="Roasted vegetables", ingredients=["125.50 g Carrot"], instructions="", servings=2,
        )

        response = self.client.patch(self.detail_url(recipe), {"action": "draft", "servings": 4}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.json()["health_score"])
        self.assertEqual(response.data["nutrition"]["nutrients"], [])
        self.assertEqual(response.data["diets"], [])

    @patch("main.recipe_api_views.analyze_with_spoonacular", side_effect=Timeout)
    def test_provider_failure_and_invalid_rows_do_not_change_data(self, analyze):
        failed = self.client.patch(self.detail_url(self.recipe), {"title": "Unsaved"}, format="json")
        self.assertEqual(failed.status_code, 502)
        self.recipe.refresh_from_db()
        self.assertEqual(self.recipe.title, "Pasta")
        invalid = self.client.patch(
            self.detail_url(self.recipe), {"ingredient_items": [{"name": "Rice"}]}, format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("ingredient_items", invalid.data)
        self.assertEqual(analyze.call_count, 1)

    def test_owner_can_delete_and_cannot_edit_a_bookmark(self):
        response = self.client.patch(self.detail_url(self.bookmark), {"title": "Edit"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.delete(self.detail_url(self.private)).status_code, 404)
        self.assertEqual(self.client.delete(self.detail_url(self.bookmark)).status_code, 204)
        self.assertFalse(SavedRecipe.objects.filter(pk=self.bookmark.pk).exists())

    def test_accepts_multipart_draft_with_photo_and_validates_type(self):
        payload = {
            "title": "Photo draft",
            "servings": 1,
            "ingredient_items": '[{"name":"Apple","amount_g":"100.00"}]',
            "action": "draft",
        }
        bogus = SimpleUploadedFile("apple.jpg", b"not a photo", content_type="image/jpeg")
        rejected = self.client.post(self.list_url, {**payload, "photo": bogus}, format="multipart")
        self.assertEqual(rejected.status_code, 400)
        with TemporaryDirectory() as storage, override_settings(MEDIA_ROOT=storage):
            photo = SimpleUploadedFile("apple.jpg", b"\xff\xd8\xff\xe0sample", content_type="image/jpeg")
            response = self.client.post(self.list_url, {**payload, "photo": photo}, format="multipart")
            self.assertEqual(response.status_code, 201, response.data)
            self.assertTrue(response.data["image_url"].startswith("http://testserver/"))
            pk = response.data["id"]
            image_path = reverse("api:recipe_photo", kwargs={"pk": pk})
            self.assertTrue(response.data["image_url"].endswith(image_path))
            image_response = self.client.get(image_path)
            self.assertEqual(image_response.status_code, 200)
            self.assertEqual(image_response["Content-Type"], "image/jpeg")
            self.assertEqual(b"".join(image_response.streaming_content), b"\xff\xd8\xff\xe0sample")
            self.client.credentials()
            self.assertEqual(self.client.get(image_path).status_code, 401)
            self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
            cleared = self.client.patch(
                reverse("api:recipe_detail", kwargs={"pk": pk}), {"remove_photo": True}, format="json",
            )
            self.assertEqual(cleared.status_code, 200, cleared.data)
            self.assertIsNone(cleared.data["image_url"])

    @patch("main.recipe_api_views.analyze_with_spoonacular")
    def test_analysis_cannot_overwrite_a_concurrent_edit(self, analyze):
        def concurrent_edit(**kwargs):
            SavedRecipe.objects.filter(pk=self.recipe.pk).update(
                title="Concurrent edit", updated_at=timezone.now(),
            )
            return {"nutrition": {"nutrients": []}}

        analyze.side_effect = concurrent_edit
        response = self.client.patch(self.detail_url(self.recipe), {"title": "Old edit"}, format="json")
        self.assertEqual(response.status_code, 409)
        self.recipe.refresh_from_db()
        self.assertEqual(self.recipe.title, "Concurrent edit")

    @override_settings(CACHES={
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "recipe-rate-test"},
    })
    @patch("main.recipe_api_views.RecipeAnalysisThrottle.rate", "1/min")
    def test_rate_limits_recipe_writes_per_user(self):
        draft = {**self.author_payload(), "action": "draft"}
        self.assertEqual(self.client.post(self.list_url, draft, format="json").status_code, 201)
        limited = self.client.post(self.list_url, draft, format="json")
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited)
        other_token = Token.objects.create(user=self.other)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {other_token.key}")
        self.assertEqual(self.client.post(self.list_url, draft, format="json").status_code, 201)
