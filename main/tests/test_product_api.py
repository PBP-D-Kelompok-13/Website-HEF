from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from main.models import Bookmark
from main.tests.factories import make_product, make_user


class ProductListAPITests(APITestCase):
    def setUp(self):
        self.user = make_user("discoverapi")
        self.token = Token.objects.create(user=self.user)
        self.auth = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        self.p_b = make_product(
            barcode="3000000000002",
            name="Berry Snack",
            brand="EcoBite",
            category="Snacks",
            eco_grade="b",
            nutri_grade="c",
        )
        self.p_a = make_product(
            barcode="3000000000001",
            name="Almond Drink",
            brand="GreenFields",
            category="Beverages",
            eco_grade="a",
            nutri_grade="a",
        )
        self.p_unknown = make_product(
            barcode="3000000000003",
            name="Mystery Item",
            category="Other",
            eco_grade="",
            nutri_grade="",
        )
        Bookmark.objects.create(user=self.user, product=self.p_b)

    def test_list_returns_paginated_products_sorted_by_eco_grade(self):
        r = self.client.get("/api/v1/products/")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["count"], 3)
        codes = [item["barcode"] for item in r.data["results"]]
        self.assertEqual(codes, ["3000000000001", "3000000000002", "3000000000003"])

    def test_list_filters_by_query_category_grades_and_saved(self):
        r = self.client.get("/api/v1/products/", {"q": "GreenFields"})
        self.assertEqual([i["barcode"] for i in r.data["results"]], ["3000000000001"])

        r = self.client.get("/api/v1/products/", {"category": "Snacks", "eco": "b"})
        self.assertEqual([i["barcode"] for i in r.data["results"]], ["3000000000002"])

        r_guest = self.client.get("/api/v1/products/", {"saved": "1"})
        self.assertEqual(r_guest.data["count"], 3)
        self.assertTrue(all(not i["is_saved"] for i in r_guest.data["results"]))

        r_auth = self.client.get("/api/v1/products/", {"saved": "1"}, **self.auth)
        self.assertEqual([i["barcode"] for i in r_auth.data["results"]], ["3000000000002"])
        self.assertTrue(r_auth.data["results"][0]["is_saved"])

    def test_list_paginates_beyond_six_items(self):
        for idx in range(5):
            make_product(barcode=f"300000000010{idx}", name=f"Extra {idx}")
        r1 = self.client.get("/api/v1/products/")
        self.assertEqual(r1.data["count"], 8)
        self.assertEqual(len(r1.data["results"]), 6)
        self.assertIsNotNone(r1.data["next"])

        r2 = self.client.get("/api/v1/products/", {"page": 2})
        self.assertEqual(len(r2.data["results"]), 2)
        self.assertIsNone(r2.data["next"])


class ProductDetailAPITests(APITestCase):
    def setUp(self):
        self.owner = make_user("ownerapi")
        self.other = make_user("otherapi")
        self.owner_token = Token.objects.create(user=self.owner)
        self.other_token = Token.objects.create(user=self.other)
        self.product = make_product(
            barcode="3017620422003",
            name="Oat Milk Organic",
            brand="GreenFields",
            category="Beverages",
            labels="Organic, Vegan",
            eco_grade="a",
            nutri_grade="b",
            nova_group=2,
            sugars_100g=4.2,
            sugars_level="low",
            calories_100g=46.0,
            co2_kg=0.9,
            co2_agriculture=0.6,
            co2_processing=0.3,
            origin="Sweden",
            packaging="Carton",
            ingredients="Water, oats 10%",
            allergens="Oats",
            created_by=self.owner,
        )

    def test_unknown_barcode_returns_404(self):
        r = self.client.get("/api/v1/products/99999999/")
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

    def test_guest_receives_scores_without_gated_breakdown(self):
        r = self.client.get(f"/api/v1/products/{self.product.barcode}/")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["name"], "Oat Milk Organic")
        self.assertEqual(r.data["eco_grade"], "a")
        self.assertEqual(r.data["nutri_grade"], "b")
        self.assertIsNone(r.data["sugars_100g"])
        self.assertEqual(r.data["ingredients"], "")
        self.assertEqual(r.data["co2_parts"], [])
        self.assertFalse(r.data["can_manage"])

    def test_authenticated_user_receives_full_breakdown_and_manage_flag(self):
        r_other = self.client.get(
            f"/api/v1/products/{self.product.barcode}/",
            HTTP_AUTHORIZATION=f"Token {self.other_token.key}",
        )
        self.assertEqual(r_other.status_code, status.HTTP_200_OK)
        self.assertEqual(r_other.data["sugars_100g"], 4.2)
        self.assertEqual(r_other.data["ingredients"], "Water, oats 10%")
        self.assertEqual(len(r_other.data["co2_parts"]), 2)
        self.assertFalse(r_other.data["can_manage"])

        r_owner = self.client.get(
            f"/api/v1/products/{self.product.barcode}/",
            HTTP_AUTHORIZATION=f"Token {self.owner_token.key}",
        )
        self.assertTrue(r_owner.data["can_manage"])


from unittest.mock import patch


