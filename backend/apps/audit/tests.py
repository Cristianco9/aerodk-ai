from django.contrib import admin
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient

from apps.audit.admin import AuditEventAdmin
from apps.audit.models import AuditEvent
from apps.audit.services import record_event
from apps.users.models import User


class AuditEventTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_user(username="audit-user", password="safe-password")

    def test_record_event_stores_actor_target_and_only_explicit_metadata(self):
        event = record_event(
            actor=self.actor,
            event_type="prediction.created",
            target=self.actor,
            metadata={"horizon_hours": 24},
        )

        self.assertEqual(event.actor, self.actor)
        self.assertEqual(event.target_type, "users.user")
        self.assertEqual(event.target_id, str(self.actor.pk))
        self.assertEqual(event.metadata, {"horizon_hours": 24})
        self.assertFalse(AuditEvent.objects.filter(metadata__contains={"password": "safe-password"}).exists())

    def test_audit_records_are_read_only_in_admin(self):
        model_admin = AuditEventAdmin(AuditEvent, admin.site)
        request = RequestFactory().get("/admin/audit/auditevent/")
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))

    def test_event_type_and_metadata_are_validated(self):
        with self.assertRaises(ValueError):
            record_event(actor=self.actor, event_type="", target=self.actor)
        with self.assertRaises(TypeError):
            record_event(actor=self.actor, event_type="account.updated", metadata=["email"])

    def test_registration_login_profile_update_and_logout_are_audited(self):
        client = APIClient()
        registration = client.post("/api/v1/auth/register/", {
            "username": "new-audit-user",
            "email": "new-audit-user@example.test",
            "password": "AeroDK-Unique-Password-2026!",
            "password_confirm": "AeroDK-Unique-Password-2026!",
        }, format="json")
        self.assertEqual(registration.status_code, 201, registration.data)
        user = User.objects.get(username="new-audit-user")

        login = client.post("/api/v1/auth/token/", {
            "username": "new-audit-user",
            "password": "AeroDK-Unique-Password-2026!",
        }, format="json")
        self.assertEqual(login.status_code, 200, login.data)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        profile = client.patch("/api/v1/auth/profile/", {"first_name": "Aero"}, format="json")
        self.assertEqual(profile.status_code, 200, profile.data)
        logout = client.post("/api/v1/auth/logout/", {"refresh": login.data["refresh"]}, format="json")
        self.assertEqual(logout.status_code, 204)

        events = list(AuditEvent.objects.filter(actor=user).order_by("event_type").values_list("event_type", flat=True))
        self.assertEqual(events, ["account.profile_updated", "account.registered", "auth.login", "auth.logout"])
        profile_event = AuditEvent.objects.get(actor=user, event_type="account.profile_updated")
        self.assertEqual(profile_event.metadata, {"changed_fields": ["first_name"]})
        self.assertNotIn("password", str(list(AuditEvent.objects.filter(actor=user).values("metadata"))))
