from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from celery import shared_task
from twilio.rest import Client
 

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_email_otp(self, email, otp):
    """
    Sends OTP to user via email.
    Retries up to 3 times in case of failure.
    """
    try:
        subject = "Your OTP Code"
        message = f"""
        Hello User,

        Your One-Time Password (OTP) for verifying your account is:

        🔐 {otp}

        Please enter this code within 5 minutes to complete your verification.
        and do not share this code with anyone.

        Best regards,  
        Traderake 
        """
        from_email = settings.DEFAULT_FROM_EMAIL   
        send_mail(subject, message, from_email, [email])
    except Exception as e:
        # Retry in 1 minute if fails
        raise self.retry(exc=e)

         



@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_sms_otp(self, country_code,phone, otp):
    """
    Sends OTP to user via SMS using Twilio.
    Retries up to 3 times in case of failure.
    """
    try:
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
           
        full_number = f"+{country_code}{phone}" # Ensure country code is included
        message = client.messages.create(
            body=f"Your OTP code is: {otp}. It is valid for 5 minutes.",
            from_=settings.TWILIO_PHONE_NUMBER,
            to=full_number
        )
        return message.sid
    except Exception as e:
        raise self.retry(exc=e)
