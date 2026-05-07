import logging
from urllib.parse import urljoin

import requests
from django.conf import settings
from django.db import transaction
from django.urls import reverse
from pydantic import ValidationError
from requests.auth import HTTPBasicAuth

from rmis.core import sms
from rmis.core.models import Customer
from rmis.idenfy.constants import IdenfyStatus
from rmis.idenfy.dto import KYCResponse, StatusResponse
from rmis.idenfy.models.idenfy_verification import IdenfyVerification

logger = logging.getLogger(__name__)


class IdenfyAPI:
    def __init__(self):
        self.api_key = settings.IDENFY_API_KEY
        self.secret_key = settings.IDENFY_SECRET_KEY
        self.base_url = settings.IDENFY_BASE_URL
        self.verification_base_url = settings.IDENFY_VERIFICATION_BASE_URL

    def get_kyc_token(
        self,
        customer_intern_id: int,
        customer_first_name: str,
        customer_last_name: str,
    ) -> KYCResponse:
        logger.info(
            "Requesting KYC token for customer {} {} (ID: {})".format(
                customer_first_name, customer_last_name, customer_intern_id
            )
        )
        url = urljoin(self.base_url, "token")

        callback_url = settings.WEB_URL + "/api" + reverse("api_idenfy_webhook", urlconf="rmis.api.urls")

        payload = {
            "clientId": str(customer_intern_id),
            "firstName": customer_first_name,
            "lastName": customer_last_name,
            "callbackUrl": callback_url,
            "verifyEmail": settings.IDENFY_REQUIRE_EMAIL_VERIFICATION,
            "verifyPhone": settings.IDENFY_REQUIRE_SMS_VERIFICATION,
        }

        logger.info(f"Idenfy token request payload: {payload}")

        try:
            response = requests.post(
                url=url,
                auth=HTTPBasicAuth(self.api_key, self.secret_key),
                json=payload,
                timeout=(3.05, 15),
            )
            response.raise_for_status()

        except requests.exceptions.HTTPError as error:
            resp = error.response
            logger.error(
                "Idenfy HTTP error",
                extra={
                    "status": resp.status_code if resp else None,
                    "body": resp.text if resp else None,
                },
            )
            raise IdenfyAPIError("Idenfy returned HTTP error") from error

        except requests.exceptions.RequestException as error:
            logger.error("Idenfy network error", exc_info=True)
            raise IdenfyConnectionError("Cannot reach Idenfy") from error

        try:
            data = response.json()
            return KYCResponse.model_validate(data)
        except ValidationError as error:
            logger.error(
                "Invalid KYC response structure",
                extra={"payload": data, "errors": error.errors()},
            )
            raise IdenfyAPIError("Invalid response from Idenfy") from error

    def get_status(self, scan_ref: str) -> StatusResponse:
        try:
            response = requests.post(
                url=self.base_url + "status",
                auth=HTTPBasicAuth(self.api_key, self.secret_key),
                json={"scanRef": scan_ref},
                timeout=(3.05, 15),
            )
            response.raise_for_status()
        except (requests.exceptions.ConnectionError, ConnectionError) as e:
            logger.error(f"Connection error while getting Idenfy status: {e}")
            raise IdenfyConnectionError(f"Failed to connect to Idenfy API: {e}")
        except requests.exceptions.HTTPError as error:
            resp = error.response
            logger.error(
                "Idenfy HTTP error",
                extra={
                    "status": resp.status_code if resp else None,
                    "body": resp.text if resp else None,
                },
            )
            raise IdenfyAPIError("Idenfy returned HTTP error") from error
        except requests.exceptions.RequestException as error:
            logger.error("Idenfy network error", exc_info=True)
            raise IdenfyConnectionError("Cannot reach Idenfy") from error

        try:
            data = response.json()
            return StatusResponse.model_validate(data)
        except ValidationError as error:
            logger.error(
                "Invalid Status response structure",
                extra={"payload": data, "errors": error.errors()},
            )
            raise IdenfyAPIError("Invalid response from Idenfy") from error

    @transaction.atomic
    def request_user_validation(self, customer: Customer) -> str:
        logger.info("Starting process of requesting validation")
        kyc = self.get_kyc_token(
            customer_intern_id=customer.id,
            customer_first_name=customer.first_name,
            customer_last_name=customer.last_name,
        )
        IdenfyVerification.objects.create(
            customer=customer,
            client_id=kyc.client_id,
            scan_ref=kyc.scan_ref,
            auth_token=kyc.auth_token,
            status=IdenfyStatus.CREATED,
        )
        try:
            tn = "verification_request"
            success = sms.send(customer, content=sms.content_from_template(template_name=tn), template_name=tn)
            logger.info(f"Verification SMS sent successfuly for customer {customer.id}: {success}")
        except Exception as error:
            logger.error(f"Failed to send verification SMS to customer {customer.id}: {error}", exc_info=True)
        return f"{self.verification_base_url}{kyc.auth_token}"

    def get_and_save_verification_protocol(self, scan_ref: str, customer: Customer) -> bool:
        """
        Fetches the verification protocol PDF from Idenfy and saves it to the IdenfyVerification model.
        Returns True if successful, False otherwise.
        """
        from django.core.files.base import ContentFile

        logger.info(
            "Requesting verification protocol for customer {} {} (ID: {})".format(
                customer.first_name, customer.last_name, customer.id
            ),
            extra={"scan_ref": scan_ref},
        )

        url = urljoin(self.base_url, "generate-pdf")

        try:
            response = requests.post(
                url=url,
                auth=HTTPBasicAuth(self.api_key, self.secret_key),
                json={"scanRef": scan_ref},
                timeout=(3.05, 15),
            )
            response.raise_for_status()
        except requests.exceptions.HTTPError as error:
            resp = error.response
            logger.error(
                "Idenfy HTTP error",
                extra={
                    "status": resp.status_code if resp else None,
                    "body": resp.text if resp else None,
                },
            )
            raise IdenfyAPIError("Idenfy returned HTTP error") from error
        except requests.exceptions.RequestException as error:
            logger.error("Idenfy network error", exc_info=True)
            raise IdenfyConnectionError("Cannot reach Idenfy") from error

        pdf_data = response.content
        filename = f"verification_{scan_ref}.pdf"

        try:
            verification = IdenfyVerification.objects.get(scan_ref=scan_ref, customer=customer)
        except IdenfyVerification.DoesNotExist:
            logger.error(f"IdenfyVerification not found for scan_ref={scan_ref} and customer={customer.id}")
            return False

        verification.protocol_pdf.save(filename, ContentFile(pdf_data))
        verification.save()
        logger.info(f"Verification protocol PDF saved for scan_ref={scan_ref} at {verification.protocol_pdf.url}")
        return True


class IdenfyError(Exception):
    pass


class IdenfyAPIError(IdenfyError):
    pass


class IdenfyConnectionError(IdenfyError):
    pass
