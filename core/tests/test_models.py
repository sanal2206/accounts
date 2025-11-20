from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db.utils import IntegrityError

User = get_user_model()

class UserModelTests(TestCase):

    def test_create_user_with_email_successful(self):
        """Test creating a regular user with an email and password."""
        email = "test@example.com"
        password = "password123"
        user = User.objects.create_user(email=email, password=password)

        self.assertEqual(user.email, email)
        self.assertTrue(user.check_password(password))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_verified)
        self.assertEqual(user.role, User.Role.USER) # Default role

    def test_create_user_raises_error_without_email(self):
        """Test that creating a user without an email raises a ValueError."""
        with self.assertRaises(ValueError):
            User.objects.create_user(email=None, password="password123")
        
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="password123")

    def test_create_superuser_successful(self):
        """Test creating a superuser."""
        email = "admin@example.com"
        password = "adminpassword"
        user = User.objects.create_superuser(email=email, password=password)

        self.assertEqual(user.email, email)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_verified)
        self.assertEqual(user.role, User.Role.USER) # Superuser might still have default role unless specified, checking default behavior

    def test_create_user_with_roles(self):
        """Test creating users with specific roles (Analyst, Admin, User)."""
        # Analyst
        analyst = User.objects.create_user(
            email="analyst@example.com",
            password="password",
            role=User.Role.ANALYST,
            username="analyst_user",
        )
        self.assertEqual(analyst.role, User.Role.ANALYST)

        # Admin (Role, not is_staff/superuser)
        admin_role_user = User.objects.create_user(
            email="adminrole@example.com",
            password="password",
            role=User.Role.ADMIN,
            username="admin_user",
        )
        self.assertEqual(admin_role_user.role, User.Role.ADMIN)

    def test_email_normalization(self):
        """Test that the email is normalized."""
        email = "TEST@EXAMPLE.COM"
        user = User.objects.create_user(email=email, password="password")
        self.assertEqual(user.email, "TEST@example.com") # BaseUserManager normalizes domain part

    def test_duplicate_email_raises_error(self):
        """Test that creating a user with a duplicate email raises an IntegrityError."""
        email = "duplicate@example.com"
        User.objects.create_user(email=email, password="password")
        with self.assertRaises(IntegrityError):
            User.objects.create_user(email=email, password="password")

    def test_duplicate_phone_raises_error(self):
        """Test that creating a user with a duplicate phone raises an IntegrityError."""
        phone = "1234567890"
        User.objects.create_user(email="u1@example.com", password="password", phone=phone)
        with self.assertRaises(IntegrityError):
            User.objects.create_user(email="u2@example.com", password="password", phone=phone)

    def test_string_representation(self):
        """Test the string representation of the user."""
        user = User.objects.create_user(email="strtest@example.com", password="password", username="strtest")
        self.assertEqual(str(user), f"strtest-{User.Role.USER}")
