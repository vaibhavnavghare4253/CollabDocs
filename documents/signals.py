from django.db.models.signals import post_save
from django.dispatch import receiver
from auditlogs.models import AuditLog
from documents.models import Document


@receiver(post_save, sender=Document, dispatch_uid='document_post_save_audit_log')
def log_document_save(sender, instance, created, **kwargs):
    """
    Create an AuditLog entry whenever a Document is created or updated.
    Uses created / instance._state.adding to distinguish creation from updates.
    """
    action = 'created' if (created or instance._state.adding) else 'updated'
    actor = getattr(instance, '_updated_by', None) or instance.created_by
    AuditLog.objects.create(
        actor=actor,
        action=action,
        model_name='Document',
        object_id=str(instance.id),
    )
