from django.db import models
from model_utils.models import TimeStampedModel

from rmis.idenfy.constants import IdenfyStatus
from rmis.idenfy.helpers import (
    get_idenfy_back_path,
    get_idenfy_front_path,
    get_idenfy_selfie_path,
)


class IdenfyVerification(TimeStampedModel):
    customer = models.ForeignKey("core.Customer", on_delete=models.CASCADE)
    client_id = models.CharField(max_length=255)
    scan_ref = models.UUIDField(unique=True)
    auth_token = models.CharField(max_length=255)
    status = models.CharField(max_length=32, choices=IdenfyStatus.CHOICES, default=IdenfyStatus.CREATED)

    # Document data
    doc_first_name = models.CharField(max_length=255, blank=True, null=True)
    doc_last_name = models.CharField(max_length=255, blank=True, null=True)
    doc_number = models.CharField(max_length=100, blank=True, null=True)
    doc_personal_code = models.CharField(max_length=100, blank=True, null=True)
    doc_expiry = models.DateField(blank=True, null=True)
    doc_dob = models.DateField(blank=True, null=True)  # date of birth

    # Contact verification
    email = models.EmailField(blank=True, null=True)
    email_verified = models.BooleanField(default=False)
    phone = models.CharField(max_length=50, blank=True, null=True)
    phone_verified = models.BooleanField(default=False)

    # Document images
    front_image = models.ImageField(upload_to=get_idenfy_front_path, null=True, blank=True)
    back_image = models.ImageField(upload_to=get_idenfy_back_path, null=True, blank=True)
    selfie_image = models.ImageField(upload_to=get_idenfy_selfie_path, null=True, blank=True)

    # Verification protocol PDF
    protocol_pdf = models.FileField(
        upload_to="idenfy/protocols/",
        null=True,
        blank=True,
    )
