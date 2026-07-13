from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ExamRecordViewSet

router = DefaultRouter()
router.register('', ExamRecordViewSet, basename='exam')

urlpatterns = [path('', include(router.urls))]
