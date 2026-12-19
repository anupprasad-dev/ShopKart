from rest_framework import status
from rest_framework.exceptions import APIException


class BadRequest(APIException):
    """A 400 response whose body is {"detail": "<message>"}, which the frontend shows as is."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Invalid request."
    default_code = "bad_request"
