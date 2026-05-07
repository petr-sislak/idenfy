from unittest.mock import Mock, patch

from django.test import TestCase
from model_bakery import baker
from requests import HTTPError, Response

from rmis.idenfy.api_client import IdenfyAPI, IdenfyAPIError, IdenfyConnectionError
from rmis.idenfy.constants import IdenfyStatus


class IdenfyAPITestCase(TestCase):
    def setUp(self):
        self.api = IdenfyAPI()
        self.customer = baker.make("core.Customer", email="test@vista.cz", first_name="John", last_name="Doe")

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_kyc_token_success(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": "Token created",
            "authToken": "test_auth_token",
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "clientId": str(self.customer.id),
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = self.api.get_kyc_token(
            customer_intern_id=self.customer.id,
            customer_first_name=self.customer.first_name,
            customer_last_name=self.customer.last_name,
        )

        self.assertEqual(result.auth_token, "test_auth_token")
        self.assertEqual(result.scan_ref, "123e4567-e89b-12d3-a456-426614174000")
        self.assertEqual(result.client_id, str(self.customer.id))
        mock_post.assert_called_once()

        # Verify the payload structure
        call_kwargs = mock_post.call_args[1]
        payload = call_kwargs["json"]
        self.assertEqual(payload["clientId"], str(self.customer.id))
        self.assertEqual(payload["firstName"], "John")
        self.assertEqual(payload["lastName"], "Doe")
        self.assertIn("callbackUrl", payload)

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_kyc_token_http_error(self, mock_post):
        mock_response = Mock(spec=Response)
        mock_response.status_code = 400
        mock_response.text = "Bad request"

        def raise_for_status():
            raise HTTPError(response=mock_response)

        mock_response.raise_for_status = raise_for_status
        mock_post.return_value = mock_response

        with self.assertRaises(IdenfyAPIError):
            self.api.get_kyc_token(
                customer_intern_id=self.customer.id,
                customer_first_name=self.customer.first_name,
                customer_last_name=self.customer.last_name,
            )

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_status_success(self, mock_post):
        """Test get_status with simple status string (not nested)"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "clientId": "12345",
            "status": "APPROVED",  # Simple string, not nested object
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = self.api.get_status("123e4567-e89b-12d3-a456-426614174000")

        self.assertEqual(result.status, IdenfyStatus.APPROVED)
        self.assertEqual(result.scan_ref, "123e4567-e89b-12d3-a456-426614174000")

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_status_denied(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {"scanRef": "123e4567-e89b-12d3-a456-426614174000", "status": "DENIED"}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = self.api.get_status("123e4567-e89b-12d3-a456-426614174000")

        self.assertEqual(result.status, IdenfyStatus.DENIED)

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_status_review(self, mock_post):
        """Test status mapping for REVIEW"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "status": "REVIEWING",  # Alternative status name
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = self.api.get_status("123e4567-e89b-12d3-a456-426614174000")

        self.assertEqual(result.status, IdenfyStatus.REVIEW)

    @patch("rmis.idenfy.utils.send_verification_request_email")
    @patch("rmis.core.sms.send")
    @patch("rmis.idenfy.api_client.requests.post")
    def test_request_user_validation(self, mock_post, mock_sms, mock_email):
        mock_response = Mock()
        mock_response.json.return_value = {
            "message": "Token created",
            "authToken": "test_auth_token",
            "scanRef": "123e4567-e89b-12d3-a456-426614174000",
            "clientId": str(self.customer.id),
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        mock_sms.return_value = True

        result = self.api.request_user_validation(self.customer)

        self.assertIn("test_auth_token", result)

        from rmis.idenfy.models import IdenfyVerification

        verification = IdenfyVerification.objects.get(customer=self.customer)
        self.assertEqual(verification.status, IdenfyStatus.CREATED)
        self.assertEqual(verification.auth_token, "test_auth_token")
        self.assertEqual(str(verification.scan_ref), "123e4567-e89b-12d3-a456-426614174000")

        # Verify SMS was sent
        mock_sms.assert_called_once()

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_status_connection_error(self, mock_post):
        """Test connection error handling"""
        mock_post.side_effect = ConnectionError("Network error")

        with self.assertRaises(IdenfyConnectionError):
            self.api.get_status("123e4567-e89b-12d3-a456-426614174000")

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_and_save_verification_protocol_success(self, mock_post):
        verification = baker.make(
            "idenfy.IdenfyVerification", customer=self.customer, scan_ref="123e4567-e89b-12d3-a456-426614174000"
        )
        # Mock the PDF response
        mock_response = Mock()
        mock_response.content = b"%PDF-1.4 fake pdf data"
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = self.api.get_and_save_verification_protocol(
            scan_ref=str(verification.scan_ref), customer=self.customer
        )
        self.assertTrue(result)
        verification.refresh_from_db()
        self.assertTrue(verification.protocol_pdf)
        self.assertTrue(verification.protocol_pdf.url.endswith(".pdf"))

    @patch("rmis.idenfy.api_client.requests.post")
    def test_get_and_save_verification_protocol_verification_not_found(self, mock_post):
        # Mock the PDF response
        mock_response = Mock()
        mock_response.content = b"%PDF-1.4 fake pdf data"
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        result = self.api.get_and_save_verification_protocol(
            scan_ref="00000000-0000-0000-0000-000000000000", customer=self.customer
        )
        self.assertFalse(result)
