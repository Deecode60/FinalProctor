from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FlaggedEventViewSet, ProctoringSessionViewSet

session_router = DefaultRouter()
session_router.register('', ProctoringSessionViewSet, basename='session')

flag_router = DefaultRouter()
flag_router.register('', FlaggedEventViewSet, basename='flag')

# flags/ MUST be listed before the empty-prefix session router.
# If the session router were first, Django would match "flags" as a session pk
# (pk='flags') before the flags/ prefix could be evaluated.
urlpatterns = [
    path('flags/', include(flag_router.urls)),
    path('', include(session_router.urls)),
]
