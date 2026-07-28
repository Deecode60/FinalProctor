from django.utils import timezone
from rest_framework import generics, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsProctor
from .models import ExamProctor, ExamRecord
from .serializers import ExamProctorSerializer, ExamRecordCreateSerializer, ExamRecordSerializer, MyExamSerializer


class MyExamsView(generics.ListAPIView):
    serializer_class = MyExamSerializer
    permission_classes = (permissions.IsAuthenticated, IsProctor)

    def get_queryset(self):
        user = self.request.user

        # A proctor sees only the exams they are explicitly assigned to
        exam_ids = ExamProctor.objects.filter(
            proctor=user
        ).values_list('exam_record_id', flat=True)

        qs = ExamRecord.objects.filter(
            id__in=exam_ids,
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
            today = timezone.now().date()
            qs = qs.filter(scheduled_date__lt=today).exclude(sessions__status='active').distinct()

        return qs.order_by('-scheduled_date', '-scheduled_time')


class ExamRecordViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get_queryset(self):
        return ExamRecord.objects.filter(
            institution=self.request.user.institution
        ).select_related('course__department__faculty', 'institution').prefetch_related('assigned_proctors__proctor')

    def get_serializer_class(self):
        if self.action in ('create',):
            return ExamRecordCreateSerializer
        return ExamRecordSerializer

    @action(detail=True, methods=['get'], url_path='proctors')
    def proctors(self, request, pk=None):
        exam = self.get_object()
        qs = ExamProctor.objects.filter(exam_record=exam).select_related('proctor')
        return Response(ExamProctorSerializer(qs, many=True).data)

    @action(detail=True, methods=['post'], url_path='assign-proctor')
    def assign_proctor(self, request, pk=None):
        exam = self.get_object()
        proctor_id = request.data.get('proctor')
        if not proctor_id:
            raise serializers.ValidationError({'proctor': 'This field is required.'})

        from apps.accounts.models import User
        try:
            proctor = User.objects.get(
                pk=proctor_id,
                institution=request.user.institution,
                role='proctor',
            )
        except User.DoesNotExist:
            raise serializers.ValidationError(
                {'proctor': 'Proctor not found in your institution.'}
            )

        ep, created = ExamProctor.objects.get_or_create(exam_record=exam, proctor=proctor)
        if not created:
            raise serializers.ValidationError(
                {'proctor': 'This proctor is already assigned to this exam.'}
            )
        return Response(ExamProctorSerializer(ep).data, status=201)

    @action(detail=True, methods=['post'], url_path='remove-proctor')
    def remove_proctor(self, request, pk=None):
        exam = self.get_object()
        proctor_id = request.data.get('proctor')
        if not proctor_id:
            raise serializers.ValidationError({'proctor': 'This field is required.'})

        deleted, _ = ExamProctor.objects.filter(
            exam_record=exam,
            proctor_id=proctor_id,
        ).delete()

        if not deleted:
            raise serializers.ValidationError(
                {'proctor': 'This proctor is not assigned to this exam.'}
            )
        return Response(status=204)
