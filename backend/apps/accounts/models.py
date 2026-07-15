import secrets
import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class Institution(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    email_domain = models.CharField(max_length=100, unique=True, db_index=True)
    api_key = models.CharField(max_length=64, unique=True, db_index=True)
    lti_client_id = models.CharField(max_length=255, blank=True, null=True)
    lti_platform_url = models.CharField(max_length=500, blank=True, null=True)
    webhook_url = models.CharField(max_length=500, blank=True, null=True)
    webhook_secret = models.CharField(max_length=64, blank=True, null=True)
    review_deadline_hrs = models.PositiveIntegerField(default=48)
    retention_days = models.PositiveIntegerField(default=90)
    created_at = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'institutions'

    def save(self, *args, **kwargs):
        # Normalise domain — strip leading @ if admin accidentally typed it
        self.email_domain = self.email_domain.lstrip('@').lower().strip()
        if not self.api_key:
            self.api_key = secrets.token_urlsafe(48)
        if not self.webhook_secret:
            self.webhook_secret = secrets.token_hex(32)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    def create_user(self, email: str, password: str = None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str = None, **extra_fields):
        extra_fields.setdefault('role', User.Role.INSTITUTION_ADMIN)
        extra_fields.setdefault('email_verified', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        INSTITUTION_ADMIN = 'institution_admin', 'Institution Admin'
        PROCTOR = 'proctor', 'Proctor'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution = models.ForeignKey(
        Institution,
        on_delete=models.CASCADE,
        related_name='users',
        null=True,
        blank=True,
    )
    department = models.ForeignKey(
        'institutions.Department',
        on_delete=models.SET_NULL,
        related_name='proctors',
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True, db_index=True)
    role = models.CharField(max_length=30, choices=Role.choices)
    email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name', 'role']

    class Meta:
        db_table = 'users'
        indexes = [
            models.Index(fields=['institution', 'role']),
        ]

    @property
    def is_admin(self) -> bool:
        return self.role == self.Role.INSTITUTION_ADMIN

    @property
    def is_proctor(self) -> bool:
        return self.role == self.Role.PROCTOR

    def __str__(self):
        return f'{self.name} <{self.email}>'
