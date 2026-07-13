from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CourseViewSet, DepartmentViewSet, FacultyViewSet

router = DefaultRouter()
router.register('faculties', FacultyViewSet, basename='faculty')
router.register('departments', DepartmentViewSet, basename='department')
router.register('courses', CourseViewSet, basename='course')

urlpatterns = [path('', include(router.urls))]
