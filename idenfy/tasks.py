import logging
from datetime import datetime

import requests
from celery import shared_task
from django.core.files.base import ContentFile
from django.db import transaction

from rmis.core.models import Customer
from rmis.idenfy.api_client import IdenfyAPI, IdenfyError
from rmis.idenfy.constants import IdenfyStatus
from rmis.idenfy.models import IdenfyVerification

logger = logging.getLogger(__name__)


def _download_image(url: str) -> ContentFile:
    """Download image from URL and return as ContentFile"""
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return ContentFile(response.content)
    except Exception as error:
        logger.error(f"Failed to download image from {url}: {str(error)}", exc_info=True)
        raise


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def sync_idenfy_status(self, scan_ref: str):
    logger.info(f"Starting status sync for scan_ref: {scan_ref}")

    api = IdenfyAPI()

    try:
        status_response = api.get_status(scan_ref=scan_ref)

        with transaction.atomic():
            try:
                verification = IdenfyVerification.objects.select_for_update().get(scan_ref=scan_ref)
                old_status = verification.status
                verification.status = status_response.status
                verification.save()

                logger.info(
                    f"Status updated successfully for scan_ref: {scan_ref}",
                    extra={
                        "old_status": old_status,
                        "new_status": status_response.status,
                    },
                )

                if status_response.status == IdenfyStatus.APPROVED:
                    update_customer_verification_status.delay(scan_ref)

            except IdenfyVerification.DoesNotExist:
                logger.error(f"IdenfyVerification not found for scan_ref: {scan_ref}")
                return

    except IdenfyError as error:
        logger.error(f"Idenfy API error while syncing status for scan_ref: {scan_ref}: {str(error)}", exc_info=True)
        raise self.retry(exc=error)

    except Exception as error:
        logger.error(f"Unexpected error while syncing status for scan_ref: {scan_ref}: {str(error)}", exc_info=True)
        raise


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def save_verification_data(
    self,
    scan_ref: str,
    doc_first_name: str = None,
    doc_last_name: str = None,
    doc_number: str = None,
    doc_personal_code: str = None,
    doc_expiry: str = None,
    doc_dob: str = None,
    email: str = None,
    email_verified: bool = False,
    phone: str = None,
    phone_verified: bool = False,
    front_url: str = None,
    back_url: str = None,
    face_url: str = None,
):
    logger.info(f"Saving verification data for scan_ref: {scan_ref}")

    try:
        with transaction.atomic():
            verification = IdenfyVerification.objects.select_for_update().get(scan_ref=scan_ref)

            verification.doc_first_name = doc_first_name
            verification.doc_last_name = doc_last_name
            verification.doc_number = doc_number
            verification.doc_personal_code = doc_personal_code

            verification.email = email
            verification.email_verified = email_verified
            verification.phone = phone
            verification.phone_verified = phone_verified

            # dates
            if doc_expiry:
                try:
                    verification.doc_expiry = datetime.strptime(doc_expiry, "%Y-%m-%d").date()
                except ValueError:
                    logger.warning(f"Invalid doc_expiry format: {doc_expiry}")

            if doc_dob:
                try:
                    verification.doc_dob = datetime.strptime(doc_dob, "%Y-%m-%d").date()
                except ValueError:
                    logger.warning(f"Invalid doc_dob format: {doc_dob}")

            # download images
            if front_url:
                try:
                    front_content = _download_image(front_url)
                    verification.front_image.save(f"{scan_ref}_front.png", front_content, save=False)
                    logger.info(f"Front image saved for scan_ref: {scan_ref}")
                except Exception as error:
                    logger.error(f"Failed to save front image: {str(error)}", exc_info=True)

            if back_url:
                try:
                    back_content = _download_image(back_url)
                    verification.back_image.save(f"{scan_ref}_back.png", back_content, save=False)
                    logger.info(f"Back image saved for scan_ref: {scan_ref}")
                except Exception as error:
                    logger.error(f"Failed to save back image: {str(error)}", exc_info=True)

            if face_url:
                try:
                    face_content = _download_image(face_url)
                    verification.selfie_image.save(f"{scan_ref}_selfie.png", face_content, save=False)
                    logger.info(f"Selfie image saved for scan_ref: {scan_ref}")
                except Exception as error:
                    logger.error(f"Failed to save selfie image: {str(error)}", exc_info=True)

            verification.save()
            logger.info(f"Verification data successfully saved for scan_ref: {scan_ref}")

    except IdenfyVerification.DoesNotExist:
        logger.error(f"IdenfyVerification not found for scan_ref: {scan_ref}")
        raise

    except Exception as error:
        logger.error(f"Error saving verification data for scan_ref: {scan_ref}: {str(error)}", exc_info=True)
        raise self.retry(exc=error)


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def update_customer_verification_status(self, scan_ref: str):

    try:
        verification = IdenfyVerification.objects.select_related("customer").get(scan_ref=scan_ref)
        if verification.status == IdenfyStatus.APPROVED:
            customer: Customer = verification.customer
            customer.is_verified = True
            customer.save(update_fields=["is_verified"])
            logger.info(f"Customer verification status updated: {customer} - APPROVED")

            try:
                api = IdenfyAPI()
                api.get_and_save_verification_protocol(scan_ref, customer)
                logger.info(f"Verification protocol PDF fetched and saved for scan_ref: {scan_ref}")
            except Exception as e:
                logger.error(
                    f"Failed to fetch/save verification protocol PDF for scan_ref: {scan_ref} ({customer}): {e}",
                    exc_info=True,
                )

    except IdenfyVerification.DoesNotExist:
        logger.error(f"IdenfyVerification not found for scan_ref: {scan_ref}")
        raise
    except Exception as error:
        logger.error(
            f"Error updating customer verification status for scan_ref: {scan_ref}: {str(error)}", exc_info=True
        )
        raise self.retry(exc=error)
