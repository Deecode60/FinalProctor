import json

from django.conf import settings
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsInstitutionAdmin, IsProctor
from .models import EventLog, FlaggedEvent, PeriodicSnapshot, ProctoringSession
from .utils import exam_session_q
from .serializers import (
    FlaggedEventSerializer,
    PeriodicSnapshotSerializer,
    ProctoringSessionListSerializer,
    ProctoringSessionSerializer,
    ReviewFlagSerializer,
)


class ProctoringSessionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Proctors and admins can list/retrieve sessions within their institution.
    Sessions are created by the LTI launch flow, not by API.
    """
    permission_classes = (permissions.IsAuthenticated, IsProctor)

    def get_queryset(self):
        qs = ProctoringSession.objects.filter(
            institution=self.request.user.institution
        ).select_related('exam_record', 'institution')

        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)

        risk_filter = self.request.query_params.get('risk_score')
        if risk_filter:
            qs = qs.filter(risk_score=risk_filter)

        exam_record_id = self.request.query_params.get('exam_record')
        if exam_record_id:
            try:
                from apps.exams.models import ExamRecord
                exam = ExamRecord.objects.get(pk=exam_record_id, institution=self.request.user.institution)
                qs = qs.filter(exam_session_q(exam))
            except ExamRecord.DoesNotExist:
                qs = qs.filter(exam_record_id=exam_record_id)

        return qs.order_by('-started_at')

    def get_serializer_class(self):
        if self.action == 'list':
            return ProctoringSessionListSerializer
        return ProctoringSessionSerializer

    @action(detail=True, methods=['post'], url_path='terminate')
    def terminate(self, request, pk=None):
        session = self.get_object()
        if session.status != ProctoringSession.Status.ACTIVE:
            return Response({'detail': 'Session is not active.'}, status=status.HTTP_400_BAD_REQUEST)
        session.ended_at = timezone.now()
        session.status = ProctoringSession.Status.TERMINATED
        session.risk_score = session.compute_risk_score()
        session.save(update_fields=['ended_at', 'status', 'risk_score'])
        return Response({'detail': 'Session terminated.'})


class FlaggedEventViewSet(viewsets.ReadOnlyModelViewSet):
    """Proctors review flagged events."""
    serializer_class = FlaggedEventSerializer
    permission_classes = (permissions.IsAuthenticated, IsProctor)
    pagination_class = None

    def get_queryset(self):
        exam_record_id = self.request.query_params.get('exam_record')

        if exam_record_id:
            try:
                from apps.exams.models import ExamRecord
                exam = ExamRecord.objects.get(pk=exam_record_id, institution=self.request.user.institution)
                session_ids = ProctoringSession.objects.filter(exam_session_q(exam)).values_list('id', flat=True)
                return FlaggedEvent.objects.filter(
                    log__session_id__in=session_ids,
                ).select_related('log__session', 'reviewed_by').order_by('-flagged_at')
            except ExamRecord.DoesNotExist:
                return FlaggedEvent.objects.filter(
                    log__session__institution=self.request.user.institution,
                    log__session__exam_record_id=exam_record_id,
                ).select_related('log__session', 'reviewed_by').order_by('-flagged_at')

        return FlaggedEvent.objects.filter(
            log__session__institution=self.request.user.institution,
        ).select_related('log__session', 'reviewed_by').order_by('-flagged_at')

    @action(detail=False, methods=['get'], url_path='open-count')
    def open_count(self, request):
        count = FlaggedEvent.objects.filter(
            log__session__institution=request.user.institution,
            status=FlaggedEvent.Status.PENDING,
        ).count()
        return Response({'open_flags': count})

    @action(detail=True, methods=['post'], url_path='review')
    def review(self, request, pk=None):
        flag = self.get_object()

        if flag.status == FlaggedEvent.Status.REVIEWED:
            return Response({'detail': 'Already reviewed.'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = ReviewFlagSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        from django.db import models as db_models
        flag.verdict = serializer.validated_data['verdict']
        flag.comments = serializer.validated_data.get('comments', '')
        flag.status = FlaggedEvent.Status.REVIEWED
        flag.reviewed_by = request.user
        flag.reviewed_at = timezone.now()
        flag.save(update_fields=['verdict', 'comments', 'status', 'reviewed_by', 'reviewed_at'])

        session = flag.log.session
        if flag.verdict == FlaggedEvent.Verdict.VALID:
            ProctoringSession.objects.filter(pk=session.pk).update(
                confirmed_flags=db_models.F('confirmed_flags') + 1
            )
        return Response(FlaggedEventSerializer(flag).data)

    @action(detail=True, methods=['post'], url_path='escalate')
    def escalate(self, request, pk=None):
        flag = self.get_object()
        flag.escalated_at = timezone.now()
        flag.save(update_fields=['escalated_at'])
        return Response({'detail': 'Escalated.'})


class SnapshotTimelineView(APIView):
    """
    Return all periodic snapshots for a single proctoring session.
    Used by the proctor to view the identity audit trail (proof the same student
    was present throughout the exam).
    GET /sessions/<session_id>/snapshots/
    """
    permission_classes = (permissions.IsAuthenticated, IsProctor)

    def get(self, request, session_id):
        try:
            session = ProctoringSession.objects.get(
                id=session_id,
                institution=request.user.institution,
            )
        except ProctoringSession.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)

        snapshots = PeriodicSnapshot.objects.filter(session=session).order_by('captured_at')
        serializer = PeriodicSnapshotSerializer(snapshots, many=True, context={'request': request})
        return Response(serializer.data)


class ProctorDashboardView(APIView):
    permission_classes = (permissions.IsAuthenticated, IsProctor)

    def get(self, request):
        from apps.exams.models import ExamProctor, ExamRecord

        user = request.user
        today = timezone.now().date()

        assigned_ids = list(
            ExamProctor.objects.filter(proctor=user).values_list('exam_record_id', flat=True)
        )

        # Live count includes ALL active sessions for the institution —
        # LTI sessions with no ExamRecord link must also be visible.
        live_count = ProctoringSession.objects.filter(
            institution=user.institution,
            status=ProctoringSession.Status.ACTIVE,
        ).count()

        completed_count = ExamRecord.objects.filter(
            id__in=assigned_ids,
            scheduled_date__lt=today,
        ).count()
        upcoming_count = ExamRecord.objects.filter(
            id__in=assigned_ids,
            scheduled_date__gte=today,
        ).count()

        open_flags = FlaggedEvent.objects.filter(
            log__session__institution=user.institution,
            status=FlaggedEvent.Status.PENDING,
        ).count()

        todays_exams = ExamRecord.objects.filter(
            id__in=assigned_ids,
            scheduled_date=today,
        ).select_related('course', 'academic_session').prefetch_related('sessions')

        todays_data = [
            {
                'id': str(e.id),
                'exam_name': e.exam_name,
                'exam_code': e.exam_code,
                'course_code': e.course.course_code if e.course else '',
                'scheduled_time': e.scheduled_time.strftime('%H:%M'),
                'status': 'active' if e.sessions.filter(status='active').exists() else 'upcoming',
            }
            for e in todays_exams
        ]

        recent_flags = FlaggedEvent.objects.filter(
            log__session__institution=user.institution,
            status=FlaggedEvent.Status.PENDING,
        ).select_related('log__session', 'reviewed_by').order_by('-flagged_at')[:5]

        return Response({
            'assigned_exams': len(assigned_ids),
            'upcoming_exams': upcoming_count,
            'live_sessions': live_count,
            'open_flags': open_flags,
            'completed_sessions': completed_count,
            'todays_exams': todays_data,
            'recent_flags': FlaggedEventSerializer(recent_flags, many=True).data,
        })


class AdminOverviewView(APIView):
    """Session-scoped dashboard stats for the institution admin."""
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get(self, request):
        from apps.exams.models import ExamProctor, ExamRecord
        from apps.accounts.models import User

        institution = request.user.institution
        session_id = request.query_params.get('session_id')
        today = timezone.now().date()

        exam_qs = ExamRecord.objects.filter(institution=institution)
        if session_id:
            exam_qs = exam_qs.filter(academic_session_id=session_id)

        exam_ids = list(exam_qs.values_list('id', flat=True))

        total_exams = len(exam_ids)

        proctors_involved = ExamProctor.objects.filter(
            exam_record_id__in=exam_ids
        ).values('proctor_id').distinct().count()

        # Count ALL active proctoring sessions for the institution (includes LTI sessions
        # that may not be linked to an ExamRecord).
        live_now = ProctoringSession.objects.filter(
            institution=institution,
            status=ProctoringSession.Status.ACTIVE,
        ).count()

        open_flags = FlaggedEvent.objects.filter(
            log__session__institution=institution,
            status=FlaggedEvent.Status.PENDING,
        ).count()

        # Today's exams list (only meaningful when session_id is the current session)
        todays_exams = []
        for exam in exam_qs.filter(scheduled_date=today).select_related('course').prefetch_related(
            'assigned_proctors', 'sessions'
        ):
            is_active = exam.sessions.filter(status=ProctoringSession.Status.ACTIVE).exists()
            todays_exams.append({
                'id': str(exam.id),
                'exam_name': exam.exam_name,
                'exam_code': exam.exam_code,
                'course_code': exam.course.course_code if exam.course else '',
                'scheduled_time': exam.scheduled_time.strftime('%H:%M'),
                'status': 'active' if is_active else 'upcoming',
                'proctor_count': exam.assigned_proctors.count(),
                'students_online': exam.sessions.filter(
                    status=ProctoringSession.Status.ACTIVE
                ).count(),
            })

        # Proctor workload — per-proctor open flag count within this session's exams
        proctor_ids = list(
            ExamProctor.objects.filter(exam_record_id__in=exam_ids)
            .values_list('proctor_id', flat=True).distinct()
        )
        workload = []
        for proctor in User.objects.filter(id__in=proctor_ids):
            proctor_exam_ids = list(
                ExamProctor.objects.filter(
                    proctor=proctor, exam_record_id__in=exam_ids
                ).values_list('exam_record_id', flat=True)
            )
            workload.append({
                'proctor_id': str(proctor.id),
                'name': proctor.name,
                'assigned_exams': len(proctor_exam_ids),
                'open_flags': FlaggedEvent.objects.filter(
                    log__session__exam_record_id__in=proctor_exam_ids,
                    status=FlaggedEvent.Status.PENDING,
                ).count(),
            })
        workload.sort(key=lambda x: -x['open_flags'])

        return Response({
            'total_exams': total_exams,
            'proctors_involved': proctors_involved,
            'live_now': live_now,
            'open_flags': open_flags,
            'todays_exams': todays_exams,
            'proctor_workload': workload,
        })


class AdminFlagAnalyticsView(APIView):
    """Aggregate flag statistics for the institution admin, scoped to a session."""
    permission_classes = (permissions.IsAuthenticated, IsInstitutionAdmin)

    def get(self, request):
        from apps.exams.models import ExamProctor, ExamRecord
        from apps.accounts.models import User

        institution = request.user.institution
        session_id = request.query_params.get('session_id')

        exam_qs = ExamRecord.objects.filter(institution=institution)
        if session_id:
            exam_qs = exam_qs.filter(academic_session_id=session_id)
        exam_ids = list(exam_qs.values_list('id', flat=True))

        flags_qs = FlaggedEvent.objects.filter(
            log__session__institution=institution,
        )
        total_flags = flags_qs.count()
        open_flags = flags_qs.filter(status=FlaggedEvent.Status.PENDING).count()
        resolved_flags = flags_qs.filter(status=FlaggedEvent.Status.REVIEWED).count()

        # Breakdown by AI detection event type
        type_breakdown = list(
            EventLog.objects.filter(
                session__institution=institution,
                flag__isnull=False,
            ).values('event_type').annotate(count=Count('id')).order_by('-count')
        )

        # Severity based on confidence score thresholds
        flagged_logs = EventLog.objects.filter(
            session__institution=institution,
            flag__isnull=False,
        )
        severity_breakdown = {
            'high': flagged_logs.filter(confidence_score__gte=0.7).count(),
            'medium': flagged_logs.filter(
                confidence_score__gte=0.4, confidence_score__lt=0.7
            ).count(),
            'low': flagged_logs.filter(
                Q(confidence_score__lt=0.4) | Q(confidence_score__isnull=True)
            ).count(),
        }

        # Per-proctor open flag backlog
        proctor_ids = list(
            ExamProctor.objects.filter(exam_record_id__in=exam_ids)
            .values_list('proctor_id', flat=True).distinct()
        )
        proctor_backlog = []
        for proctor in User.objects.filter(id__in=proctor_ids):
            proctor_exam_ids = list(
                ExamProctor.objects.filter(
                    proctor=proctor, exam_record_id__in=exam_ids
                ).values_list('exam_record_id', flat=True)
            )
            proctor_backlog.append({
                'proctor_id': str(proctor.id),
                'name': proctor.name,
                'open_flags': FlaggedEvent.objects.filter(
                    log__session__exam_record_id__in=proctor_exam_ids,
                    status=FlaggedEvent.Status.PENDING,
                ).count(),
            })
        proctor_backlog.sort(key=lambda x: -x['open_flags'])

        return Response({
            'total_flags': total_flags,
            'open_flags': open_flags,
            'resolved_flags': resolved_flags,
            'type_breakdown': type_breakdown,
            'severity_breakdown': severity_breakdown,
            'proctor_backlog': proctor_backlog,
        })


@method_decorator(csrf_exempt, name='dispatch')
class EndSessionByTokenView(View):
    """
    Called via navigator.sendBeacon() from the monitoring tab when it closes.
    Accepts a JWT session token (no user auth cookie needed) and marks the
    corresponding ProctoringSession as completed.
    """

    def post(self, request):
        import jwt as pyjwt

        try:
            body = json.loads(request.body or b'{}')
            token = body.get('token', '')
        except Exception:
            return HttpResponse(status=400)

        if not token:
            return HttpResponse(status=400)

        try:
            payload = pyjwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])
            session_id = payload.get('session_id')
        except Exception:
            return HttpResponse(status=401)

        if not session_id:
            return HttpResponse(status=400)

        try:
            session = ProctoringSession.objects.get(
                id=session_id,
                status=ProctoringSession.Status.ACTIVE,
            )
            session.close()
        except ProctoringSession.DoesNotExist:
            pass  # Already closed — treat as success

        return HttpResponse(status=204)
