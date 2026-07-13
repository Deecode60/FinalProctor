from rest_framework import serializers

from .models import ProctoringSession, PeriodicSnapshot, EventLog, FlaggedEvent


class EventLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventLog
        fields = ('id', 'timestamp', 'event_type', 'confidence_score', 'raw_metadata')
        read_only_fields = ('id', 'timestamp')


class FlaggedEventSerializer(serializers.ModelSerializer):
    event_type = serializers.CharField(source='log.event_type', read_only=True)
    confidence_score = serializers.FloatField(source='log.confidence_score', read_only=True)
    timestamp = serializers.DateTimeField(source='log.timestamp', read_only=True)
    session_id = serializers.UUIDField(source='log.session_id', read_only=True)
    student_name = serializers.CharField(source='log.session.lms_student_name', read_only=True)
    exam_name = serializers.CharField(source='log.session.lms_exam_name', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.name', read_only=True)

    class Meta:
        model = FlaggedEvent
        fields = (
            'id', 'session_id', 'student_name', 'exam_name',
            'event_type', 'confidence_score', 'timestamp',
            'status', 'verdict', 'comments',
            'video_snippet_path', 'flagged_at', 'reviewed_at', 'escalated_at',
            'reviewed_by', 'reviewed_by_name',
        )
        read_only_fields = ('id', 'flagged_at', 'reviewed_at', 'escalated_at')


class ReviewFlagSerializer(serializers.Serializer):
    verdict = serializers.ChoiceField(choices=FlaggedEvent.Verdict.choices)
    comments = serializers.CharField(required=False, allow_blank=True)


class ProctoringSessionSerializer(serializers.ModelSerializer):
    events = EventLogSerializer(many=True, read_only=True)
    pending_flags = serializers.SerializerMethodField()

    class Meta:
        model = ProctoringSession
        fields = (
            'id', 'lms_student_id', 'lms_student_name',
            'lms_exam_id', 'lms_exam_name', 'lms_course_id',
            'started_at', 'ended_at', 'status', 'risk_score',
            'total_flags', 'confirmed_flags', 'has_live_proctor',
            'events', 'pending_flags',
        )
        read_only_fields = (
            'id', 'started_at', 'ended_at', 'risk_score',
            'total_flags', 'confirmed_flags',
        )

    def get_pending_flags(self, obj):
        qs = FlaggedEvent.objects.filter(
            log__session=obj,
            status=FlaggedEvent.Status.PENDING,
        )
        return FlaggedEventSerializer(qs, many=True).data


class ProctoringSessionListSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProctoringSession
        fields = (
            'id', 'lms_student_name', 'lms_exam_name',
            'status', 'risk_score', 'total_flags', 'confirmed_flags', 'started_at',
        )
