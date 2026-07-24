from django.db import IntegrityError
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsProctor
from apps.institutions.models import CourseProctor
from .models import ExamProctor, ExamRecord
from .serializers import ExamProctorSerializer, ExamRecordCreateSerializer, ExamRecordSerializer, MyExamSerializer


class MyExamsView(generics.ListAPIView):
    serializer_class = MyExamSerializer
    permission_classes = (permissions.IsAuthenticated, IsProctor)

    def get_queryset(self):
        user = self.request.user

        # Exams specifically assigned to this proctor via ExamProctor
        direct_ids = ExamProctor.objects.filter(
            proctor=user
        ).values_list('exam_record_id', flat=True)

        # Exams on courses where this proctor is a default (CourseProctor),
        # but only for exams that have NO specific ExamProctor assignments at all
        # (those fall back to course-level defaults per ExamRecord.get_proctors())
        default_course_ids = CourseProctor.objects.filter(
            proctor=user
        ).values_list('course_id', flat=True)

        exams_with_specific_proctors = ExamProctor.objects.values_list(
            'exam_record_id', flat=True
        )

        fallback_ids = ExamRecord.objects.filter(
            course_id__in=default_course_ids,
            institution=user.institution,
        ).exclude(
            id__in=exams_with_specific_proctors
        ).values_list('id', flat=True)

        qs = ExamRecord.objects.filter(
            Q(id__in=direct_ids) | Q(id__in=fallback_ids),
            institution=user.institution,
        ).select_related('course', 'academic_session').prefetch_related('sessions')

        session_id = self.request.query_params.get('academic_session')
        if session_id:
            qs = qs.filter(academic_session_id=session_id)

        semester = self.request.query_params.get('semester')
        if semester:
            qs = qs.filter(semester=semester)

        status_filter = self.request.query_params.get('status')
        if status_filter == 'active':
            qs = qs.filter(sessions__status='active').distinct()
        elif status_filter == 'upcoming':
            today = timezone.now().date()
            qs = qs.filter(scheduled_date__gte=today).exclude(sessions__status='active').distinct()
        elif status_filter == 'completed':
            # An exam is only "completed" when it has actually run (has sessions)
            # and none of those sessions are still active.
            qs = qs.filter(sessions__isnull=False).exclude(sessions__status='active').distinct()

        return qs.order_by('-scheduled_date', '-scheduled_time')


class ExamRecordViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get_queryset(self):
        return ExamRecord.objects.filter(
            institution=self.request.user.institution
        ).select_related('course__department__faculty', 'institution').prefetch_related(
            'assigned_proctors__proctor'
        )

    def get_serializer_class(self):
        if self.action in ('create',):
            return ExamRecordCreateSerializer
        return ExamRecordSerializer

    @action(detail=True, methods=['post'], url_path='assign-proctor')
    def assign_proctor(self, request, pk=None):
        exam = self.get_object()
        serializer = ExamProctorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        proctor = serializer.validated_data['proctor']
        if proctor.institution_id != request.user.institution_id:
            raise serializers.ValidationError(
                {'proctor': 'This proctor does not belong to your institution.'}
            )
        try:
            serializer.save(exam_record=exam)
        except IntegrityError:
            return Response(
                {'detail': 'This proctor is already assigned to this exam.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['delete'], url_path='remove-proctor/(?P<proctor_id>[^/.]+)')
    def remove_proctor(self, request, pk=None, proctor_id=None):
        exam = self.get_object()
        ExamProctor.objects.filter(exam_record=exam, proctor_id=proctor_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
