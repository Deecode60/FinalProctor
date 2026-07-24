from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsInstitutionAdminOrReadOnly
from .models import AcademicSession, Course, CourseProctor, Department, Faculty
from .serializers import AcademicSessionSerializer, CoursePrctorSerializer, CourseSerializer, DepartmentSerializer, FacultySerializer


class AcademicSessionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AcademicSessionSerializer
    permission_classes = (permissions.IsAuthenticated,)
    queryset = AcademicSession.objects.all().order_by('-created_at')


class FacultyViewSet(viewsets.ModelViewSet):
    serializer_class = FacultySerializer
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdminOrReadOnly)

    def get_queryset(self):
        return Faculty.objects.filter(
            institution=self.request.user.institution
        ).select_related('institution')

    def perform_create(self, serializer):
        # Institution is always taken from the logged-in admin — never from request body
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
        # Ensure the faculty belongs to the admin's institution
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
        # Ensure the department belongs to the admin's institution
        if department.faculty.institution != self.request.user.institution:
            raise serializers.ValidationError(
                {'department': 'This department does not belong to your institution.'}
            )
        serializer.save()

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
        proctor = serializer.validated_data['proctor']
        if proctor.institution_id != request.user.institution_id:
            raise serializers.ValidationError(
                {'proctor': 'This proctor does not belong to your institution.'}
            )
        serializer.save()
        return Response(serializer.data, status=201)
