from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminFlagAnalyticsView,
    AdminOverviewView,
    EndSessionByTokenView,
    FlaggedEventViewSet,
    ProctorDashboardView,
    ProctoringSessionViewSet,
    SnapshotTimelineView,
)

session_router = DefaultRouter()
session_router.register('', ProctoringSessionViewSet, basename='session')

flag_router = DefaultRouter()
flag_router.register('', FlaggedEventViewSet, basename='flag')

urlpatterns = [
    path('dashboard/', ProctorDashboardView.as_view(), name='proctor_dashboard'),
    path('admin/overview/', AdminOverviewView.as_view(), name='admin_overview'),
    path('admin/flag-analytics/', AdminFlagAnalyticsView.as_view(), name='admin_flag_analytics'),
    path('end-by-token/', EndSessionByTokenView.as_view(), name='end_session_by_token'),
    path('<uuid:session_id>/snapshots/', SnapshotTimelineView.as_view(), name='session_snapshots'),
    path('flags/', include(flag_router.urls)),
    path('', include(session_router.urls)),
]
