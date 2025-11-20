import hashlib
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from core.services.otp_service import OTPService

User = get_user_model()


class OTPServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="service@example.com",
            password="StrongPass123!",
            username="otpservice",
        )

    @patch("core.services.otp_service.OTPService._send_otp_")
    def test_generate_sets_hashed_otp_and_sends_message(self, mock_send):
        otp = OTPService.generate(self.user)
        self.user.refresh_from_db()

        self.assertEqual(len(otp), 6)
        self.assertNotEqual(self.user.otp, otp)
        self.assertIsNotNone(self.user.otp_created_at)
        self.assertFalse(self.user.otp_verified)
        self.assertEqual(self.user.otp_attempts, 0)
        mock_send.assert_called_once_with(self.user, otp)

    def test_generate_enforces_resend_interval(self):
        self.user.last_otp_sent_at = timezone.now()
        self.user.save(update_fields=["last_otp_sent_at"])

        with self.assertRaises(ValidationError):
            OTPService.generate(self.user)

    def test_verify_success_updates_flags_and_attempts(self):
        otp = "654321"
        self.user.otp = hashlib.sha256(otp.encode()).hexdigest()
        self.user.otp_created_at = timezone.now()
        self.user.otp_attempts = 0
        self.user.save(
            update_fields=["otp", "otp_created_at", "otp_attempts", "otp_verified", "is_verified"]
        )

        result = OTPService.verify(self.user, otp)
        self.user.refresh_from_db()

        self.assertTrue(result)
        self.assertTrue(self.user.otp_verified)
        self.assertTrue(self.user.is_verified)
        self.assertGreaterEqual(self.user.otp_attempts, 1)

    def test_verify_returns_false_for_expired_otp(self):
        otp = "123456"
        self.user.otp = hashlib.sha256(otp.encode()).hexdigest()
        self.user.otp_created_at = timezone.now() - timedelta(minutes=OTPService.OTP_EXPIRY_MINUTES + 1)
        self.user.save(update_fields=["otp", "otp_created_at"])

        result = OTPService.verify(self.user, otp)
        self.assertFalse(result)

    def test_verify_returns_false_when_attempts_exceeded(self):
        self.user.otp = hashlib.sha256("123456".encode()).hexdigest()
        self.user.otp_created_at = timezone.now()
        self.user.otp_attempts = OTPService.MAX_OTP_ATTEMPTS
        self.user.save(update_fields=["otp", "otp_created_at", "otp_attempts"])

        result = OTPService.verify(self.user, "123456")
        self.assertFalse(result)

