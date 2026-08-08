from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminProctorListView,
    ChangePasswordView,
    ChangeUnverifiedEmailView,
    ConfirmEmailChangeView,
    InstitutionViewSet,
    LoginView,
    LogoutView,
    MeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RegisterView,
    RequestEmailChangeView,
    ResendOTPView,
    TokenRefreshCookieView,
    UserViewSet,
    VerifyEmailView,
)

router = DefaultRouter()
router.register('institutions', InstitutionViewSet, basename='institution')
router.register('users', UserViewSet, basename='user')

urlpatterns = [
    path('', include(router.urls)),
    path('register/', RegisterView.as_view(), name='register'),
    path('verify-email/', VerifyEmailView.as_view(), name='verify_email'),
    path('resend-otp/', ResendOTPView.as_view(), name='resend_otp'),
    path('change-unverified-email/', ChangeUnverifiedEmailView.as_view(), name='change_unverified_email'),
    path('password-reset/', PasswordResetRequestView.as_view(), name='password_reset_request'),
    path('password-reset/confirm/', PasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('token/refresh/', TokenRefreshCookieView.as_view(), name='token_refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('me/change-password/', ChangePasswordView.as_view(), name='change_password'),
    path('me/request-email-change/', RequestEmailChangeView.as_view(), name='request_email_change'),
    path('me/confirm-email-change/', ConfirmEmailChangeView.as_view(), name='confirm_email_change'),
    path('admin/proctors/', AdminProctorListView.as_view(), name='admin_proctors'),
]
