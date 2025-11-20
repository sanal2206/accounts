# Python Standard Library Imports
import logging
from uuid import UUID

# Django Imports
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator


 
# Third-Party Imports (DRF)
from rest_framework import generics, status, throttling
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError, InvalidToken



 
# Local Application Imports
from core.services.otp_service import OTPService
from .serializers import RegisterSerializer, VerifyOTPSerializer,ResendOTPSerializer,ResetPasswordSerializer,ForgotPasswordSerializer

User= get_user_model()

class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]

    
    queryset=User.objects.all()
    serializer_class=RegisterSerializer
    throttle_classes=[ScopedRateThrottle]
    throttle_scope='register'

    def create(self,request,*args,**kwargs):
        serializer=self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        
        self.perform_create(serializer)
        headers=self.get_success_headers(serializer.data)
        return Response({
            "user":serializer.data,
            "message":"User registered successfully. Please verify your account."
        },status=status.HTTP_201_CREATED,headers=headers)

    @transaction.atomic
    def perform_create(self,serializer):
        user=serializer.save()   

class VerifyOTPThrottle(throttling.UserRateThrottle):
    rate='5/minute'


logger = logging.getLogger(__name__)

class VerifyOTPView(generics.GenericAPIView):
    permission_classes = [AllowAny]

    serializer_class = VerifyOTPSerializer
    throttle_classes=[VerifyOTPThrottle]


    @transaction.atomic
    def post(self,request,*args,**kwargs):
        serializer=self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_id=request.data.get('user_id')
        otp=request.data.get('otp')

        if not user_id or not otp:
            return Response({"error":"user_id and otp are required."},status=status.HTTP_400_BAD_REQUEST)   
        
        # Validate UUID format
        try:
            UUID(str(user_id))
        except ValueError:
            return Response({"error": "Invalid user_id format."},
                            status=status.HTTP_400_BAD_REQUEST)
        
        user=get_object_or_404(User,id=user_id)

        try:
            #verify otp
            is_valid=OTPService.verify(user,otp)  # type: ignore[arg-type]
            if not is_valid:
                return Response({"error":"Invalid or expired OTP."},status=status.HTTP_400_BAD_REQUEST) 
            
            logger.info('OTP verified successfully for user %s', user.username)
            return Response({"message":"OTP verified successfully. Your account is now verified."},status=status.HTTP_200_OK)   
        except Exception as e:
            logger.error('Error verifying OTP for user %s: %s', user.username, str(e))
            return Response({"error":"An error occurred while verifying OTP."},status=status.HTTP_500_INTERNAL_SERVER_ERROR)



class ResendOTPView(APIView):
    permission_classes = [AllowAny]

    serializer_class = ResendOTPSerializer
    throttle_classes=[ScopedRateThrottle]
    throttle_scope='resend_otp'

    def post(self,request):
        user_id=request.data.get('user_id')

        if not user_id:
            return Response({"error":"user_id is required"},status=400)
        
        #get user
        try:
            user=User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"error":"User not found"},status=404)
        
        # Check cooldown using OTPService constant
        if user.last_otp_sent_at:
            diff = timezone.now() - user.last_otp_sent_at
            if diff.total_seconds() < OTPService.RESEND_OTP_INTERVAL_SECONDS:
                return Response({"error": "Please wait before resending OTP"}, status=429)

        # Schedule OTP generation/send after any surrounding transaction commits.
        # OTPService.generate will update last_otp_sent_at once the OTP is dispatched.
        transaction.on_commit(lambda: OTPService.generate(user))

        return Response({"message": "OTP resent successfully"})


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    serializer_class = ForgotPasswordSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'resend_otp'  # Reuse the same throttle as resend OTP

    @transaction.atomic
    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data['user']

        # Check cooldown using OTPService constant
        if user.last_otp_sent_at:
            diff = timezone.now() - user.last_otp_sent_at
            if diff.total_seconds() < OTPService.RESEND_OTP_INTERVAL_SECONDS:
                return Response(
                    {"error": "Please wait before requesting another OTP"}, 
                    status=status.HTTP_429_TOO_MANY_REQUESTS
                )

        # Schedule OTP generation/send after any surrounding transaction commits.
        # OTPService.generate will update last_otp_sent_at once the OTP is dispatched.
        transaction.on_commit(lambda: OTPService.generate(user))

        logger.info('Password reset OTP sent to user %s', user.username)
        return Response({
            "message": "OTP has been sent to your email. Please check your inbox.",
            "user_id": str(user.id)
        }, status=status.HTTP_200_OK)


class ResetPasswordThrottle(throttling.UserRateThrottle):
    rate = '5/minute'


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    serializer_class = ResetPasswordSerializer
    throttle_classes = [ResetPasswordThrottle]

    @transaction.atomic
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user_id = serializer.validated_data['user_id']
        otp = serializer.validated_data['otp']
        new_password = serializer.validated_data['new_password']

        # Validate UUID format
        try:
            UUID(str(user_id))
        except ValueError:
            return Response(
                {"error": "Invalid user_id format."},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = get_object_or_404(User, id=user_id)

        try:
            # Verify OTP
            is_valid = OTPService.verify(user, otp)  # type: ignore[arg-type]
            if not is_valid:
                return Response(
                    {"error": "Invalid or expired OTP."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Reset password
            user.set_password(new_password)
            user.save(update_fields=['password'])

            # Clear OTP after successful password reset
            user.otp = None
            user.otp_created_at = None
            user.otp_verified = False
            user.otp_attempts = 0
            user.save(update_fields=['otp', 'otp_created_at', 'otp_verified', 'otp_attempts'])

            logger.info('Password reset successfully for user %s', user.username)
            return Response({
                "message": "Password has been reset successfully. You can now login with your new password."
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error('Error resetting password for user %s: %s', user.username, str(e))
            return Response(
                {"error": "An error occurred while resetting password."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response(
                {"error": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except (TokenError, InvalidToken):
            return Response(
                {"error": "Invalid refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"message": "Logged out successfully."},
            status=status.HTTP_200_OK,
        )

 
        
 