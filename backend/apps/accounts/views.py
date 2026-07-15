from django.conf import settings
from django.contrib.auth import authenticate
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .authentication import delete_activity, check_activity, touch_activity
from .models import Institution, User
from .serializers import (
    ChangePasswordSerializer,
    InstitutionDetailSerializer,
    InstitutionSerializer,
    RegisterUserSerializer,
    UserSerializer,
)
from .permissions import IsInstitutionAdmin, IsSameInstitution


def _set_auth_cookies(response, access: str, refresh: str = None):
    secure = not settings.DEBUG
    response.set_cookie(
        'access_token', access,
        max_age=60 * 15,            # 15 minutes — matches JWT lifetime
        httponly=True,
        secure=secure,
        samesite='Lax',
    )
    if refresh:
        response.set_cookie(
            'refresh_token', refresh,
            max_age=60 * 60 * 8,    # 8 hours — one working session
            httponly=True,
            secure=secure,
            samesite='Lax',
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

        refresh = RefreshToken.for_user(user)
        access = str(refresh.access_token)

        touch_activity(user.id)  # Start the inactivity window

        response = Response({
            'access': access,
            'refresh': str(refresh),
        })
        _set_auth_cookies(response, access, str(refresh))
        return response


class TokenRefreshCookieView(APIView):
    permission_classes = (permissions.AllowAny,)

    def post(self, request):
        # Accept from cookie (React) or body (Postman)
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
            touch_activity(user_id)  # Extend the window on successful refresh

        response = Response({'access': access})
        _set_auth_cookies(response, access)
        return response


class LogoutView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        delete_activity(request.user.id)  # Immediately invalidate the inactivity window
        response = Response({'detail': 'Logged out successfully.'})
        response.delete_cookie('access_token')
        response.delete_cookie('refresh_token')
        return response


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterUserSerializer
    permission_classes = (permissions.AllowAny,)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return self.request.user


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
