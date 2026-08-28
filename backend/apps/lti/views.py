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
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

logger = logging.getLogger(__name__)

try:
    from pylti1p3.contrib.django import DjangoOIDCLogin, DjangoMessageLaunch
    from pylti1p3.contrib.django.cookie import DjangoCookieService
    from pylti1p3.contrib.django.request import DjangoRequest
    from pylti1p3.contrib.django.session import DjangoSessionService
    from pylti1p3.tool_config.dict import ToolConfDict
    from pylti1p3.exception import LtiException
    _LTI_AVAILABLE = True
except ImportError:
    _LTI_AVAILABLE = False
    logger.warning('PyLTI1p3 not installed — LTI endpoints disabled')

from django.core.cache import cache as _django_cache

# pylti1p3 1.3.x stores LTI state in Django session + a browser cookie.
# Both are inaccessible during the cross-site form POST from Moodle to the
# launch endpoint (SameSite=Lax blocks the session cookie; browsers may block
# even SameSite=None cookies from iframes). We replace both with Django's
# in-memory cache so state is resolved purely server-side via the state/nonce
# values that Moodle sends back in the POST body.

class _CrossSiteCookieService(DjangoCookieService):
    def set_cookie(self, name, value, exp=3600):
        super().set_cookie(name, value, exp)
        _django_cache.set(f'lti_ck_{self._get_key(name)}', value, exp or 3600)

    def get_cookie(self, name):
        value = super().get_cookie(name)
        if value is not None:
            return value
        return _django_cache.get(f'lti_ck_{self._get_key(name)}')

    def update_response(self, response):
        super().update_response(response)
        for key in response.cookies:
            response.cookies[key]['samesite'] = 'None'
            response.cookies[key]['secure'] = True
            response.cookies[key]['path'] = '/'


class _CacheSessionService(DjangoSessionService):
    """Replaces Django session with in-memory cache for LTI state storage."""

    def _ckey(self, key, nonce=None):
        return f'lti_ss_{self._get_key(key, nonce)}'

    def get_launch_data(self, key):
        return _django_cache.get(self._ckey(key))

    def save_launch_data(self, key, jwt_body):
        _django_cache.set(self._ckey(key), jwt_body, 3600)

    def save_nonce(self, nonce):
        _django_cache.set(self._ckey('nonce', nonce), True, 3600)

    def check_nonce(self, nonce):
        return _django_cache.get(self._ckey('nonce', nonce)) is True

    def save_state_params(self, state, params):
        _django_cache.set(self._ckey(state), params, 3600)

    def get_state_params(self, state):
        data = _django_cache.get(self._ckey(state))
        if data is None:
            raise KeyError(state)
        return data


def _get_tool_conf():
    from apps.accounts.models import Institution

    json_data = {}
    for inst in Institution.objects.filter(
        lti_client_id__isnull=False,
        lti_platform_url__isnull=False,
        is_active=True,
    ):
        iss = inst.lti_platform_url.rstrip('/')
        json_data[iss] = {
            'client_id': inst.lti_client_id,
            'auth_login_url': f'{iss}/mod/lti/auth.php',
            'auth_token_url': f'{iss}/mod/lti/token.php',
            'key_set_url': f'{iss}/mod/lti/certs.php',
            'key_set': None,
            'deployment_ids': getattr(settings, 'LTI_DEPLOYMENT_IDS', ['1']),
        }

    tool_conf = ToolConfDict(json_data)

    # Read private key — prefer inline env var (Railway has no persistent filesystem)
    import os as _os
    private_key = _os.environ.get('LTI_PRIVATE_KEY', '').strip()
    if not private_key:
        private_key_path = getattr(settings, 'LTI_PRIVATE_KEY_PATH', '')
        if private_key_path:
            with open(private_key_path, 'r') as f:
                private_key = f.read()
    if private_key and json_data:
        for iss in json_data:
            tool_conf.set_private_key(iss, private_key)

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
        logger.warning('LTI OIDC — method: %s', request.method)
        logger.warning('LTI OIDC — full path: %s', request.get_full_path())
        logger.warning('LTI OIDC — query string: %r', request.META.get('QUERY_STRING', ''))
        logger.warning('LTI OIDC — content type: %r', request.content_type)
        logger.warning('LTI OIDC — body: %r', request.body[:500])
        try:
            tool_conf = _get_tool_conf()
            cookie_service = _CrossSiteCookieService(DjangoRequest(request))
            session_service = _CacheSessionService(request)
            oidc_login = DjangoOIDCLogin(
                request, tool_conf,
                cookie_service=cookie_service,
                session_service=session_service,
            )
            target_link_uri = (
                request.POST.get('target_link_uri')
                or request.GET.get('target_link_uri')
                or f"{getattr(settings, 'BACKEND_URL', 'https://finalproctor-production.up.railway.app')}/lti/launch/"
            )
            return oidc_login.redirect(target_link_uri)
        except Exception as exc:
            logger.exception('OIDC login error: %s', exc)
            return HttpResponse('LTI initiation failed', status=400)


