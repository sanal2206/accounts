import secrets, hashlib
import logging
from django.utils import timezone
from datetime import timedelta  
from core.models import User
from django.core.exceptions import ValidationError

class OTPService:

    OTP_EXPIRY_MINUTES = 5
    MAX_OTP_ATTEMPTS = 5
    RESEND_OTP_INTERVAL_SECONDS = 30


    @staticmethod
    def generate(user:User)->str:

        """Generate a new OTP and save hashed value to the user."""

        #check resend interval
        if (
            user.last_otp_sent_at
            and (timezone.now() - user.last_otp_sent_at).total_seconds()
            < OTPService.RESEND_OTP_INTERVAL_SECONDS
        ):
            raise ValidationError(
                "OTP resend requested too soon. Please wait before requesting again."
            )
        
        otp=str(secrets.randbelow(1000000)).zfill(6)
        otp_hash=hashlib.sha256(otp.encode()).hexdigest()

        user.otp=otp_hash
        user.otp_created_at=timezone.now()
        user.otp_verified=False
        user.last_otp_sent_at=timezone.now()
        user.otp_attempts=0
        user.save(update_fields=['otp','otp_created_at','otp_verified','last_otp_sent_at','otp_attempts'])
        
        #send otp via email/SMS async
        OTPService._send_otp_(user,otp)

        return otp
    
    @staticmethod
    def verify(user:User,otp:str)->bool:
        """Verify the provided OTP against the stored hashed value."""
        if not user.otp or not user.otp_created_at:
            return False
        
        #check expiry
        if timezone.now()>user.otp_created_at+timedelta(minutes=OTPService.OTP_EXPIRY_MINUTES):
            return False
        
        #check maximum  attempts
        if user.otp_attempts>=OTPService.MAX_OTP_ATTEMPTS:
            return False
        
        #hash and compare
        hashed_otp=hashlib.sha256(otp.encode()).hexdigest()
        user.otp_attempts+=1
        user.save(update_fields=['otp_attempts'])

        if hashed_otp==user.otp:
            user.otp_verified=True
            user.otp_verified_at=timezone.now()
            user.is_verified=True
            user.save(update_fields=['otp_verified','otp_verified_at','is_verified'])

            return True
        return False
    

    @staticmethod
    def _is_valid_phone(phone: str) -> bool:
        """Check if phone number is valid (not a placeholder)."""
        if not phone:
            return False
        
        phone_lower = phone.lower().strip()
        placeholder_values = ['string', 'null', 'none', 'undefined', 'test', 'example']
        
        # Check if it's a placeholder
        if phone_lower in placeholder_values:
            return False
        
        # Check if it contains digits (basic validation)
        if not any(char.isdigit() for char in phone):
            return False
        
        # Check minimum length (at least 7 digits)
        digits_only = ''.join(filter(str.isdigit, phone))
        if len(digits_only) < 7:
            return False
        
        return True

    @staticmethod
    def _send_otp_(user:User,otp:str):
        """Decide whether to send OTP via SMS or Email."""
        try:
            # Validate phone first - if phone is valid, use SMS; otherwise fall back to email
            if OTPService._is_valid_phone(user.phone) and user.country_code:
                #send SMS (using Twilio)
                from core.tasks import send_sms_otp
                # Normalize country code (strip leading + if provided)
                country_code = (user.country_code or '').lstrip('+').strip()
                # Skip placeholder country codes
                if country_code.lower() not in ['string', 'null', 'none', 'undefined', 'test', 'example']:
                    send_sms_otp.delay(country_code, user.phone, otp) # type: ignore[attr-defined]
                    return
            
            # Fall back to email if phone is invalid or not provided
            if user.email:
                #send Email
                from core.tasks import send_email_otp
                send_email_otp.delay(user.email,otp) # type: ignore[attr-defined]
            else:
                logging.warning('Cannot send OTP: No valid email or phone for user %s', getattr(user, 'id', '<unknown>'))
        except Exception as e:
            logging.error('Error sending OTP for user %s: %s', getattr(user, 'id', '<unknown>'), str(e))
            # log error but do not raise to avoid blocking user creation
            