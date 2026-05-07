from rest_framework import serializers

from rmis.idenfy.constants import IdenfyStatus


class IdenfyWebhookSerializer(serializers.Serializer):
    scanRef = serializers.UUIDField()
    clientId = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    status = serializers.SerializerMethodField()
    final = serializers.BooleanField(required=False)

    # document data from webhook
    data = serializers.DictField(required=False, allow_null=True)

    # file urls
    fileUrls = serializers.DictField(required=False, allow_null=True)

    # email and phone verification
    emailVerification = serializers.DictField(required=False, allow_null=True)
    phoneVerification = serializers.DictField(required=False, allow_null=True)

    def get_status(self, obj):
        if "status" in obj and isinstance(obj["status"], dict):
            overall_status = obj["status"].get("overall")
            if overall_status:
                return overall_status

        if "status" in obj and isinstance(obj["status"], str):
            return obj["status"]

        return None

    def validate_status(self, value):
        valid_statuses = [choice[0] for choice in IdenfyStatus.CHOICES]

        if value:
            value = value.upper().strip()

        if value not in valid_statuses:
            raise serializers.ValidationError(f"Neplatný status: {value}. Povolené hodnoty: {valid_statuses}")

        return value
