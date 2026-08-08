from rest_framework import serializers

from apps.institutions.models import Department
from .models import Institution, User
from .utils import validate_password_strength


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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        # Institution admins cannot change the name or email domain — only FinalProctor superusers can.
        if request and not request.user.is_superuser:
            self.fields['name'].read_only = True
            self.fields['email_domain'].read_only = True


class UserSerializer(serializers.ModelSerializer):
    institution_name = serializers.CharField(source='institution.name', read_only=True)
    department_name  = serializers.CharField(source='department.name', read_only=True)
    avatar_url       = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id', 'name', 'email', 'role',
            'institution', 'institution_name', 'department_name',
            'is_active', 'avatar', 'avatar_url',
        )
        read_only_fields = ('id', 'email', 'role', 'institution', 'is_active', 'avatar_url')
        extra_kwargs = {'avatar': {'write_only': False, 'required': False, 'allow_null': True}}

    def get_avatar_url(self, obj):
        if not obj.avatar:
            return None
        request = self.context.get('request')
        if request:
            return request.build_absolute_uri(obj.avatar.url)
        return obj.avatar.url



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

        validate_password_strength(password)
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
        validate_password_strength(value)
        return value


class RequestEmailChangeSerializer(serializers.Serializer):
    new_email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_new_email(self, value):
        value = value.strip().lower()
        user = self.context['request'].user

        if value == user.email:
            raise serializers.ValidationError('This is already your current email address.')

        domain = value.split('@')[1].lower()
        institution = user.institution
        if institution and getattr(institution, 'email_domain', None):
            if domain != institution.email_domain.lower().strip():
                raise serializers.ValidationError(
                    'Domain not recognised. Use the email address provided by your institution.'
                )

        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError('An account with this email address already exists.')

        return value

    def validate_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Password is incorrect.')
        return value


class ConfirmEmailChangeSerializer(serializers.Serializer):
    otp = serializers.CharField(max_length=6, min_length=6)

    def validate_otp(self, value):
        return value.strip()
