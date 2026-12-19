from rest_framework import status
from rest_framework.exceptions import APIException


class StoreProfileRequired(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Complete your store profile before adding products."
    default_code = "store_profile_required"
