from django.contrib.auth.password_validation import validate_password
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
    department_name = serializers.CharField(source='department.name', read_only=True)
    institution_name = serializers.CharField(source='institution.name', read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'name', 'email', 'role',
            'institution', 'institution_name',
            'department', 'department_name',
            'email_verified', 'is_active', 'created_at',
        )
        read_only_fields = ('id', 'email_verified', 'created_at')


class RegisterUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ('name', 'email', 'password', 'password_confirm', 'role', 'department')

    def validate(self, attrs):
        if attrs['password'] != attrs.pop('password_confirm'):
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        return attrs

    def validate_email(self, value):
        domain = value.split('@')[-1].lower()
        if not Institution.objects.filter(email_domain=domain, is_active=True).exists():
            raise serializers.ValidationError('Your email domain is not registered with any institution.')
        return value

    def create(self, validated_data):
        email = validated_data['email']
        domain = email.split('@')[-1].lower()
        institution = Institution.objects.get(email_domain=domain)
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
    new_password = serializers.CharField(write_only=True, validators=[validate_password])

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Old password is incorrect.')
        return value
