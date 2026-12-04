from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


User = get_user_model()
PASSWORD = "R3d-Quasar!Drift-2026"


class AuthenticationApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def register(self, username="kelly-nova", email="kelly@example.org"):
        return self.client.post(
            "/api/v1/auth/register/",
            {
                "username": username,
                "email": email,
                "first_name": "Kelly",
                "last_name": "Nova",
                "role": "administrator",
                "password": PASSWORD,
                "password_confirm": PASSWORD,
            },
            format="json",
        )

    def login(self, username="kelly-nova"):
        return self.client.post(
            "/api/v1/auth/token/",
            {"username": username, "password": PASSWORD},
            format="json",
        )

    def test_registration_creates_user_without_returning_password(self):
        response = self.register()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["username"], "kelly-nova")
        self.assertEqual(response.data["role"], User.Role.STANDARD)
        self.assertNotIn("password", response.data)
        self.assertTrue(User.objects.filter(username="kelly-nova").exists())

    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post(
            "/api/v1/auth/register/",
            {
                "username": "kelly-nova",
                "email": "kelly@example.org",
                "password": PASSWORD,
                "password_confirm": "different-password",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("password_confirm", response.data["error"]["details"])
        self.assertFalse(User.objects.filter(username="kelly-nova").exists())

    def test_login_returns_tokens_and_profile_is_self_scoped(self):
        self.register()
        login_response = self.login()

        self.assertEqual(login_response.status_code, 200)
        self.assertIn("access", login_response.data)
        self.assertIn("refresh", login_response.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_response.data['access']}")
        profile_response = self.client.get("/api/v1/auth/profile/")

        self.assertEqual(profile_response.status_code, 200)
        self.assertEqual(profile_response.data["username"], "kelly-nova")

    def test_refresh_rotates_refresh_token_and_rejects_old_token(self):
        self.register()
        tokens = self.login().data

        response = self.client.post(
            "/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertNotEqual(response.data["refresh"], tokens["refresh"])
        old_token_response = self.client.post(
            "/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(old_token_response.status_code, 401)

    def test_logout_blacklists_only_authenticated_users_own_refresh_token(self):
        self.register()
        user = User.objects.get(username="kelly-nova")
        refresh = str(RefreshToken.for_user(user))
        access = str(RefreshToken(refresh).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        response = self.client.post("/api/v1/auth/logout/", {"refresh": refresh}, format="json")

        self.assertEqual(response.status_code, 204)
        refresh_response = self.client.post(
            "/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json"
        )
        self.assertEqual(refresh_response.status_code, 401)

    def test_logout_cannot_revoke_another_users_refresh_token(self):
        self.register()
        own_user = User.objects.get(username="kelly-nova")
        other_user = User.objects.create_user(
            username="another-user", email="other@example.org", password=PASSWORD
        )
        own_access = str(RefreshToken.for_user(own_user).access_token)
        other_refresh = str(RefreshToken.for_user(other_user))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {own_access}")

        logout_response = self.client.post(
            "/api/v1/auth/logout/", {"refresh": other_refresh}, format="json"
        )
        refresh_response = self.client.post(
            "/api/v1/auth/token/refresh/", {"refresh": other_refresh}, format="json"
        )

        self.assertEqual(logout_response.status_code, 403)
        self.assertEqual(refresh_response.status_code, 200)

    def test_profile_can_change_contact_fields_but_not_username(self):
        self.register()
        tokens = self.login().data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

        response = self.client.patch(
            "/api/v1/auth/profile/",
            {"email": "new-address@example.org", "username": "changed-name", "role": "administrator"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["email"], "new-address@example.org")
        self.assertEqual(response.data["username"], "kelly-nova")
        self.assertEqual(response.data["role"], User.Role.STANDARD)

    def test_profile_requires_authentication(self):
        response = self.client.get("/api/v1/auth/profile/")

        self.assertEqual(response.status_code, 401)
