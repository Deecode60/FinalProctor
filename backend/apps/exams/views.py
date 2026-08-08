from datetime import datetime as _dt, timedelta as _td

from django.utils import timezone
from rest_framework import generics, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsProctor
from .models import ExamProctor, ExamRecord
from .serializers import (
    ExamProctorSerializer,
    ExamRecordCreateSerializer,
    ExamRecordSerializer,
    MyExamSerializer,
)


def _filter_by_status(qs, status_filter):
    """Filter a queryset of ExamRecord by time-window status."""
    now = timezone.now()
    keep_ids = []
    for e in qs:
        start = timezone.make_aware(_dt.combine(e.scheduled_date, e.scheduled_time))
        end = start + _td(minutes=e.duration_minutes)
        if status_filter == 'upcoming' and now < start:
            keep_ids.append(e.pk)
        elif status_filter == 'active' and start <= now < end:
            keep_ids.append(e.pk)
        elif status_filter == 'completed' and now >= end:
            keep_ids.append(e.pk)
    return qs.filter(pk__in=keep_ids)


class MyExamsView(generics.ListAPIView):
    serializer_class = MyExamSerializer
    permission_classes = (permissions.IsAuthenticated, IsProctor)

    def get_queryset(self):
        user = self.request.user
        exam_ids = ExamProctor.objects.filter(
            proctor=user
        ).values_list('exam_record_id', flat=True)

        qs = ExamRecord.objects.filter(
            id__in=exam_ids,
            institution=user.institution,
        ).select_related('course', 'academic_session').prefetch_related('sessions')

        session_id = self.request.query_params.get('session_id')
        if session_id:
            qs = qs.filter(academic_session_id=session_id)

        semester = self.request.query_params.get('semester')
        if semester:
            qs = qs.filter(semester=semester)

        status_filter = self.request.query_params.get('status')
        if status_filter in ('active', 'upcoming', 'completed'):
            qs = _filter_by_status(qs, status_filter)

        return qs.order_by('-scheduled_date', '-scheduled_time')


class ExamRecordViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get_queryset(self):
        qs = ExamRecord.objects.filter(
            institution=self.request.user.institution
        ).select_related(
            'course__department__faculty', 'institution', 'academic_session'
        ).prefetch_related('assigned_proctors__proctor', 'sessions')

        session_id = self.request.query_params.get('session_id')
        if session_id:
            qs = qs.filter(academic_session_id=session_id)

        semester = self.request.query_params.get('semester')
        if semester:
            qs = qs.filter(semester=semester)

        faculty_id = self.request.query_params.get('faculty')
        if faculty_id:
            qs = qs.filter(course__department__faculty_id=faculty_id)

        dept_id = self.request.query_params.get('department')
        if dept_id:
            qs = qs.filter(course__department_id=dept_id)

        status_filter = self.request.query_params.get('status')
        if status_filter in ('active', 'upcoming', 'completed'):
            qs = _filter_by_status(qs, status_filter)

        return qs

    def get_serializer_class(self):
        if self.action == 'create':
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

    @action(detail=True, methods=['post'], url_path='bulk-assign-proctors')
    def bulk_assign_proctors(self, request, pk=None):
        """Replace the entire proctor assignment list for this exam in one call."""
        exam = self.get_object()
        proctor_ids = request.data.get('proctor_ids', [])

        if not isinstance(proctor_ids, list):
            raise serializers.ValidationError({'proctor_ids': 'Must be a list of proctor IDs.'})

        from apps.accounts.models import User
        valid_proctors = list(User.objects.filter(
            pk__in=proctor_ids,
            institution=request.user.institution,
            role='proctor',
        ))
        valid_ids = {str(p.id) for p in valid_proctors}
        invalid = [pid for pid in proctor_ids if str(pid) not in valid_ids]
        if invalid:
            raise serializers.ValidationError(
                {'proctor_ids': f'Invalid or out-of-institution proctor IDs: {invalid}'}
            )

        ExamProctor.objects.filter(exam_record=exam).delete()
        created = [
            ExamProctor.objects.create(exam_record=exam, proctor=proctor)
            for proctor in valid_proctors
        ]
        return Response(ExamProctorSerializer(created, many=True).data, status=201)

    @action(detail=True, methods=['get'], url_path='monitor')
    def monitor(self, request, pk=None):
        """Admin read-only oversight view for a live exam."""
        from apps.accounts.models import User
        from apps.sessions.models import EventLog, FlaggedEvent, ProctoringSession

        from apps.sessions.utils import exam_session_q

        exam = self.get_object()
        now = timezone.now()

        all_session_ids = list(
            ProctoringSession.objects.filter(exam_session_q(exam)).values_list('id', flat=True)
        )

        students_online = ProctoringSession.objects.filter(
            id__in=all_session_ids,
            status=ProctoringSession.Status.ACTIVE,
        ).count()

        students_disconnected = ProctoringSession.objects.filter(
            id__in=all_session_ids,
        ).exclude(status=ProctoringSession.Status.ACTIVE).count()

        flags_open = FlaggedEvent.objects.filter(
            log__session_id__in=all_session_ids,
            status=FlaggedEvent.Status.PENDING,
        ).count()

        flags_resolved = FlaggedEvent.objects.filter(
            log__session_id__in=all_session_ids,
            status=FlaggedEvent.Status.REVIEWED,
        ).count()

        exam_start = timezone.make_aware(
            timezone.datetime.combine(exam.scheduled_date, exam.scheduled_time)
        )
        elapsed_mins = max(0, (now - exam_start).total_seconds() / 60)
        progress_pct = min(100, int(elapsed_mins / exam.duration_minutes * 100))

        # Per-proctor breakdown
        proctor_ids = list(
            exam.assigned_proctors.values_list('proctor_id', flat=True)
        )
        proctor_count = max(1, len(proctor_ids))
        proctors_data = []
        for proctor in User.objects.filter(id__in=proctor_ids):
            # Approximate students per proctor by splitting active count evenly
            proctors_data.append({
                'id': str(proctor.id),
                'name': proctor.name,
                'students_assigned': students_online // proctor_count,
                'open_flags': FlaggedEvent.objects.filter(
                    log__session_id__in=all_session_ids,
                    log__session__status=ProctoringSession.Status.ACTIVE,
                    status=FlaggedEvent.Status.PENDING,
                ).count() // proctor_count,
            })

        # Recent activity log — latest 20 flagged events for this exam
        recent_logs = EventLog.objects.filter(
            session_id__in=all_session_ids,
            flag__isnull=False,
        ).select_related('session', 'flag').order_by('-timestamp')[:20]

        activity = [
            {
                'timestamp': log.timestamp.isoformat(),
                'event_type': log.event_type,
                'student_name': log.session.lms_student_name,
                'confidence': log.confidence_score,
                'flag_status': log.flag.status,
            }
            for log in recent_logs
        ]

        return Response({
            'exam_id': str(exam.id),
            'exam_name': exam.exam_name,
            'exam_code': exam.exam_code,
            'scheduled_date': exam.scheduled_date.isoformat(),
            'scheduled_time': exam.scheduled_time.strftime('%H:%M'),
            'progress_pct': progress_pct,
            'students_online': students_online,
            'students_disconnected': students_disconnected,
            'flags_open': flags_open,
            'flags_resolved': flags_resolved,
            'proctors': proctors_data,
            'recent_activity': activity,
        })
