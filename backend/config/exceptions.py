from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        error_code = getattr(exc, 'default_code', 'error')
        payload = {
            'error': {
                'code': error_code,
                'message': _flatten(response.data),
            }
        }
        response.data = payload

    return response


def _flatten(data):
    if isinstance(data, list):
        return ' '.join(str(i) for i in data)
    if isinstance(data, dict):
        parts = []
        for v in data.values():
            parts.append(_flatten(v))
        return ' '.join(parts)
    return str(data)
