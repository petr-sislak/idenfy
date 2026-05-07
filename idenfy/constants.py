class IdenfyStatus(object):
    CREATED = "CREATED"
    IN_PROGRESS = "IN_PROGRESS"
    APPROVED = "APPROVED"
    DENIED = "DENIED"
    REVIEW = "REVIEW"
    EXPIRED = "EXPIRED"
    FAILED = "FAILED"
    CHOICES = (
        (CREATED, "CREATED"),
        (IN_PROGRESS, "IN_PROGRESS"),
        (APPROVED, "APPROVED"),
        (DENIED, "DENIED"),
        (REVIEW, "REVIEW"),
        (EXPIRED, "EXPIRED"),
        (FAILED, "FAILED"),
    )
