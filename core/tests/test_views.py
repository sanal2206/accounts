from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()


class RegisterViewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("register")
        self.payload = {
            "username": "viewtester",
            "email": "ViewTester@example.com",
            "country_code": "+1",
            "phone": "15551234567",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
        }

    def test_requires_contact_method(self):
        data = {
            "username": "novalidcontact",
            "password": "StrongPass123!",
            "confirm_password": "StrongPass123!",
        }
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_successful(self):
        with patch("core.serializers.transaction.on_commit") as mock_on_commit, patch(
            "core.serializers.OTPService.generate"
        ) as mock_generate:
            mock_on_commit.side_effect = lambda func: func()

            response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("user", response.data)
        user = User.objects.get(email="viewtester@example.com")
        mock_generate.assert_called_once_with(user)


class VerifyOTPViewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("verify-otp")
        self.user = User.objects.create_user(
            email="verify@example.com", password="StrongPass123!", username="verifyuser"
        )

    def test_missing_fields_returns_400(self):
        response = self.client.post(self.url, {"user_id": str(self.user.id)}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_uuid_returns_400(self):
        response = self.client.post(self.url, {"user_id": "invalid", "otp": "123456"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("core.views.OTPService.verify", return_value=True)
    def test_verify_success(self, mock_verify):
        response = self.client.post(
            self.url, {"user_id": str(self.user.id), "otp": "123456"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_verify.assert_called_once()

    @patch("core.views.OTPService.verify", return_value=False)
    def test_verify_invalid_otp(self, mock_verify):
        response = self.client.post(
            self.url, {"user_id": str(self.user.id), "otp": "123456"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        mock_verify.assert_called_once()


class ResendOTPViewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("resend-otp")
        self.user = User.objects.create_user(
            email="resend@example.com", password="StrongPass123!", username="resender"
        )

    def test_missing_user_id_returns_400(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cooldown_enforced(self):
        self.user.last_otp_sent_at = timezone.now()
        self.user.save(update_fields=["last_otp_sent_at"])

        response = self.client.post(self.url, {"user_id": str(self.user.id)}, format="json")
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_resend_success(self):
        with patch("core.views.transaction.on_commit") as mock_on_commit, patch(
            "core.views.OTPService.generate"
        ) as mock_generate:
            mock_on_commit.side_effect = lambda func: func()

            response = self.client.post(self.url, {"user_id": str(self.user.id)}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        mock_generate.assert_called_once_with(self.user)


class ForgotPasswordViewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("forgot-password")
        self.user = User.objects.create_user(
            email="forgot@example.com", password="StrongPass123!", username="forgotter"
        )

    def test_unknown_email_returns_error(self):
        response = self.client.post(self.url, {"email": "missing@example.com"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_respects_cooldown(self):
        self.user.last_otp_sent_at = timezone.now()
        self.user.save(update_fields=["last_otp_sent_at"])

        response = self.client.post(self.url, {"email": self.user.email}, format="json")
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_forgot_password_schedules_otp(self):
        with patch("core.views.transaction.on_commit") as mock_on_commit, patch(
            "core.views.OTPService.generate"
        ) as mock_generate:
            mock_on_commit.side_effect = lambda func: func()

            response = self.client.post(self.url, {"email": self.user.email}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user_id"], str(self.user.id))
        mock_generate.assert_called_once_with(self.user)


class ResetPasswordViewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("reset-password")
        self.user = User.objects.create_user(
            email="reset@example.com", password="StrongPass123!", username="resetuser"
        )

    def test_invalid_uuid_returns_400(self):
        payload = {
            "user_id": "invalid",
            "otp": "123456",
            "new_password": "NewStrongPass123!",
            "confirm_password": "NewStrongPass123!",
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    @patch("core.views.OTPService.verify", return_value=False)
    def test_invalid_otp_returns_400(self, mock_verify):
        payload = {
            "user_id": str(self.user.id),
            "otp": "000000",
            "new_password": "NewStrongPass123!",
            "confirm_password": "NewStrongPass123!",
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        mock_verify.assert_called_once()

    @patch("core.views.OTPService.verify", return_value=True)
    def test_reset_password_success(self, mock_verify):
        payload = {
            "user_id": str(self.user.id),
            "otp": "123456",
            "new_password": "NewStrongPass123!",
            "confirm_password": "NewStrongPass123!",
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewStrongPass123!"))
        self.assertIsNone(self.user.otp)
        self.assertIsNone(self.user.otp_created_at)
        self.assertFalse(self.user.otp_verified)
        self.assertEqual(self.user.otp_attempts, 0)
        mock_verify.assert_called_once()


class LogoutViewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("logout")
        self.user = User.objects.create_user(
            email="logout@example.com", password="StrongPass123!", username="logoutuser"
        )
        refresh = RefreshToken.for_user(self.user)
        self.refresh_token = str(refresh)
        self.access_token = str(refresh.access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.access_token}")

    def test_logout_success(self):
        response = self.client.post(self.url, {"refresh": self.refresh_token}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("message", response.data)

    def test_missing_refresh_token_returns_400(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_refresh_token_returns_400(self):
        response = self.client.post(self.url, {"refresh": "invalid"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

