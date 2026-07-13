from django.urls import re_path

from consumers.monitoring import MonitoringConsumer
from consumers.proctor import ProctorConsumer

websocket_urlpatterns = [
    re_path(r'ws/monitor/(?P<session_id>[0-9a-f-]+)/$', MonitoringConsumer.as_asgi()),
    re_path(r'ws/proctor/$', ProctorConsumer.as_asgi()),
]