@method_decorator(csrf_exempt, name='dispatch')
class LtiLaunchView(View):
    """Step 2 — receive id_token from Moodle and start proctoring session."""

    def get(self, request):
        # Moodle's visible iframe makes a GET to this URL before the LTI form POST.
        # Return a waiting page that polls localStorage for the session data
        # written by the POST handler once the LTI flow completes.
        html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>FinalProctor</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      background: #f8f9ff; display: flex; align-items: center;
      justify-content: center; min-height: 100vh; padding: 24px;
    }
    .card {
      background: #fff; border-radius: 16px;
      box-shadow: 0 4px 24px rgba(74,114,255,.12);
      padding: 40px 36px; max-width: 420px; width: 100%; text-align: center;
    }
    h2 { font-size: 20px; font-weight: 700; color: #0d1025; margin-bottom: 10px; }
    p  { font-size: 14px; color: #6b7280; line-height: 1.6; margin-bottom: 24px; }
    .spinner {
      width: 40px; height: 40px; border: 3px solid #eef1ff;
      border-top-color: #4a72ff; border-radius: 50%;
      animation: spin .8s linear infinite; margin: 0 auto 20px;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
    .btn {
      display: none; align-items: center; gap: 8px;
      background: #4a72ff; color: #fff;
      font-size: 15px; font-weight: 600; padding: 13px 28px;
      border: none; border-radius: 10px; cursor: pointer; margin-bottom: 16px;
    }
    .btn:hover { background: #3558d6; }
    .note { font-size: 12px; color: #9ca3af; }
  </style>
</head>
<body>
  <div class="card">
    <div class="spinner" id="spinner"></div>
    <h2 id="title">Starting Proctoring...</h2>
    <p id="msg">Please wait while your proctoring session is prepared.</p>
    <button class="btn" id="openBtn" onclick="openMonitor()">Open Monitoring Window</button>
    <p class="note" id="note"></p>
  </div>
  <script>
    var monitorUrl = null;
    function openMonitor() {
      if (!monitorUrl) return;
      var w = window.open(monitorUrl, '_blank');
      document.getElementById('openBtn').textContent = 'Monitoring Window Opened';
      document.getElementById('openBtn').disabled = true;
      document.getElementById('note').textContent =
        'You may now return to your course and start your exam.';
      if (!w) {
        document.getElementById('note').innerHTML =
          'Popup blocked. <a href="' + monitorUrl +
          '" target="_blank" style="color:#4a72ff;font-weight:600">Click here</a> to open it.';
      }
    }
    function showReady(url) {
      monitorUrl = url;
      document.getElementById('spinner').style.display = 'none';
      document.getElementById('title').textContent = 'Ready to Proctor';
      document.getElementById('msg').textContent =
        'Click the button below to open your monitoring window.';
      document.getElementById('openBtn').style.display = 'inline-flex';
    }
    function poll() {
      try {
        var raw = localStorage.getItem('fp_monitor_url');
        if (raw) {
          localStorage.removeItem('fp_monitor_url');
          showReady(raw);
          return;
        }
      } catch(e) {}
      setTimeout(poll, 800);
    }
    poll();
  </script>
</body>
</html>"""
        return HttpResponse(html)

    def post(self, request):
        if not _LTI_AVAILABLE:
            return HttpResponse('LTI not configured', status=503)
        try:
            tool_conf = _get_tool_conf()
            cookie_service = _CrossSiteCookieService(DjangoRequest(request, post_only=True))
            session_service = _CacheSessionService(request)
            message_launch = DjangoMessageLaunch(
                request, tool_conf,
                cookie_service=cookie_service,
                session_service=session_service,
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

    iss = launch_data.get('iss', '').rstrip('/')

    try:
        institution = Institution.objects.get(
            lti_platform_url__icontains=iss.split('://', 1)[-1],
            is_active=True,
        )
    except Institution.DoesNotExist:
        logger.error('No institution found for iss: %s', iss)
        return HttpResponse('Institution not registered', status=403)

    from django.utils import timezone as _tz

    lms_student_id = launch_data.get('sub', '')
    name_claim = launch_data.get('https://purl.imsglobal.org/spec/lti/claim/lis', {}) or {}

    # Moodle sends the student name in one of several places depending on privacy
    # settings. Try them all before falling back to the opaque user ID.
    _given  = (launch_data.get('given_name')  or name_claim.get('person_name_given',  '')).strip()
    _family = (launch_data.get('family_name') or name_claim.get('person_name_family', '')).strip()
    lms_student_name = (
        launch_data.get('name')
        or name_claim.get('person_name_full')
        or ' '.join(filter(None, [_given, _family]))
        or lms_student_id
    )

    lms_exam_id = launch_data.get(
        'https://purl.imsglobal.org/spec/lti/claim/resource_link', {}
    ).get('id', '')
    lms_exam_name = launch_data.get(
        'https://purl.imsglobal.org/spec/lti/claim/resource_link', {}
    ).get('title', '')
    lms_course_id = str(
        launch_data.get(
            'https://purl.imsglobal.org/spec/lti/claim/context', {}
        ).get('id', '')
    )

    custom_claims = launch_data.get(
        'https://purl.imsglobal.org/spec/lti/claim/custom', {}
    )
    exam_code = custom_claims.get('exam_code', '')

    exam_record = None
    if exam_code:
        try:
            exam_record = ExamRecord.objects.get(
                exam_code=exam_code, institution=institution
            )
        except ExamRecord.DoesNotExist:
            logger.warning(
                'Exam code %s not found for institution %s', exam_code, institution
            )

    # Fallback 1: match by admin-configured LMS activity ID (resource_link_id)
    if exam_record is None and lms_exam_id:
        try:
            exam_record = ExamRecord.objects.get(
                lms_exam_id=lms_exam_id, institution=institution
            )
            logger.info('Linked session to exam %s via lms_exam_id', exam_record.exam_code)
        except ExamRecord.DoesNotExist:
            pass

    # Fallback 2: case-insensitive name match — works when the Moodle activity title
    # matches the exam_name in the system (e.g. rename the activity to "Operating Systems").
    if exam_record is None and lms_exam_name:
        try:
            exam_record = ExamRecord.objects.get(
                exam_name__iexact=lms_exam_name, institution=institution
            )
            logger.info('Linked session to exam %s via name match', exam_record.exam_code)
        except (ExamRecord.DoesNotExist, ExamRecord.MultipleObjectsReturned):
            pass

    # Close any lingering ACTIVE sessions for this student before starting a new
    # one. This prevents stale sessions from accumulating across test runs or when
    # a student relaunches without properly closing the monitoring tab.
    stale = ProctoringSession.objects.filter(
        institution=institution,
        lms_student_id=lms_student_id,
        status=ProctoringSession.Status.ACTIVE,
    )
    for s in stale:
        s.close()
        logger.info('Auto-closed stale session %s for student %s', s.id, lms_student_id)

    session = ProctoringSession.objects.create(
        institution=institution,
        lms_student_id=lms_student_id,
        lms_exam_id=lms_exam_id,
        lms_student_name=lms_student_name,
        lms_exam_name=lms_exam_name,
        lms_course_id=lms_course_id,
        exam_record=exam_record,
    )

    token = _create_session_token(str(session.id))
    frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
    monitor_url = f'{frontend_url}/monitor/{session.id}?token={token}'

    # Write the monitor URL into localStorage so the waiting page (GET handler)
    # picks it up. Both pages run on the same ngrok origin so they share storage.
    # Also show a button here in case this IS the visible iframe.
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>FinalProctor</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      background: #f8f9ff; display: flex; align-items: center;
      justify-content: center; min-height: 100vh; padding: 24px;
    }}
    .card {{
      background: #fff; border-radius: 16px;
      box-shadow: 0 4px 24px rgba(74,114,255,.12);
      padding: 40px 36px; max-width: 420px; width: 100%; text-align: center;
    }}
    .icon {{
      width: 56px; height: 56px; background: #eef1ff; border-radius: 50%;
      display: flex; align-items: center; justify-content: center;
      margin: 0 auto 20px;
    }}
    .icon svg {{ width: 28px; height: 28px; }}
    h2 {{ font-size: 20px; font-weight: 700; color: #0d1025; margin-bottom: 10px; }}
    p  {{ font-size: 14px; color: #6b7280; line-height: 1.6; margin-bottom: 24px; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 8px;
      background: #4a72ff; color: #fff;
      font-size: 15px; font-weight: 600; padding: 13px 28px;
      border: none; border-radius: 10px; cursor: pointer; margin-bottom: 16px;
    }}
    .btn:hover {{ background: #3558d6; }}
    .btn:disabled {{ background: #94a3b8; cursor: default; }}
    .note {{ font-size: 12px; color: #9ca3af; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="icon">
      <svg viewBox="0 0 24 24" fill="none" stroke="#4a72ff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
      </svg>
    </div>
    <h2>Start Proctoring</h2>
    <p>Click the button below to open your monitoring window. Keep it open for the entire duration of your exam.</p>
    <button class="btn" id="openBtn" onclick="openMonitor()">Open Monitoring Window</button>
    <p class="note" id="note">You must keep the monitoring window open while taking your exam.</p>
  </div>
  <script>
    try {{ localStorage.setItem('fp_monitor_url', {repr(monitor_url)}); }} catch(e) {{}}
    function openMonitor() {{
      var w = window.open({repr(monitor_url)}, '_blank');
      var btn = document.getElementById('openBtn');
      var note = document.getElementById('note');
      if (w) {{
        btn.disabled = true;
        btn.textContent = 'Monitoring Window Opened';
        note.textContent = 'You may now go back to your course and start your exam.';
      }} else {{
        note.innerHTML = 'Popup blocked. <a href="{monitor_url}" target="_blank" style="color:#4a72ff;font-weight:600">Click here</a> to open it, then return to your exam.';
        note.style.color = '#dc2626';
      }}
    }}
  </script>
</body>
</html>"""
    return HttpResponse(html)


def _create_session_token(session_id: str) -> str:
    from datetime import timedelta
    from django.utils import timezone
    import jwt as pyjwt

    payload = {
        'token_type': 'session',
        'session_id': session_id,
        'iat': timezone.now(),
        'exp': timezone.now() + timedelta(
            hours=getattr(settings, 'SESSION_TOKEN_LIFETIME_HRS', 12)
        ),
    }
    return pyjwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
