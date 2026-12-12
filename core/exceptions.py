from django.core.exceptions import ObjectDoesNotExist, ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """
    Custom DRF exception handler that ensures consistent JSON error responses
    for IntegrityError (409), ObjectDoesNotExist (404), and Django ValidationError (400).
    """
    response = exception_handler(exc, context)
    if response is not None:
        return response

    if isinstance(exc, IntegrityError):
        return Response(
            {
                'error': 'Conflict',
                'detail': 'A database integrity conflict occurred (e.g., duplicate record).',
            },
            status=status.HTTP_409_CONFLICT,
        )

    if isinstance(exc, ObjectDoesNotExist):
        return Response(
            {
                'error': 'Not Found',
                'detail': str(exc) or 'Requested resource was not found.',
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, 'message_dict') else exc.messages
        return Response(
            {
                'error': 'Validation Error',
                'detail': detail,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    return None
