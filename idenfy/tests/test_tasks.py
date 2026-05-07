from unittest.mock import Mock, patch

from django.test import TestCase
from model_bakery import baker

from rmis.idenfy.constants import IdenfyStatus
from rmis.idenfy.tasks import save_verification_data, sync_idenfy_status, update_customer_verification_status


class IdenfyTasksTestCase(TestCase):
    def setUp(self):
        self.customer = baker.make("core.Customer", email="test@vista.cz", is_verified=False)
        self.verification = baker.make(
            "idenfy.IdenfyVerification",
            customer=self.customer,
            status=IdenfyStatus.CREATED,
            scan_ref="123e4567-e89b-12d3-a456-426614174000",
        )

    @patch("rmis.idenfy.tasks.IdenfyAPI")
    @patch("rmis.idenfy.tasks.update_customer_verification_status.delay")
    def test_sync_idenfy_status_approved(self, mock_update_task, mock_api_class):
        mock_api = mock_api_class.return_value
        mock_status_response = Mock()
        mock_status_response.status = IdenfyStatus.APPROVED
        mock_api.get_status.return_value = mock_status_response

        sync_idenfy_status(str(self.verification.scan_ref))

        self.verification.refresh_from_db()
        self.assertEqual(self.verification.status, IdenfyStatus.APPROVED)
        mock_update_task.assert_called_once_with(str(self.verification.scan_ref))
        mock_api.get_status.assert_called_once_with(scan_ref=str(self.verification.scan_ref))

    @patch("rmis.idenfy.tasks.IdenfyAPI")
    @patch("rmis.idenfy.tasks.update_customer_verification_status.delay")
    def test_sync_idenfy_status_denied(self, mock_update_task, mock_api_class):
        mock_api = mock_api_class.return_value
        mock_status_response = Mock()
        mock_status_response.status = IdenfyStatus.DENIED
        mock_api.get_status.return_value = mock_status_response

        sync_idenfy_status(str(self.verification.scan_ref))

        self.verification.refresh_from_db()
        self.assertEqual(self.verification.status, IdenfyStatus.DENIED)
        # Should not call update_customer_verification_status for DENIED
        mock_update_task.assert_not_called()

    @patch("rmis.idenfy.tasks.IdenfyAPI")
    @patch("rmis.idenfy.tasks.update_customer_verification_status.delay")
    def test_sync_idenfy_status_review(self, mock_update_task, mock_api_class):
        mock_api = mock_api_class.return_value
        mock_status_response = Mock()
        mock_status_response.status = IdenfyStatus.REVIEW
        mock_api.get_status.return_value = mock_status_response

        sync_idenfy_status(str(self.verification.scan_ref))

        self.verification.refresh_from_db()
        self.assertEqual(self.verification.status, IdenfyStatus.REVIEW)
        mock_update_task.assert_not_called()

    def test_update_customer_verification_status_approved(self):
        self.verification.status = IdenfyStatus.APPROVED
        self.verification.save()

        update_customer_verification_status(str(self.verification.scan_ref))

        self.customer.refresh_from_db()
        self.assertTrue(self.customer.is_verified)

    def test_update_customer_verification_status_not_approved(self):
        self.verification.status = IdenfyStatus.REVIEW
        self.verification.save()

        update_customer_verification_status(str(self.verification.scan_ref))

        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_verified)

    def test_update_customer_verification_status_denied(self):
        self.verification.status = IdenfyStatus.DENIED
        self.verification.save()

        update_customer_verification_status(str(self.verification.scan_ref))

        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_verified)

    @patch("rmis.idenfy.tasks.requests.get")
    def test_save_verification_data_success(self, mock_get):
        # Mock image downloads
        mock_response = Mock()
        mock_response.content = b"fake_image_data"
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        save_verification_data(
            scan_ref=str(self.verification.scan_ref),
            doc_first_name="John",
            doc_last_name="Doe",
            doc_number="AA123456",
            doc_personal_code="1234567890",
            doc_expiry="2025-12-31",
            doc_dob="1990-01-01",
            email="test@example.com",
            email_verified=True,
            phone="+420123456789",
            phone_verified=True,
            front_url="http://example.com/front.jpg",
            back_url="http://example.com/back.jpg",
            face_url="http://example.com/face.jpg",
        )

        self.verification.refresh_from_db()
        self.assertEqual(self.verification.doc_first_name, "John")
        self.assertEqual(self.verification.doc_last_name, "Doe")
        self.assertEqual(self.verification.doc_number, "AA123456")
        self.assertEqual(self.verification.email, "test@example.com")
        self.assertTrue(self.verification.email_verified)
        self.assertEqual(self.verification.phone, "+420123456789")
        self.assertTrue(self.verification.phone_verified)

        # Verify images were saved
        self.assertTrue(self.verification.front_image)
        self.assertTrue(self.verification.back_image)
        self.assertTrue(self.verification.selfie_image)

        # Verify dates were parsed
        self.assertEqual(str(self.verification.doc_expiry), "2025-12-31")
        self.assertEqual(str(self.verification.doc_dob), "1990-01-01")

    @patch("rmis.idenfy.tasks.requests.get")
    def test_save_verification_data_without_images(self, mock_get):
        """Test saving data without image URLs"""
        save_verification_data(
            scan_ref=str(self.verification.scan_ref),
            doc_first_name="John",
            doc_last_name="Doe",
            email="test@example.com",
            email_verified=False,
        )

        self.verification.refresh_from_db()
        self.assertEqual(self.verification.doc_first_name, "John")
        self.assertEqual(self.verification.email, "test@example.com")
        self.assertFalse(self.verification.email_verified)

        # Verify images were not downloaded
        mock_get.assert_not_called()
