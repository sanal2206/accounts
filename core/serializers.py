from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
 
from django.db import transaction
from core.models import User
from core.services.otp_service import OTPService


class RegisterSerializer(serializers.ModelSerializer):
    password=serializers.CharField(write_only=True,required=True,validators=[validate_password])
    confirm_password=serializers.CharField(write_only=True,required=True)

    class Meta:
        model=User
        fields=['id','username','email','country_code','phone','password','confirm_password']
        read_only_fields = ['id']
   


    def validate_phone(self, value):
        """Validate phone number format."""
        if value:
            # Remove common placeholder values
            value_lower = value.lower().strip()
            placeholder_values = ['string', 'null', 'none', 'undefined', 'test', 'example']
            if value_lower in placeholder_values:
                return None  # Treat as no phone provided
            
            # Basic validation: phone should contain digits
            if not any(char.isdigit() for char in value):
                raise serializers.ValidationError('Phone number must contain at least one digit.')
            
            # Remove common formatting characters and check if it's a valid length
            digits_only = ''.join(filter(str.isdigit, value))
            if len(digits_only) < 7:  # Minimum reasonable phone length
                raise serializers.ValidationError('Phone number appears to be invalid.')
        
        return value

    def validate_country_code(self, value):
        """Validate country code format."""
        if value:
            # Remove common placeholder values
            value_lower = value.lower().strip()
            placeholder_values = ['string', 'null', 'none', 'undefined', 'test', 'example']
            if value_lower in placeholder_values:
                return None  # Treat as no country code provided
        
        return value

    def validate(self, attrs):
        email = attrs.get('email')

        phone = attrs.get('phone')
        password = attrs.get('password')
        confirm_password = attrs.get('confirm_password')

        # Convert empty strings to None for email and phone
        if email == '':
            attrs['email'] = None
        if phone == '' or phone is None:
            attrs['phone'] = None

        # Ensure at least one contact method is provided
        if not attrs.get('email') and not attrs.get('phone'):
            raise serializers.ValidationError(
                {'contact': 'Either email or phone number is required.'}
            )

        # Check password match
        if password != confirm_password:
            raise serializers.ValidationError(
                {'password': 'Passwords do not match.'}
            )

        return attrs


    @transaction.atomic
    def create(self,validated_data):
        #remove confirm password from the validated data
        validated_data.pop('confirm_password')

        #normalize email/phone to lowercase
        email=validated_data.get('email')
 
        phone=validated_data.get('phone')

        if email:
            validated_data['email']=email.lower()
        if phone:
            # Do not lowercase phone numbers (may contain + or formatting)
            validated_data['phone']=phone

        #create user
        user=User.objects.create_user(**validated_data,is_verified=False)


        # Schedule OTP send after DB commit to avoid sending before user is persisted
        transaction.on_commit(lambda: OTPService.generate(user))
        
        return user 


    
class VerifyOTPSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(required=True)
    otp = serializers.CharField(max_length=6, required=True)
 

    
class ResendOTPSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(required=True)
  
class ForgotPasswordSerializer(serializers.Serializer):
    email=serializers.EmailField(required=True)

    def validate(self,attrs):
        email=attrs.get('email')
        # Normalize email to lowercase
        if email:
            email = email.lower()
            attrs['email'] = email
        
        if not User.objects.filter(email=email).exists():
            raise serializers.ValidationError('User with this email does not exist')
        
        attrs['user']=User.objects.get(email=email)

        return attrs
        
    

class ResetPasswordSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(required=True)
    otp = serializers.CharField(max_length=6, required=True)
    new_password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        new_password = attrs.get('new_password')
        confirm_password = attrs.get('confirm_password')

        # Check password match
        if new_password != confirm_password:
            raise serializers.ValidationError(
                {'password': 'Passwords do not match.'}
            )

        return attrs
    







    