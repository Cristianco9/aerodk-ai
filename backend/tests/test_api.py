from django.test import TestCase
from rest_framework.exceptions import NotAuthenticated, ValidationError
from rest_framework.test import APIClient

from core.exception_handlers import api_exception_handler


class ApiIndexTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_versioned_api_index_is_public_and_identifies_version(self):
        response = self.client.get("/api/v1/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"name": "AeroDK AI API", "version": "v1"})

    def test_health_endpoint_checks_database(self):
        response = self.client.get("/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "ok"})


class ApiExceptionHandlerTests(TestCase):
    def test_validation_errors_use_standard_envelope(self):
        response = api_exception_handler(
            ValidationError({"name": ["This field is required."]}),
            {"request": None},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "invalid")
        self.assertEqual(response.data["error"]["message"], "The request could not be processed.")
        self.assertEqual(response.data["error"]["details"]["name"][0], "This field is required.")

    def test_authentication_errors_preserve_http_status_and_message(self):
        response = api_exception_handler(NotAuthenticated(), {"request": None})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data["error"]["code"], "not_authenticated")
        self.assertIn("authentication credentials", response.data["error"]["message"].lower())
        self.assertIsNone(response.data["error"]["details"])
