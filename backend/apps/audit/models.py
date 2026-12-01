from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    """Append-only record of successful user-initiated security and data actions."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    event_type = models.CharField(max_length=64)
    target_type = models.CharField(max_length=100, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = [
            models.Index(fields=("actor", "-created_at"), name="audit_actor_created_idx"),
            models.Index(fields=("event_type", "-created_at"), name="audit_type_created_idx"),
        ]

    def __str__(self):
        return f"{self.event_type} ({self.created_at:%Y-%m-%d %H:%M:%S})"
