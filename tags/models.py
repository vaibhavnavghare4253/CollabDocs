import uuid
from django.db import models
from documents.models import Document


class Tag(models.Model):
    """Reusable tag that can be associated with multiple documents."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    documents = models.ManyToManyField(
        Document,
        related_name='tags',
        blank=True,
    )

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name
