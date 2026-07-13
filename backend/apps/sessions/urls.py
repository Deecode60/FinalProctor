from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FlaggedEventViewSet, ProctoringSessionViewSet

router = DefaultRouter()
router.register('', ProctoringSessionViewSet, basename='session')
router.register('flags', FlaggedEventViewSet, basename='flag')

urlpatterns = [path('', include(router.urls))]
