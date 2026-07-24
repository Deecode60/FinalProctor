from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import ExamRecordViewSet, MyExamsView

router = DefaultRouter()
router.register('', ExamRecordViewSet, basename='exam')

urlpatterns = [
    path('my-exams/', MyExamsView.as_view(), name='my_exams'),
    path('', include(router.urls)),
]