class ProductLookupAPITests(APITestCase):
    def setUp(self):
        self.user = make_user("scannerapi")
        self.token = Token.objects.create(user=self.user)
        self.auth = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

    @patch("main.product_api_views.fetch_and_save_product")
    def test_invalid_barcode_returns_400_without_calling_off(self, mock_fetch):
        r = self.client.post("/api/v1/products/lookup/12ab/", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        mock_fetch.assert_not_called()

    @patch("main.product_api_views.fetch_and_save_product")
    def test_existing_product_is_returned_from_cache_without_calling_off(self, mock_fetch):
        existing = make_product(barcode="3017620422003", name="Cached Oat Milk")
        r = self.client.post(f"/api/v1/products/lookup/{existing.barcode}/")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["name"], "Cached Oat Milk")
        mock_fetch.assert_not_called()

    @patch("main.product_api_views.fetch_and_save_product")
    def test_guest_cannot_import_new_barcode_from_off(self, mock_fetch):
        r = self.client.post("/api/v1/products/lookup/3017620422003/")
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)
        mock_fetch.assert_not_called()

    @patch("main.product_api_views.fetch_and_save_product")
    def test_authenticated_lookup_imports_from_off_or_returns_404(self, mock_fetch):
        imported = make_product(
            barcode="3017620422003",
            name="OFF Oat Milk",
            created_by=self.user,
        )
        imported.delete()

        def _fake_import(barcode, user=None):
            return make_product(
                barcode=barcode,
                name="OFF Oat Milk",
                created_by=user,
            )

        mock_fetch.side_effect = _fake_import
        r = self.client.post("/api/v1/products/lookup/3017620422003/", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r.data["name"], "OFF Oat Milk")
        self.assertTrue(r.data["can_manage"])

        mock_fetch.side_effect = None
        mock_fetch.return_value = None
        r_missing = self.client.post(
            "/api/v1/products/lookup/9999999999999/", **self.auth
        )
        self.assertEqual(r_missing.status_code, status.HTTP_404_NOT_FOUND)


class ProductBookmarkToggleAPITests(APITestCase):
    def setUp(self):
        self.user = make_user("bookmarkerapi")
        self.token = Token.objects.create(user=self.user)
        self.auth = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}
        self.product = make_product(barcode="3017620422003", name="Oat Milk Zed")

    def test_guest_cannot_toggle_bookmark(self):
        r = self.client.post(f"/api/v1/products/{self.product.barcode}/bookmark/")
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Bookmark.objects.count(), 0)

    def test_unknown_product_bookmark_returns_404(self):
        r = self.client.post("/api/v1/products/99999999/bookmark/", **self.auth)
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

    def test_authenticated_user_toggles_bookmark_on_and_off(self):
        url = f"/api/v1/products/{self.product.barcode}/bookmark/"
        r1 = self.client.post(url, **self.auth)
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertTrue(r1.data["saved"])
        self.assertEqual(r1.data["message"], "Saved Oat Milk Zed.")
        self.assertTrue(
            Bookmark.objects.filter(user=self.user, product=self.product).exists()
        )

        r2 = self.client.post(url, **self.auth)
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertFalse(r2.data["saved"])
        self.assertEqual(r2.data["message"], "Removed Oat Milk Zed from saved.")
        self.assertEqual(Bookmark.objects.count(), 0)



class ProductCrudAPITests(APITestCase):
    def setUp(self):
        self.owner = make_user("crudowner")
        self.stranger = make_user("crudstranger")
        self.staff = make_user("crudstaff", is_staff=True)
        self.owner_auth = {
            "HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.owner).key}"
        }
        self.stranger_auth = {
            "HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.stranger).key}"
        }
        self.staff_auth = {
            "HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.staff).key}"
        }

    def test_create_requires_auth_and_validates_barcode(self):
        payload = {
            "barcode": "2000000099999",
            "name": "Home Granola",
            "category": "Breakfast",
            "eco_grade": "b",
        }
        r_guest = self.client.post("/api/v1/products/", payload, format="json")
        self.assertEqual(r_guest.status_code, status.HTTP_401_UNAUTHORIZED)

        r_bad = self.client.post(
            "/api/v1/products/",
            {**payload, "barcode": "12ab"},
            format="json",
            **self.owner_auth,
        )
        self.assertEqual(r_bad.status_code, status.HTTP_400_BAD_REQUEST)

        r_ok = self.client.post(
            "/api/v1/products/", payload, format="json", **self.owner_auth
        )
        self.assertEqual(r_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r_ok.data["name"], "Home Granola")
        self.assertTrue(r_ok.data["can_manage"])

        r_dup = self.client.post(
            "/api/v1/products/", payload, format="json", **self.owner_auth
        )
        self.assertEqual(r_dup.status_code, status.HTTP_400_BAD_REQUEST)

    def test_stranger_cannot_patch_or_delete_product(self):
        product = make_product(
            barcode="2000000088888", name="Original", created_by=self.owner
        )
        url = f"/api/v1/products/{product.barcode}/"

        r_patch = self.client.patch(
            url, {"name": "Hacked"}, format="json", **self.stranger_auth
        )
        self.assertEqual(r_patch.status_code, status.HTTP_403_FORBIDDEN)

        r_del = self.client.delete(url, **self.stranger_auth)
        self.assertEqual(r_del.status_code, status.HTTP_403_FORBIDDEN)
        product.refresh_from_db()
        self.assertEqual(product.name, "Original")

    def test_owner_updates_with_immutable_barcode_and_staff_can_delete(self):
        product = make_product(
            barcode="2000000077777", name="Old Name", created_by=self.owner
        )
        url = f"/api/v1/products/{product.barcode}/"

        r_patch = self.client.patch(
            url,
            {"name": "Updated Name", "barcode": "9999999999999"},
            format="json",
            **self.owner_auth,
        )
        self.assertEqual(r_patch.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertEqual(product.name, "Updated Name")
        self.assertEqual(product.barcode, "2000000077777")

        r_del = self.client.delete(url, **self.staff_auth)
        self.assertEqual(r_del.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            product.__class__.objects.filter(pk=product.pk).exists()
        )
