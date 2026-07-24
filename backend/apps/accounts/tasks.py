from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

_FROM = getattr(settings, 'DEFAULT_FROM_EMAIL', 'FinalProctor <noreply@finalproctor.io>')


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def send_otp_email(self, recipient_email: str, user_name: str, code: str):
    try:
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
            fail_silently=False,
        )
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def send_password_reset_email(self, recipient_email: str, user_name: str, reset_url: str):
    try:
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
            fail_silently=False,
        )
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def send_email_change_otp_email(self, recipient_email: str, user_name: str, code: str):
    try:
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
            fail_silently=False,
        )
    except Exception as exc:
        raise self.retry(exc=exc)
