import logging

from rmis.core.mailer import send
from rmis.core.models import Customer

logger = logging.getLogger(__name__)


def send_verification_request_email(customer: Customer, verification_link: str):

    successfuly_send = send(
        to=[customer.email],
        subject="Výzva k OVĚŘENÍ IDENTITY",
        template="verification_request",
        context={
            "verification_link": verification_link,
        },
    )

    if successfuly_send:
        logger.info("Verification request was sent to {} ({}).".format(customer.email, customer.get_full_name()))
    else:
        logger.warning(
            "Failed to send verification request to {} ({}).".format(customer.email, customer.get_full_name())
        )
