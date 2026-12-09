from rest_framework.test import APITestCase

from main.tests.factories import make_product


class ComparisonAPITests(APITestCase):
    url = "/api/v1/comparisons/"

    def setUp(self):
        self.codes = ["3000000000003", "3000000000001", "3000000000002"]
        for code in self.codes:
            make_product(barcode=code, name=code, eco_grade="", nutri_grade="b")

    def test_preserves_order_and_missing_scores(self):
        for codes in (self.codes[:2], self.codes):
            response = self.client.get(self.url, {"barcode": codes})
            self.assertEqual(response.status_code, 200)
            rows = response.data["results"]
            self.assertEqual([row["barcode"] for row in rows], codes)
            self.assertEqual(rows[0]["eco_grade"], "")
            self.assertEqual(rows[0]["nutri_grade"], "b")

    def test_invalid_selection(self):
        for codes in ([], self.codes[:1], self.codes[:1] * 2, self.codes + ["4"]):
            with self.subTest(codes=codes):
                self.assertEqual(self.client.get(self.url, {"barcode": codes}).status_code, 400)

    def test_missing_product(self):
        response = self.client.get(self.url, {"barcode": [self.codes[0], "missing"]})
        self.assertEqual(response.status_code, 404)
