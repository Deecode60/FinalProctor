from django.db import models
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsProctor
from .models import FlaggedEvent, ProctoringSession
from .serializers import (
    FlaggedEventSerializer,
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

    def get_queryset(self):
        return FlaggedEvent.objects.filter(
            log__session__institution=self.request.user.institution
        ).select_related(
            'log__session', 'reviewed_by'
        ).order_by('-flagged_at')

    @action(detail=True, methods=['post'], url_path='review')
    def review(self, request, pk=None):
        flag = self.get_object()

        if flag.status == FlaggedEvent.Status.REVIEWED:
            return Response({'detail': 'Already reviewed.'}, status=status.HTTP_400_BAD_REQUEST)

        serializer = ReviewFlagSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        flag.verdict = serializer.validated_data['verdict']
        flag.comments = serializer.validated_data.get('comments', '')
        flag.status = FlaggedEvent.Status.REVIEWED
        flag.reviewed_by = request.user
        flag.reviewed_at = timezone.now()
        flag.save(update_fields=['verdict', 'comments', 'status', 'reviewed_by', 'reviewed_at'])

        session = flag.log.session
        if flag.verdict == FlaggedEvent.Verdict.VALID:
            ProctoringSession.objects.filter(pk=session.pk).update(
                confirmed_flags=models.F('confirmed_flags') + 1
            )
        return Response(FlaggedEventSerializer(flag).data)

    @action(detail=True, methods=['post'], url_path='escalate')
    def escalate(self, request, pk=None):
        flag = self.get_object()
        flag.escalated_at = timezone.now()
        flag.save(update_fields=['escalated_at'])
        return Response({'detail': 'Escalated.'})
