from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.serializers import (
    ForgotPasswordSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
)

User = get_user_model()


class RegisterSerializerTests(TestCase):
    def setUp(self):
        self.valid_payload = {
            "username": "regtester",
            "email": "RegTester@example.com",
            "country_code": "+1",
            "phone": "1234567890",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
        }

    def test_requires_email_or_phone(self):
        serializer = RegisterSerializer(
            data={
                "username": "missingcontact",
                "password": "StrongPass123!",
                "confirm_password": "StrongPass123!",
            }
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("contact", serializer.errors)

    def test_password_mismatch(self):
        payload = {**self.valid_payload, "confirm_password": "Mismatch123!"}
        serializer = RegisterSerializer(data=payload)

        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

    @patch("core.serializers.OTPService.generate")
    @patch("core.serializers.transaction.on_commit")
    def test_create_normalizes_email_and_triggers_otp(self, mock_on_commit, mock_generate):
        mock_on_commit.side_effect = lambda func: func()

        serializer = RegisterSerializer(data=self.valid_payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)

        user = serializer.save()
        self.assertEqual(user.email, "regtester@example.com")
        self.assertEqual(user.phone, self.valid_payload["phone"])

        mock_on_commit.assert_called_once()
        mock_generate.assert_called_once_with(user)

    def test_validate_phone_placeholder_returns_none(self):
        serializer = RegisterSerializer()
        self.assertIsNone(serializer.validate_phone("string"))


class ForgotPasswordSerializerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="existing@example.com",
            password="StrongPass123!",
            username="forgotuser",
        )

    def test_validate_lowercases_email_and_attaches_user(self):
        serializer = ForgotPasswordSerializer(data={"email": "Existing@Example.COM"})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["email"], "existing@example.com")
        self.assertEqual(serializer.validated_data["user"], self.user)

    def test_validate_raises_for_unknown_email(self):
        serializer = ForgotPasswordSerializer(data={"email": "missing@example.com"})

        self.assertFalse(serializer.is_valid())
        self.assertIn("non_field_errors", serializer.errors)


class ResetPasswordSerializerTests(TestCase):
    def test_password_mismatch(self):
        serializer = ResetPasswordSerializer(
            data={
                "user_id": "123e4567-e89b-12d3-a456-426614174000",
                "otp": "123456",
                "new_password": "StrongPass123!",
                "confirm_password": "Mismatch123!",
            }
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

