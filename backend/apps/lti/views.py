"""
LTI 1.3 Advantage launch handler.

Flow:
  1. Moodle sends OIDC initiation request → initiate_login()
  2. We redirect to Moodle's auth endpoint
  3. Moodle POSTs id_token back → launch()
  4. We create/resume a ProctoringSession and redirect to the monitoring page
"""
import logging

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

logger = logging.getLogger(__name__)

try:
    from pylti1p3.contrib.django import DjangoOIDCLogin, DjangoMessageLaunch
    from pylti1p3.tool_config import ToolConfJsonFile
    from pylti1p3.exception import LtiException
    _LTI_AVAILABLE = True
except ImportError:
    _LTI_AVAILABLE = False
    logger.warning('PyLTI1p3 not installed — LTI endpoints disabled')


def _get_tool_conf():
    from apps.accounts.models import Institution
    tool_conf = {}
    for inst in Institution.objects.filter(
        lti_client_id__isnull=False,
        lti_platform_url__isnull=False,
        is_active=True,
    ):
        tool_conf[inst.lti_platform_url] = [{
            'default': True,
            'client_id': inst.lti_client_id,
            'auth_login_url': f'{inst.lti_platform_url}/mod/lti/auth.php',
            'auth_token_url': f'{inst.lti_platform_url}/mod/lti/token.php',
            'key_set_url': f'{inst.lti_platform_url}/mod/lti/certs.php',
            'key_set': None,
            'private_key_file': getattr(settings, 'LTI_PRIVATE_KEY_PATH', ''),
            'public_key_file': getattr(settings, 'LTI_PUBLIC_KEY_PATH', ''),
            'deployment_ids': getattr(settings, 'LTI_DEPLOYMENT_IDS', ['1']),
        }]
    return tool_conf


@method_decorator(csrf_exempt, name='dispatch')
class LtiOIDCLoginView(View):
    """Step 1 — receive OIDC initiation and redirect to LMS auth endpoint."""

    def get(self, request):
        return self._handle(request)

    def post(self, request):
        return self._handle(request)

    def _handle(self, request):
        if not _LTI_AVAILABLE:
            return HttpResponse('LTI not configured', status=503)
        try:
            from pylti1p3.contrib.django import DjangoCacheDataStorage
            tool_conf = _get_tool_conf()
            oidc_login = DjangoOIDCLogin(request, tool_conf, launch_data_storage=DjangoCacheDataStorage())
            target_link_uri = request.POST.get('target_link_uri') or request.GET.get('target_link_uri')
            return oidc_login.enable_check_cookies().redirect(target_link_uri)
        except Exception as exc:
            logger.exception('OIDC login error: %s', exc)
            return HttpResponse('LTI initiation failed', status=400)


@method_decorator(csrf_exempt, name='dispatch')
class LtiLaunchView(View):
    """Step 2 — receive id_token from Moodle and start proctoring session."""

    def post(self, request):
        if not _LTI_AVAILABLE:
            return HttpResponse('LTI not configured', status=503)
        try:
            from pylti1p3.contrib.django import DjangoCacheDataStorage
            tool_conf = _get_tool_conf()
            message_launch = DjangoMessageLaunch(
                request, tool_conf,
                launch_data_storage=DjangoCacheDataStorage(),
            )
            launch_data = message_launch.get_launch_data()
        except Exception as exc:
            logger.exception('LTI launch decode failed: %s', exc)
            return HttpResponse('Invalid LTI launch', status=400)

        return _handle_launch_data(request, launch_data)


def _handle_launch_data(request, launch_data: dict):
    from apps.accounts.models import Institution
    from apps.exams.models import ExamRecord
    from apps.sessions.models import ProctoringSession

    iss = launch_data.get('iss', '')
    platform_url = iss.rstrip('/')

    try:
        institution = Institution.objects.get(lti_platform_url__startswith=platform_url, is_active=True)
    except Institution.DoesNotExist:
        return HttpResponse('Institution not registered', status=403)

    lms_student_id = launch_data.get('sub', '')
    name_claim = launch_data.get('https://purl.imsglobal.org/spec/lti/claim/lis', {})
    lms_student_name = (
        launch_data.get('name')
        or name_claim.get('person_name_full')
        or lms_student_id
    )
    lms_exam_id = launch_data.get('https://purl.imsglobal.org/spec/lti/claim/resource_link', {}).get('id', '')
    lms_exam_name = launch_data.get('https://purl.imsglobal.org/spec/lti/claim/resource_link', {}).get('title', '')
    lms_course_id = str(
        launch_data.get('https://purl.imsglobal.org/spec/lti/claim/context', {}).get('id', '')
    )

    custom_claims = launch_data.get('https://purl.imsglobal.org/spec/lti/claim/custom', {})
    exam_code = custom_claims.get('exam_code', '')

    exam_record = None
    if exam_code:
        try:
            exam_record = ExamRecord.objects.get(exam_code=exam_code, institution=institution)
        except ExamRecord.DoesNotExist:
            logger.warning('Exam code %s not found for institution %s', exam_code, institution)

    session, created = ProctoringSession.objects.get_or_create(
        institution=institution,
        lms_student_id=lms_student_id,
        lms_exam_id=lms_exam_id,
        status=ProctoringSession.Status.ACTIVE,
        defaults={
            'lms_student_name': lms_student_name,
            'lms_exam_name': lms_exam_name,
            'lms_course_id': lms_course_id,
            'exam_record': exam_record,
        },
    )

    from rest_framework_simplejwt.tokens import AccessToken
    from apps.accounts.models import User

    token = _create_session_token(str(session.id))
    frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
    return redirect(f'{frontend_url}/monitor/{session.id}?token={token}')


def _create_session_token(session_id: str) -> str:
    """
    Creates a short-lived JWT encoding the session_id (not a user).
    The JWTAuthMiddleware recognises token_type='session' and returns
    a SessionStudent synthetic user so the monitoring consumer can proceed.
    """
    from datetime import timedelta
    from django.conf import settings
    import jwt as pyjwt
    from django.utils import timezone

    payload = {
        'token_type': 'session',
        'session_id': session_id,
        'iat': timezone.now(),
        'exp': timezone.now() + timedelta(hours=getattr(settings, 'SESSION_TOKEN_LIFETIME_HRS', 12)),
    }
    return pyjwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
