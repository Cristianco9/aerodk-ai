from apps.audit.models import AuditEvent


def record_event(*, actor, event_type: str, target=None, metadata: dict | None = None) -> AuditEvent:
    """Record a successful action. Callers must pass only explicitly approved metadata."""
    if not event_type or len(event_type) > 64:
        raise ValueError("Audit event type must contain 1 to 64 characters.")
    if metadata is not None and not isinstance(metadata, dict):
        raise TypeError("Audit metadata must be a dictionary.")

    target_type = target._meta.label_lower if target is not None else ""
    target_id = str(getattr(target, "public_id", target.pk))[:64] if target is not None else ""
    return AuditEvent.objects.create(
        actor=actor,
        event_type=event_type,
        target_type=target_type,
        target_id=target_id,
        metadata=metadata or {},
    )
