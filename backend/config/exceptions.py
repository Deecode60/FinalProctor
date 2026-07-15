from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is None:
        return None

    code = getattr(exc, 'default_code', 'error')

    # Field-level validation errors — preserve every field name
    if response.status_code == status.HTTP_400_BAD_REQUEST and isinstance(response.data, dict):
        fields = {}
        general = []

        for key, value in response.data.items():
            msg = _extract_message(value)
            if key == 'non_field_errors':
                general.append(msg)
            else:
                fields[key] = msg

        payload = {'error': {'code': code}}
        if fields:
            payload['error']['fields'] = fields
        if general:
            payload['error']['message'] = ' '.join(general)

        response.data = payload
        return response

    # All other errors (401, 403, 404, 500 …) — single message
    response.data = {
        'error': {
            'code': code,
            'message': _extract_message(response.data),
        }
    }
    return response


def _extract_message(value) -> str:
    if isinstance(value, list):
        return ' '.join(_extract_message(v) for v in value)
    if isinstance(value, dict):
        return ' '.join(_extract_message(v) for v in value.values())
    return str(value)
