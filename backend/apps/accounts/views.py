import secrets

from django.conf import settings
from django.contrib.auth import authenticate
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import delete_activity, check_activity, touch_activity
from .models import EmailOTP, Institution, PasswordResetToken, User
from .utils import generate_and_send_email_change_otp, generate_and_send_otp, send_password_reset, validate_password_strength
from .serializers import (
    ChangePasswordSerializer,
    ConfirmEmailChangeSerializer,
    InstitutionDetailSerializer,
    InstitutionSerializer,
    RegisterUserSerializer,
    RequestEmailChangeSerializer,
    UserSerializer,
)
from .permissions import IsInstitutionAdmin, IsSameInstitution


def _set_auth_cookies(response, access: str, refresh: str = None):
    secure = not settings.DEBUG
    samesite = 'None' if secure else 'Lax'
    response.set_cookie(
        'access_token', access,
        max_age=60 * 15,
        httponly=True,
        secure=secure,
        samesite=samesite,
    )
    if refresh:
        response.set_cookie(
            'refresh_token', refresh,
            max_age=60 * 60 * 8,
            httponly=True,
            secure=secure,
            samesite=samesite,
        )


class LoginView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        password = request.data.get('password', '')

        if not email or not password:
            raise AuthenticationFailed('Email and password are required.')

        user = authenticate(request, username=email, password=password)
        if user is None:
            raise AuthenticationFailed('Invalid email or password.')
        if not user.is_active:
            raise AuthenticationFailed('This account has been deactivated.')

        if not user.email_verified:
            # Regenerate and resend OTP so the user can proceed immediately
            generate_and_send_otp(user)
            exc = PermissionDenied(
                'Your email address has not been verified. '
                'We have sent a new verification code to your email.'
            )
            exc.default_code = 'email_not_verified'
            raise exc

        refresh = RefreshToken.for_user(user)
        access = str(refresh.access_token)

        touch_activity(user.id)

        response = Response({
            'access': access,
            'refresh': str(refresh),
        })
        _set_auth_cookies(response, access, str(refresh))
        return response


class TokenRefreshCookieView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        token = request.COOKIES.get('refresh_token') or request.data.get('refresh')
        if not token:
            raise AuthenticationFailed('Refresh token not provided.')

        try:
            refresh = RefreshToken(token)
        except TokenError:
            raise AuthenticationFailed('Refresh token is invalid or has expired. Please log in again.')

        user_id = refresh.payload.get('user_id')
        if user_id and not check_activity(user_id):
            raise AuthenticationFailed(
                'Your session has expired due to inactivity. Please log in again.',
                code='session_expired',
            )

        access = str(refresh.access_token)
        if user_id:
            touch_activity(user_id)

        response = Response({'access': access})
        _set_auth_cookies(response, access)
        return response


