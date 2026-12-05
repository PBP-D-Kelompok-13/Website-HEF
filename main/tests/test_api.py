from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase


User = get_user_model()


class ApiEndpointTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="apiuser",
            email="apiuser@example.com",
            password="CurrentPass123!",
            date_of_birth=date(2000, 4, 22),
        )
        self.token = Token.objects.create(user=self.user)
        self.auth_headers = {"HTTP_AUTHORIZATION": f"Token {self.token.key}"}

    def url(self, name):
        return reverse(f"api:{name}")

    def test_registration_creates_user_and_returns_public_profile(self):
        response = self.client.post(
            self.url("api_register"),
            {
                "username": "newuser",
                "email": "new@example.com",
                "date_of_birth": "2001-05-20",
                "password": "StrongPass123!",
                "password2": "StrongPass123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["username"], "newuser")
        self.assertNotIn("password", response.data)
        created_user = User.objects.get(username="newuser")
        self.assertTrue(created_user.check_password("StrongPass123!"))

    def test_registration_rejects_invalid_payload_and_future_birth_date(self):
        response = self.client.post(
            self.url("api_register"),
            {
                "username": "newuser",
                "email": "apiuser@example.com",
                "date_of_birth": (timezone.localdate() + timedelta(days=1)).isoformat(),
                "password": "StrongPass123!",
                "password2": "different",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(User.objects.count(), 1)

    def test_registration_rejects_mismatched_and_weak_passwords(self):
        valid_profile = {
            "username": "newuser",
            "email": "new@example.com",
            "date_of_birth": "2001-05-20",
        }
        mismatch = self.client.post(
            self.url("api_register"),
            {
                **valid_profile,
                "password": "StrongPass123!",
                "password2": "DifferentPass456!",
            },
            format="json",
        )
        weak_password = self.client.post(
            self.url("api_register"),
            {**valid_profile, "password": "123", "password2": "123"},
            format="json",
        )

        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(weak_password.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_profile_requires_authentication(self):
        response = self.client.get(self.url("user_details"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_profile_returns_current_user_details(self):
        response = self.client.get(self.url("user_details"), **self.auth_headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {
            "id": self.user.id,
            "username": "apiuser",
            "email": "apiuser@example.com",
            "date_of_birth": "2000-04-22",
        })

    def test_patch_profile_updates_only_provided_fields(self):
        response = self.client.patch(
            self.url("user_details"),
            {"username": "renamed", "date_of_birth": "2002-06-01"},
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "renamed")
        self.assertEqual(self.user.email, "apiuser@example.com")
        self.assertEqual(self.user.date_of_birth, date(2002, 6, 1))

    def test_patch_profile_accepts_own_email_and_a_new_unique_email(self):
        unchanged_email = self.client.patch(
            self.url("user_details"),
            {"email": "apiuser@example.com"},
            format="json",
            **self.auth_headers,
        )
        changed_email = self.client.patch(
            self.url("user_details"),
            {"email": "updated@example.com"},
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(unchanged_email.status_code, status.HTTP_200_OK)
        self.assertEqual(changed_email.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "updated@example.com")

    def test_patch_profile_rejects_duplicate_email_and_future_birth_date(self):
        User.objects.create_user(
            username="otheruser",
            email="other@example.com",
            password="OtherPass123!",
            date_of_birth=date(1999, 1, 1),
        )

        duplicate_email = self.client.patch(
            self.url("user_details"),
            {"email": "OTHER@example.com"},
            format="json",
            **self.auth_headers,
        )
        future_birth_date = self.client.patch(
            self.url("user_details"),
            {"date_of_birth": (timezone.localdate() + timedelta(days=1)).isoformat()},
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(duplicate_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(future_birth_date.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_profile_removes_user(self):
        user_id = self.user.id

        response = self.client.delete(self.url("user_details"), **self.auth_headers)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(id=user_id).exists())

    def test_logout_deletes_token(self):
        response = self.client.post(self.url("api_logout"), **self.auth_headers)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Token.objects.filter(user=self.user).exists())

    def test_logout_requires_authentication(self):
        response = self.client.post(self.url("api_logout"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_token_authentication_returns_token_for_valid_credentials(self):
        response = self.client.post(
            self.url("api_token_auth"),
            {"username": "apiuser", "password": "CurrentPass123!"},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["token"], self.token.key)

    def test_token_authentication_rejects_invalid_credentials(self):
        response = self.client.post(
            self.url("api_token_auth"),
            {"username": "apiuser", "password": "wrong"},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_change_password_updates_password(self):
        response = self.client.post(
            self.url("api_change_password"),
            {
                "old_password": "CurrentPass123!",
                "new_password": "ReplacementPass456!",
                "new_password2": "ReplacementPass456!",
            },
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("ReplacementPass456!"))

    def test_change_password_rejects_wrong_old_password(self):
        response = self.client.post(
            self.url("api_change_password"),
            {
                "old_password": "wrong-password",
                "new_password": "ReplacementPass456!",
                "new_password2": "ReplacementPass456!",
            },
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("CurrentPass123!"))

    def test_change_password_rejects_mismatch_and_weak_password(self):
        mismatch = self.client.post(
            self.url("api_change_password"),
            {
                "old_password": "CurrentPass123!",
                "new_password": "ReplacementPass456!",
                "new_password2": "DifferentPass789!",
            },
            format="json",
            **self.auth_headers,
        )
        weak_password = self.client.post(
            self.url("api_change_password"),
            {
                "old_password": "CurrentPass123!",
                "new_password": "123",
                "new_password2": "123",
            },
            format="json",
            **self.auth_headers,
        )

        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(weak_password.status_code, status.HTTP_400_BAD_REQUEST)

    def test_change_password_requires_authentication(self):
        response = self.client.post(
            self.url("api_change_password"),
            {
                "old_password": "CurrentPass123!",
                "new_password": "ReplacementPass456!",
                "new_password2": "ReplacementPass456!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deactivate_account_disables_user_and_revokes_token(self):
        response = self.client.post(
            self.url("api_deactivate_account"), **self.auth_headers
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertFalse(Token.objects.filter(user=self.user).exists())

    def test_deactivate_account_requires_authentication(self):
        response = self.client.post(self.url("api_deactivate_account"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_reactivate_account_enables_matching_inactive_user(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            self.url("api_reactivate_account"),
            {"email": "APIUSER@example.com", "password": "CurrentPass123!"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_reactivate_account_rejects_unknown_active_and_wrong_credentials(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        unknown_user = self.client.post(
            self.url("api_reactivate_account"),
            {"email": "missing@example.com", "password": "CurrentPass123!"},
            format="json",
        )
        wrong_password = self.client.post(
            self.url("api_reactivate_account"),
            {"email": "apiuser@example.com", "password": "wrong"},
            format="json",
        )
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        already_active = self.client.post(
            self.url("api_reactivate_account"),
            {"email": "apiuser@example.com", "password": "CurrentPass123!"},
            format="json",
        )

        self.assertEqual(unknown_user.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(wrong_password.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(already_active.status_code, status.HTTP_400_BAD_REQUEST)

