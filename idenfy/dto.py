from pydantic import BaseModel, ConfigDict, Field, field_validator

from rmis.idenfy.constants import IdenfyStatus


class KYCResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
        frozen=True,
    )

    message: str
    auth_token: str = Field(alias="authToken")
    scan_ref: str = Field(alias="scanRef")
    client_id: str = Field(default=None, alias="clientId")


class StatusResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
        frozen=True,
    )

    scan_ref: str = Field(alias="scanRef")
    client_id: str = Field(default=None, alias="clientId")
    status: str

    @field_validator("status")
    @classmethod
    def map_status(cls, v: str) -> str:
        status = (v or "").upper().strip()

        match status:
            case "REVIEW" | "REVIEWING" | "IN_REVIEW" | "WAITING_FOR_REVIEW":
                return IdenfyStatus.REVIEW
            case "APPROVED":
                return IdenfyStatus.APPROVED
            case "DENIED":
                return IdenfyStatus.DENIED
            case "EXPIRED":
                return IdenfyStatus.EXPIRED
            case "FAILED" | "ERROR":
                return IdenfyStatus.FAILED
            case _:
                return IdenfyStatus.IN_PROGRESS
