import logging
from dataclasses import dataclass
from typing import Optional

from rmis.api.serializers.idenfy_serializers import IdenfyWebhookSerializer

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    pass


@dataclass(frozen=True)
class IdenfyWebhookData:
    scan_ref: str
    client_id: Optional[str] = None
    status: Optional[str] = None
    is_final: bool = False

    # Document data
    doc_first_name: Optional[str] = None
    doc_last_name: Optional[str] = None
    doc_number: Optional[str] = None
    doc_personal_code: Optional[str] = None
    doc_expiry: Optional[str] = None
    doc_dob: Optional[str] = None

    # Contact verification
    email: Optional[str] = None
    email_verified: bool = False
    phone: Optional[str] = None
    phone_verified: bool = False

    # File urls
    front_url: Optional[str] = None
    back_url: Optional[str] = None
    face_url: Optional[str] = None


def _validate_personal_code(personal_code: str) -> str:
    if personal_code:
        return personal_code.replace("/", "")
    return personal_code


def _validate_name(name: Optional[str]) -> Optional[str]:
    if name:
        return name.capitalize()
    return name


def clean_webhook_data(request) -> IdenfyWebhookData:
    serializer = IdenfyWebhookSerializer(context={"request": request}, data=request.data)

    if not serializer.is_valid():
        logger.error("Invalid webhook data from Idenfy", extra={"errors": serializer.errors, "data": request.data})
        raise ValidationError(f"Invalid webhook data: {serializer.errors}")

    validated_data = serializer.validated_data
    scan_ref = str(validated_data["scanRef"])

    status_data = request.data.get("status")
    if status_data:
        if isinstance(status_data, dict):
            overall_status = status_data.get("overall")
        else:
            overall_status = status_data
    else:
        overall_status = None

    doc_data = validated_data.get("data", {}) or {}
    file_urls = validated_data.get("fileUrls", {}) or {}
    email_verification = validated_data.get("emailVerification", {}) or {}
    phone_verification = validated_data.get("phoneVerification", {}) or {}

    logger.info(
        "Idenfy webhook accepted",
        extra={
            "scan_ref": scan_ref,
            "client_id": validated_data.get("clientId"),
            "status": overall_status,
            "is_final": validated_data.get("final", False),
            "doc_data": doc_data,
            "file_urls": file_urls,
            "email_verification": email_verification,
            "phone_verification": phone_verification,
        },
    )

    return IdenfyWebhookData(
        scan_ref=scan_ref,
        client_id=validated_data.get("clientId"),
        status=overall_status,
        is_final=validated_data.get("final", False),
        doc_first_name=_validate_name(doc_data.get("orgFirstName")),
        doc_last_name=_validate_name(doc_data.get("orgLastName")),
        doc_number=doc_data.get("docNumber"),
        doc_personal_code=_validate_personal_code(doc_data.get("docPersonalCode")),
        doc_expiry=doc_data.get("docExpiry"),
        doc_dob=doc_data.get("docDob"),
        email=email_verification.get("email"),
        email_verified=email_verification.get("emailVerified", False),
        phone=phone_verification.get("phone"),
        phone_verified=phone_verification.get("phoneVerified", False),
        front_url=file_urls.get("FRONT"),
        back_url=file_urls.get("BACK"),
        face_url=file_urls.get("FACE"),
    )
