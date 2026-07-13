from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsSameInstitution
from .models import Course, CourseProctor, Department, Faculty
from .serializers import CoursePrctorSerializer, CourseSerializer, DepartmentSerializer, FacultySerializer


class InstitutionScopedMixin:
    """Automatically filter queryset to the request user's institution."""

    institution_fk = 'institution'

    def get_institution_filter(self):
        return {self.institution_fk: self.request.user.institution}

    def get_queryset(self):
        return self.queryset.filter(**self.get_institution_filter())

    def perform_create(self, serializer):
        serializer.save(**self.get_institution_filter())


class FacultyViewSet(InstitutionScopedMixin, viewsets.ModelViewSet):
    queryset = Faculty.objects.select_related('institution')
    serializer_class = FacultySerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get_queryset(self):
        return Department.objects.filter(
            faculty__institution=self.request.user.institution
        ).select_related('faculty')


class CourseViewSet(viewsets.ModelViewSet):
    serializer_class = CourseSerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get_queryset(self):
        return Course.objects.filter(
            department__faculty__institution=self.request.user.institution
        ).select_related('department__faculty')

    @action(detail=True, methods=['get'], url_path='proctors')
    def proctors(self, request, pk=None):
        course = self.get_object()
        qs = CourseProctor.objects.filter(course=course).select_related('proctor')
        return Response(CoursePrctorSerializer(qs, many=True).data)

    @action(detail=True, methods=['post'], url_path='assign-proctor')
    def assign_proctor(self, request, pk=None):
        course = self.get_object()
        serializer = CoursePrctorSerializer(data={**request.data, 'course': course.pk})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=201)