class LogoutView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        delete_activity(request.user.id)
        response = Response({'detail': 'Logged out successfully.'})
        response.delete_cookie('access_token')
        response.delete_cookie('refresh_token')
        return response


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterUserSerializer
    permission_classes = (permissions.AllowAny,)

    def create(self, request, *args, **kwargs):
        email = request.data.get('email', '').strip().lower()

        # If an unverified account already exists for this email, resend the OTP
        # instead of failing with "already exists". The user simply needs to verify.
        existing = User.objects.filter(email=email, email_verified=False).first()
        if existing:
            generate_and_send_otp(existing)
            return Response(
                {
                    'detail': 'Account created. Please check your email for a 6-digit verification code.',
                    'email': existing.email,
                    'email_verification_required': True,
                },
                status=status.HTTP_201_CREATED,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        generate_and_send_otp(user)
        return Response(
            {
                'detail': 'Account created. Please check your email for a 6-digit verification code.',
                'email': user.email,
                'email_verification_required': True,
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        code = str(request.data.get('otp', '')).strip()

        if not email or not code:
            raise ValidationError({'detail': 'Email and verification code are required.'})

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            raise ValidationError({'detail': 'No account found for this email address.'})

        if user.email_verified:
            return Response({'detail': 'Email is already verified. You can log in.'})

        # Find the most recent unused OTP
        otp = user.email_otps.filter(is_used=False).first()

        if otp is None or otp.code != code:
            raise ValidationError({'detail': 'Invalid verification code. Please check and try again.'})

        if otp.is_expired:
            raise ValidationError({'detail': 'This code has expired. Click "Resend code" to get a new one.'})

        otp.is_used = True
        otp.save(update_fields=['is_used'])
        user.email_verified = True
        user.save(update_fields=['email_verified'])

        return Response({'detail': 'Email verified successfully. You can now log in.'})


class ResendOTPView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        email = request.data.get('email', '').strip().lower()

        if not email:
            raise ValidationError({'detail': 'Email is required.'})

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            # Don't reveal whether the email exists
            return Response({'detail': 'If that address is registered, a new code has been sent.'})

        if user.email_verified:
            return Response({'detail': 'Email is already verified. You can log in.'})

        # Rate limit: block resend if last OTP was sent within 60 seconds
        last_otp = user.email_otps.filter(is_used=False).first()
        if last_otp and (timezone.now() - last_otp.created_at).total_seconds() < 30:
            raise ValidationError({
                'detail': 'Please wait a moment before requesting a new code.'
            })

        generate_and_send_otp(user)
        return Response({'detail': 'A new verification code has been sent to your email.'})


class ChangeUnverifiedEmailView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        old_email = request.data.get('old_email', '').strip().lower()
        new_email = request.data.get('new_email', '').strip().lower()

        if not old_email or not new_email:
            raise ValidationError({'detail': 'Both current and new email addresses are required.'})

        if old_email == new_email:
            raise ValidationError({'new_email': 'The new email address must be different from the current one.'})

        if '@' not in new_email or new_email.startswith('@') or new_email.endswith('@'):
            raise ValidationError({'new_email': 'Enter a valid email address.'})

        # Only unverified accounts can use this flow
        try:
            user = User.objects.select_related('institution').get(
                email=old_email, email_verified=False
            )
        except User.DoesNotExist:
            raise ValidationError({'detail': 'No unverified account found for this email address.'})

        # Block if the new email is already registered (verified or not)
        if User.objects.filter(email=new_email).exists():
            raise ValidationError({'new_email': 'An account with this email address already exists. Please log in instead.'})

        # Validate domain against the user's institution
        new_domain = new_email.split('@')[1].lower()
        institution = user.institution
        if institution and getattr(institution, 'email_domain', None):
            expected = institution.email_domain.lower().strip()
            if new_domain != expected:
                raise ValidationError({
                    'new_email': 'Domain not recognised. Use the email address provided by your institution.'
                })

        # Invalidate all existing OTPs for the old email
        user.email_otps.filter(is_used=False).update(is_used=True)

        # Update email and send a fresh OTP
        user.email = new_email
        user.save(update_fields=['email'])
        generate_and_send_otp(user)

        return Response({
            'detail': 'Email updated. A new verification code has been sent.',
            'email': new_email,
        })


class PasswordResetRequestView(APIView):
    permission_classes = (permissions.AllowAny,)

    # Constant-time response regardless of whether the email exists
    _GENERIC_RESPONSE = {'detail': 'If that address is registered, a reset link has been sent to your inbox.'}

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        if not email:
            raise ValidationError({'email': 'Email is required.'})

        try:
            user = User.objects.get(email=email, email_verified=True, is_active=True)
        except User.DoesNotExist:
            return Response(self._GENERIC_RESPONSE)

        # Invalidate any outstanding tokens
        user.password_reset_tokens.filter(is_used=False).update(is_used=True)

        token = secrets.token_urlsafe(32)
        PasswordResetToken.objects.create(user=user, token=token)

        frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
        reset_url = f'{frontend_url}/reset-password?token={token}'

        send_password_reset(user, reset_url)

        return Response(self._GENERIC_RESPONSE)


class PasswordResetConfirmView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        token_str   = request.data.get('token', '').strip()
        new_password = request.data.get('new_password', '')
        confirm      = request.data.get('confirm_password', '')

        if not token_str:
            raise ValidationError({'detail': 'Reset token is missing.'})
        if not new_password:
            raise ValidationError({'new_password': 'Please enter a new password.'})
        if new_password != confirm:
            raise ValidationError({'confirm_password': 'Passwords do not match.'})

        try:
            reset = PasswordResetToken.objects.select_related('user').get(
                token=token_str, is_used=False
            )
        except PasswordResetToken.DoesNotExist:
            raise ValidationError({'detail': 'This reset link is invalid or has already been used.'})

        if reset.is_expired:
            raise ValidationError({'detail': 'This reset link has expired. Please request a new one.'})

        user = reset.user

        try:
            validate_password_strength(new_password)
        except ValidationError as exc:
            raise ValidationError({'new_password': exc.detail})

        user.set_password(new_password)
        user.save(update_fields=['password'])

        reset.is_used = True
        reset.save(update_fields=['is_used'])

        # Invalidate any active session for this user
        delete_activity(user.id)

        return Response({'detail': 'Password updated successfully. You can now log in.'})


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated,)
    parser_classes = (MultiPartParser, JSONParser)

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return super().update(request, *args, **kwargs)


class ChangePasswordView(generics.UpdateAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user

    def update(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        return Response({'detail': 'Password updated.'})


class RequestEmailChangeView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        serializer = RequestEmailChangeSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        new_email = serializer.validated_data['new_email']
        user = request.user

        user.pending_email = new_email
        user.save(update_fields=['pending_email'])

        generate_and_send_email_change_otp(user, new_email)

        return Response({
            'detail': 'A verification code has been sent to your new email address.',
            'pending_email': new_email,
        })


class ConfirmEmailChangeView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        user = request.user

        if not user.pending_email:
            raise ValidationError({'detail': 'No email change request is pending.'})

        serializer = ConfirmEmailChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data['otp']

        otp = user.email_otps.filter(is_used=False).first()

        if otp is None or otp.code != code:
            raise ValidationError({'otp': 'Invalid verification code.'})

        if otp.is_expired:
            raise ValidationError({'otp': 'This code has expired. Request a new email change to get a fresh code.'})

        otp.is_used = True
        otp.save(update_fields=['is_used'])

        user.email = user.pending_email
        user.pending_email = None
        user.save(update_fields=['email', 'pending_email'])

        return Response({'detail': 'Email address updated successfully.'})


class InstitutionViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get_queryset(self):
        if self.request.user.is_superuser:
            return Institution.objects.all().order_by('name')
        return Institution.objects.filter(id=self.request.user.institution_id).order_by('name')

    def get_serializer_class(self):
        if self.action in ('retrieve', 'update', 'partial_update'):
            return InstitutionDetailSerializer
        return InstitutionSerializer


class AdminProctorListView(APIView):
    """
    Admin-facing proctor list with per-session aggregated stats:
    assigned exam count and open flag count per proctor.
    """
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get(self, request):
        from apps.exams.models import ExamProctor, ExamRecord
        from apps.sessions.models import FlaggedEvent

        institution = request.user.institution
        session_id = request.query_params.get('session_id')
        faculty_id = request.query_params.get('faculty')
        dept_id = request.query_params.get('department')

        proctors_qs = User.objects.filter(
            institution=institution,
            role=User.Role.PROCTOR,
        ).select_related('department__faculty')

        if faculty_id:
            proctors_qs = proctors_qs.filter(department__faculty_id=faculty_id)
        if dept_id:
            proctors_qs = proctors_qs.filter(department_id=dept_id)

        exam_filter = {'institution': institution}
        if session_id:
            exam_filter['academic_session_id'] = session_id
        exam_ids = list(ExamRecord.objects.filter(**exam_filter).values_list('id', flat=True))

        result = []
        for proctor in proctors_qs:
            proctor_exam_ids = list(
                ExamProctor.objects.filter(
                    proctor=proctor, exam_record_id__in=exam_ids
                ).values_list('exam_record_id', flat=True)
            )
            open_flags = FlaggedEvent.objects.filter(
                log__session__exam_record_id__in=proctor_exam_ids,
                status=FlaggedEvent.Status.PENDING,
            ).count()
            avatar_url = None
            if proctor.avatar:
                try:
                    avatar_url = request.build_absolute_uri(proctor.avatar.url)
                except Exception:
                    pass
            from django.utils import timezone
            completed_exams = ExamRecord.objects.filter(
                id__in=proctor_exam_ids,
                scheduled_date__lt=timezone.now().date(),
            ).count()
            result.append({
                'id': str(proctor.id),
                'name': proctor.name,
                'email': proctor.email,
                'avatar_url': avatar_url,
                'department': proctor.department.name if proctor.department else None,
                'faculty': (
                    proctor.department.faculty.name
                    if proctor.department and proctor.department.faculty
                    else None
                ),
                'is_active': proctor.is_active,
                'assigned_exams': len(proctor_exam_ids),
                'completed_exams': completed_exams,
                'open_flags': open_flags,
            })

        return Response(result)


class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin, IsSameInstitution)

    def get_queryset(self):
        return User.objects.filter(institution=self.request.user.institution).select_related(
            'institution', 'department'
        ).order_by('name')

    @action(detail=True, methods=['post'], url_path='deactivate')
    def deactivate(self, request, pk=None):
        user = self.get_object()
        user.is_active = False
        user.save(update_fields=['is_active'])
        return Response({'detail': 'User deactivated.'})

    @action(detail=True, methods=['post'], url_path='activate')
    def activate(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.save(update_fields=['is_active'])
        return Response({'detail': 'User activated.'})
