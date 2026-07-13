from django.db import connection
from django.http import JsonResponse
from django.views import View

import redis as redis_lib
from django.conf import settings


class HealthCheckView(View):
    def get(self, request):
        checks = {}
        status = 200

        try:
            connection.ensure_connection()
            checks['database'] = 'ok'
        except Exception as exc:
            checks['database'] = str(exc)
            status = 503

        try:
            r = redis_lib.from_url(settings.REDIS_URL, socket_connect_timeout=1)
            r.ping()
            checks['redis'] = 'ok'
        except Exception as exc:
            checks['redis'] = str(exc)
            status = 503

        return JsonResponse({'status': 'ok' if status == 200 else 'degraded', **checks}, status=status)
