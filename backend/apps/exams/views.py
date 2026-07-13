from django.db import IntegrityError
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsInstitutionAdmin, IsProctor
from .models import ExamProctor, ExamRecord
from .serializers import ExamProctorSerializer, ExamRecordCreateSerializer, ExamRecordSerializer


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
