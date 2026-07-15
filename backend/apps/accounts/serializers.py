import re

from rest_framework import serializers

from apps.institutions.models import Department
from .models import Institution, User


class InstitutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Institution
        fields = ('id', 'name', 'email_domain', 'review_deadline_hrs', 'retention_days', 'is_active', 'created_at')
        read_only_fields = ('id', 'created_at')


class InstitutionDetailSerializer(InstitutionSerializer):
    class Meta(InstitutionSerializer.Meta):
        fields = InstitutionSerializer.Meta.fields + (
            'lti_client_id', 'lti_platform_url', 'webhook_url', 'api_key',
        )
        read_only_fields = ('id', 'created_at', 'api_key')


class UserSerializer(serializers.ModelSerializer):
    institution_name = serializers.CharField(source='institution.name', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = User
        fields = ('id', 'name', 'email', 'role', 'institution_name', 'department_name', 'is_active')
        read_only_fields = ('id', 'email', 'role', 'is_active')


def _validate_password_strength(password: str):
    errors = []
    if len(password) < 8:
        errors.append('Password must be at least 8 characters long.')
    if not re.search(r'[A-Z]', password):
        errors.append('Password must contain at least one uppercase letter.')
    if not re.search(r'[a-z]', password):
        errors.append('Password must contain at least one lowercase letter.')
    if not re.search(r'\d', password):
        errors.append('Password must contain at least one number.')
    if not re.search(r'[^A-Za-z0-9]', password):
        errors.append('Password must contain at least one special character (e.g. @, #, $, !).')
    if errors:
        raise serializers.ValidationError(errors)


class RegisterUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ('name', 'email', 'password', 'password_confirm', 'role', 'department')

    def validate_email(self, value):
        domain = value.split('@')[-1].lower().strip()
        if not Institution.objects.filter(email_domain=domain, is_active=True).exists():
            raise serializers.ValidationError(
                f'No active institution is registered for the domain "@{domain}". '
                'Contact your institution administrator.'
            )
        return value.lower().strip()

    def validate(self, attrs):
        # Password checks run AFTER domain is confirmed — errors are separate and clear
        password = attrs.get('password', '')
        password_confirm = attrs.pop('password_confirm', '')

        if password != password_confirm:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})

        _validate_password_strength(password)
        return attrs

    def create(self, validated_data):
        email = validated_data['email']
        domain = email.split('@')[-1].lower()
        institution = Institution.objects.get(email_domain=domain, is_active=True)
        return User.objects.create_user(
            email=email,
            password=validated_data['password'],
            name=validated_data['name'],
            role=validated_data['role'],
            institution=institution,
            department=validated_data.get('department'),
        )


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Old password is incorrect.')
        return value

    def validate_new_password(self, value):
        _validate_password_strength(value)
        return value
