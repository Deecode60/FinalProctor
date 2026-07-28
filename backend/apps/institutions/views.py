from rest_framework import permissions, serializers, viewsets

from apps.accounts.permissions import IsInstitutionAdminOrReadOnly
from .models import AcademicSession, Course, Department, Faculty
from .serializers import AcademicSessionSerializer, CourseSerializer, DepartmentSerializer, FacultySerializer


class AcademicSessionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AcademicSessionSerializer
    permission_classes = (permissions.IsAuthenticated,)
    queryset = AcademicSession.objects.all().order_by('name')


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
        return Department.objects.filter(
            faculty__institution=self.request.user.institution
        ).select_related('faculty__institution')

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
        return Course.objects.filter(
            department__faculty__institution=self.request.user.institution
        ).select_related('department__faculty__institution')

    def perform_create(self, serializer):
        department = serializer.validated_data['department']
        if department.faculty.institution != self.request.user.institution:
            raise serializers.ValidationError(
                {'department': 'This department does not belong to your institution.'}
            )
        serializer.save()
