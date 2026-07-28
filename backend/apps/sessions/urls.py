from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FlaggedEventViewSet, ProctorDashboardView, ProctoringSessionViewSet

session_router = DefaultRouter()
session_router.register('', ProctoringSessionViewSet, basename='session')

flag_router = DefaultRouter()
flag_router.register('', FlaggedEventViewSet, basename='flag')

urlpatterns = [
    path('dashboard/', ProctorDashboardView.as_view(), name='proctor_dashboard'),
    path('flags/', include(flag_router.urls)),
    path('', include(session_router.urls)),
]
