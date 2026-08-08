from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsInstitutionAdminOrReadOnly
from .models import AcademicSession, Course, Department, Faculty
from .serializers import (
    AcademicSessionSerializer,
    CourseSerializer,
    DepartmentSerializer,
    FacultySerializer,
)


class AcademicSessionViewSet(viewsets.ModelViewSet):
    serializer_class = AcademicSessionSerializer

    def get_permissions(self):
        if self.action in ('create', 'update', 'partial_update', 'destroy', 'set_current'):
            return [permissions.IsAuthenticated(), IsInstitutionAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = AcademicSession.objects.filter(
            institution=self.request.user.institution
        )
        if self.request.query_params.get('current') == 'true':
            qs = qs.filter(is_current=True)
        return qs

    def perform_create(self, serializer):
        serializer.save(institution=self.request.user.institution)

    def destroy(self, request, *args, **kwargs):
        session = self.get_object()
        if session.exam_records.exists():
            raise serializers.ValidationError(
                'Cannot delete a session that has linked exams. Remove all exams first.'
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'], url_path='set-current')
    def set_current(self, request, pk=None):
        session = self.get_object()
        session.is_current = True
        session.save()  # AcademicSession.save() clears other is_current flags for this institution
        return Response(AcademicSessionSerializer(session).data)


class FacultyViewSet(viewsets.ModelViewSet):
    serializer_class = FacultySerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdminOrReadOnly)

    def get_queryset(self):
        return Faculty.objects.filter(
            institution=self.request.user.institution
        ).select_related('institution')

    def perform_create(self, serializer):
        serializer.save(institution=self.request.user.institution)


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdminOrReadOnly)

    def get_queryset(self):
        qs = Department.objects.filter(
            faculty__institution=self.request.user.institution
        ).select_related('faculty__institution')

        faculty_id = self.request.query_params.get('faculty')
        if faculty_id:
            qs = qs.filter(faculty_id=faculty_id)

        return qs

    def perform_create(self, serializer):
        faculty = serializer.validated_data['faculty']
        if faculty.institution != self.request.user.institution:
            raise serializers.ValidationError(
                {'faculty': 'This faculty does not belong to your institution.'}
            )
        serializer.save()


class CourseViewSet(viewsets.ModelViewSet):
    serializer_class = CourseSerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdminOrReadOnly)

    def get_queryset(self):
        qs = Course.objects.filter(
            department__faculty__institution=self.request.user.institution
        ).select_related('department__faculty__institution')

        faculty_id = self.request.query_params.get('faculty')
        if faculty_id:
            qs = qs.filter(department__faculty_id=faculty_id)

        dept_id = self.request.query_params.get('department')
        if dept_id:
            qs = qs.filter(department_id=dept_id)

        semester = self.request.query_params.get('semester')
        if semester:
            qs = qs.filter(semester=semester)

        return qs

    def perform_create(self, serializer):
        department = serializer.validated_data['department']
        if department.faculty.institution != self.request.user.institution:
            raise serializers.ValidationError(
                {'department': 'This department does not belong to your institution.'}
            )
        serializer.save()
