# core/urls.py

from django.urls import path
from .views import ResendOTPView, RegisterView, VerifyOTPView, ForgotPasswordView, ResetPasswordView, LogoutView
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

urlpatterns = [
    # Authentication endpoints
    path('register/', RegisterView.as_view(), name='register'),  # User registration
    path('verify-otp/', VerifyOTPView.as_view(), name='verify-otp'),  # Verify OTP
    path('resend-otp/', ResendOTPView.as_view(), name='resend-otp'),  # Resend OTP

    # Password management endpoints
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),  # Forgot password
    path('reset-password/', ResetPasswordView.as_view(), name='reset-password'),  # Reset password

    # JWT Authentication endpoints
    path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),  # Obtain JWT token
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),  # Refresh JWT token
    path('auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),  # Verify JWT token

    # Logout endpoint (no need for 'api' prefix)
    path('logout/', LogoutView.as_view(), name='logout'),  # Logout user
]
