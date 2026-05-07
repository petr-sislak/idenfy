from django.test import TestCase
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from rmis.idenfy.constants import IdenfyStatus
from rmis.idenfy.logic.process_idenfy_webhook import ValidationError, clean_webhook_data


class IdenfyWebhookTestCase(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    def _make_request(self, data):
        """Helper to create a DRF Request with parsed data"""
        django_request = self.factory.post("/webhook/", content_type="application/json")
        drf_request = Request(django_request)
        drf_request._full_data = data
        return drf_request

    def test_clean_webhook_data_valid(self):
        data = {
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "clientId": "12345",
            "status": {"overall": IdenfyStatus.APPROVED, "suspicionReasons": [], "autoFace": "FACE_MATCH"},
            "final": True,
            "data": {
                "orgFirstName": "JOHN",
                "orgLastName": "DOE",
                "docFirstName": "JOHN",
                "docLastName": "DOE",
                "docNumber": "AA123456",
                "docPersonalCode": "1234567890",
                "docExpiry": "2025-12-31",
                "docDob": "1990-01-01",
            },
            "fileUrls": {
                "FRONT": "http://example.com/front.jpg",
                "BACK": "http://example.com/back.jpg",
                "FACE": "http://example.com/face.jpg",
            },
            "emailVerification": {"email": "test@example.com", "emailVerified": True},
            "phoneVerification": {"phone": "+420123456789", "phoneVerified": True},
        }

        request = self._make_request(data)
        result = clean_webhook_data(request)

        self.assertEqual(str(result.scan_ref), "123e4567-e89b-12d3-a456-426614174000")
        self.assertEqual(result.client_id, "12345")
        self.assertEqual(result.status, IdenfyStatus.APPROVED)
        self.assertTrue(result.is_final)
        self.assertEqual(result.doc_first_name, "John")
        self.assertEqual(result.doc_last_name, "Doe")
        self.assertEqual(result.doc_number, "AA123456")
        self.assertEqual(result.email, "test@example.com")
        self.assertTrue(result.email_verified)
        self.assertEqual(result.phone, "+420123456789")
        self.assertTrue(result.phone_verified)
        self.assertEqual(result.front_url, "http://example.com/front.jpg")

    def test_clean_webhook_data_minimal(self):
        data = {"scanRef": "123e4567-e89b-12d3-a456-426614174000", "status": {"overall": IdenfyStatus.IN_PROGRESS}}

        request = self._make_request(data)
        result = clean_webhook_data(request)

        self.assertEqual(str(result.scan_ref), "123e4567-e89b-12d3-a456-426614174000")
        self.assertEqual(result.status, IdenfyStatus.IN_PROGRESS)
        self.assertFalse(result.is_final)
        self.assertIsNone(result.doc_first_name)

    def test_clean_webhook_data_invalid_scan_ref(self):
        data = {"scanRef": "invalid-uuid", "status": {"overall": IdenfyStatus.APPROVED}}

        request = self._make_request(data)

        with self.assertRaises(ValidationError):
            clean_webhook_data(request)

    def test_clean_webhook_data_missing_scan_ref(self):
        data = {"status": {"overall": IdenfyStatus.APPROVED}}

        request = self._make_request(data)

        with self.assertRaises(ValidationError):
            clean_webhook_data(request)

    def test_clean_webhook_data_personal_code_with_slash(self):
        data = {
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "status": {"overall": IdenfyStatus.APPROVED},
            "data": {"docPersonalCode": "961202/5148"},
        }

        request = self._make_request(data)
        result = clean_webhook_data(request)

        self.assertEqual(result.doc_personal_code, "9612025148")

    def test_clean_webhook_data_name_capitalization(self):
        data = {
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "status": {"overall": IdenfyStatus.APPROVED},
            "data": {"orgFirstName": "PETR", "orgLastName": "SISLAK"},
        }

        request = self._make_request(data)
        result = clean_webhook_data(request)

        self.assertEqual(result.doc_first_name, "Petr")
        self.assertEqual(result.doc_last_name, "Sislak")

    def test_clean_webhook_data_production_like(self):
        """Test with production-like data structure"""
        data = {
            "final": True,
            "platform": "PC",
            "status": {
                "overall": "APPROVED",
                "suspicionReasons": [],
                "autoFace": "FACE_MATCH",
                "manualFace": "FACE_MATCH",
            },
            "data": {
                "docFirstName": "PETR",
                "docLastName": "SISLAK",
                "docNumber": "215489822",
                "docPersonalCode": "961202/5148",
                "docExpiry": "2033-03-10",
                "docDob": "1996-12-02",
                "orgFirstName": "PETR",
                "orgLastName": "ŠIŠLÁK",
            },
            "fileUrls": {
                "FRONT": "https://example.com/FRONT.png",
                "BACK": "https://example.com/BACK.png",
                "FACE": "https://example.com/FACE.png",
            },
            "scanRef": "6596a60c-220a-11f1-b09b-aaf782a03244",
            "clientId": "1156",
            "emailVerification": {"email": "petr.sislak@endevel.cz", "emailVerified": True},
            "phoneVerification": {"phone": "+420723551797", "phoneVerified": True},
        }

        request = self._make_request(data)
        result = clean_webhook_data(request)

        self.assertEqual(result.status, IdenfyStatus.APPROVED)
        self.assertTrue(result.is_final)
        self.assertEqual(result.doc_first_name, "Petr")
        self.assertEqual(result.doc_last_name, "Šišlák")
        self.assertEqual(result.doc_personal_code, "9612025148")
        self.assertEqual(result.email, "petr.sislak@endevel.cz")
        self.assertTrue(result.email_verified)

    def test_clean_webhook_data_null_nested_objects(self):
        """Test handling of null nested objects"""
        data = {
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "status": {"overall": IdenfyStatus.REVIEW},
            "data": None,
            "fileUrls": None,
            "emailVerification": None,
            "phoneVerification": None,
        }

        request = self._make_request(data)
        result = clean_webhook_data(request)

        self.assertEqual(result.status, IdenfyStatus.REVIEW)
        self.assertIsNone(result.doc_first_name)
        self.assertIsNone(result.email)
        self.assertFalse(result.email_verified)
