from django.utils.dateparse import parse_date, parse_datetime
from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated
from auditlogs.models import AuditLog
from auditlogs.serializers import AuditLogSerializer


class AuditLogViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Read-only ViewSet for AuditLog records with actor and date range filtering.
    """

    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = AuditLog.objects.select_related('actor').all()

        actor_id = self.request.query_params.get('actor')
        if actor_id:
            qs = qs.filter(actor_id=actor_id)

        date_from = self.request.query_params.get('from')
        if date_from:
            dt = parse_datetime(date_from) or parse_date(date_from)
            if dt:
                qs = qs.filter(timestamp__gte=dt)

        date_to = self.request.query_params.get('to')
        if date_to:
            dt = parse_datetime(date_to)
            if dt:
                qs = qs.filter(timestamp__lte=dt)
            else:
                d = parse_date(date_to)
                if d:
                    qs = qs.filter(timestamp__date__lte=d)

        return qs
