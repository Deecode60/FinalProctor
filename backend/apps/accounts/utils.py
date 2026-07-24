import random
import re
import threading

from django.conf import settings
from django.core.mail import send_mail
from rest_framework.exceptions import ValidationError

_FROM = getattr(settings, 'DEFAULT_FROM_EMAIL', 'FinalProctor <noreply@finalproctor.io>')


def validate_password_strength(password: str):
    if len(password) < 8:
        raise ValidationError('Password must be at least 8 characters.')
    if not re.search(r'[A-Z]', password):
        raise ValidationError('Password must include at least one uppercase letter.')
    if not re.search(r'[a-z]', password):
        raise ValidationError('Password must include at least one lowercase letter.')
    if not re.search(r'[^A-Za-z0-9]', password):
        raise ValidationError('Password must include at least one symbol.')


def _send_otp_mail(recipient_email: str, user_name: str, code: str):
    send_mail(
        subject='Your FinalProctor verification code',
        message=(
            f'Hi {user_name},\n\n'
            f'Your email verification code is:\n\n'
            f'  {code}\n\n'
            f'This code expires in 15 minutes.\n\n'
            f'If you did not create a FinalProctor account, you can ignore this email.'
        ),
        from_email=_FROM,
        recipient_list=[recipient_email],
        fail_silently=True,
    )


def _send_reset_mail(recipient_email: str, user_name: str, reset_url: str):
    send_mail(
        subject='Reset your FinalProctor password',
        message=(
            f'Hi {user_name},\n\n'
            f'We received a request to reset your password.\n\n'
            f'Click the link below to set a new password:\n\n'
            f'  {reset_url}\n\n'
            f'This link expires in 1 hour. If you did not request a password reset, '
            f'you can safely ignore this email.'
        ),
        from_email=_FROM,
        recipient_list=[recipient_email],
        fail_silently=True,
    )


def _send_email_change_mail(recipient_email: str, user_name: str, code: str):
    send_mail(
        subject='Confirm your new FinalProctor email address',
        message=(
            f'Hi {user_name},\n\n'
            f'You requested to change your email address to {recipient_email}.\n\n'
            f'Enter this code to confirm the change:\n\n'
            f'  {code}\n\n'
            f'This code expires in 15 minutes.\n\n'
            f'If you did not request this change, your account is safe and you can ignore this email.'
        ),
        from_email=_FROM,
        recipient_list=[recipient_email],
        fail_silently=True,
    )


def _dispatch(fn, *args):
    if settings.DEBUG:
        threading.Thread(target=fn, args=args, daemon=True).start()
    else:
        from .tasks import send_email_change_otp_email, send_otp_email, send_password_reset_email
        if fn is _send_otp_mail:
            send_otp_email.delay(*args)
        elif fn is _send_email_change_mail:
            send_email_change_otp_email.delay(*args)
        else:
            send_password_reset_email.delay(*args)


def generate_and_send_otp(user) -> str:
    from .models import EmailOTP

    EmailOTP.objects.filter(user=user, is_used=False).update(is_used=True)
    code = f'{random.randint(0, 999999):06d}'
    EmailOTP.objects.create(user=user, code=code)
    _dispatch(_send_otp_mail, user.email, user.name, code)
    return code


def generate_and_send_email_change_otp(user, new_email: str) -> str:
    from .models import EmailOTP

    EmailOTP.objects.filter(user=user, is_used=False).update(is_used=True)
    code = f'{random.randint(0, 999999):06d}'
    EmailOTP.objects.create(user=user, code=code)
    _dispatch(_send_email_change_mail, new_email, user.name, code)
    return code


def send_password_reset(user, reset_url: str):
    _dispatch(_send_reset_mail, user.email, user.name, reset_url)
