from django.test import TestCase
from model_bakery import baker

from rmis.idenfy.constants import IdenfyStatus


class IdenfyVerificationTestCase(TestCase):
    def setUp(self):
        self.customer = baker.make("core.Customer", email="test@vista.cz")

    def test_create_verification(self):
        verification = baker.make(
            "idenfy.IdenfyVerification",
            customer=self.customer,
            client_id=str(self.customer.id),
            scan_ref="123e4567-e89b-12d3-a456-426614174000",
            auth_token="test_token",
            status=IdenfyStatus.CREATED,
        )

        self.assertEqual(verification.customer, self.customer)
        self.assertEqual(verification.status, IdenfyStatus.CREATED)
        self.assertEqual(verification.auth_token, "test_token")

    def test_verification_with_doc_data(self):
        verification = baker.make(
            "idenfy.IdenfyVerification",
            customer=self.customer,
            doc_first_name="John",
            doc_last_name="Doe",
            doc_number="AA123456",
            doc_personal_code="1234567890",
        )

        self.assertEqual(verification.doc_first_name, "John")
        self.assertEqual(verification.doc_last_name, "Doe")
        self.assertEqual(verification.doc_number, "AA123456")

    def test_verification_with_contact_data(self):
        verification = baker.make(
            "idenfy.IdenfyVerification",
            customer=self.customer,
            email="test@example.com",
            email_verified=True,
            phone="+420123456789",
            phone_verified=True,
        )

        self.assertEqual(verification.email, "test@example.com")
        self.assertTrue(verification.email_verified)
        self.assertEqual(verification.phone, "+420123456789")
        self.assertTrue(verification.phone_verified)
