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
    student_id = serializers.CharField(source='log.session.lms_student_id', read_only=True)
    exam_name = serializers.CharField(source='log.session.lms_exam_name', read_only=True)
    exam_record_id = serializers.UUIDField(source='log.session.exam_record_id', read_only=True)
    session_total_flags = serializers.IntegerField(source='log.session.total_flags', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.name', read_only=True)
    severity = serializers.SerializerMethodField()
    evidence_url = serializers.SerializerMethodField()

    class Meta:
        model = FlaggedEvent
        fields = (
            'id', 'session_id', 'exam_record_id',
            'student_name', 'student_id', 'exam_name',
            'event_type', 'confidence_score', 'timestamp',
            'severity', 'status', 'verdict', 'comments',
            'video_snippet_path', 'evidence_url',
            'flagged_at', 'reviewed_at', 'escalated_at',
            'reviewed_by', 'reviewed_by_name', 'session_total_flags',
        )
        read_only_fields = ('id', 'flagged_at', 'reviewed_at', 'escalated_at')

    def get_severity(self, obj):
        score = obj.log.confidence_score or 0
        if score >= 0.90:
            return 'high'
        if score >= 0.75:
            return 'medium'
        return 'low'

    def get_evidence_url(self, obj):
        # Snapshot stored inline as base64 (no shared filesystem between worker/web)
        meta = obj.log.raw_metadata or {}
        b64 = meta.get('snapshot_b64')
        if b64:
            return f'data:image/jpeg;base64,{b64}'
        if not obj.video_snippet_path or obj.video_snippet_path == 'inline':
            return None
        from django.conf import settings
        request = self.context.get('request')
        path = f'{settings.MEDIA_URL}{obj.video_snippet_path}'
        if request:
            return request.build_absolute_uri(path)
        return path


class PeriodicSnapshotSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = PeriodicSnapshot
        fields = ('id', 'captured_at', 'image_url')

    def get_image_url(self, obj):
        from django.conf import settings
        request = self.context.get('request')
        path = f'{settings.MEDIA_URL}{obj.image_path}'
        if request:
            return request.build_absolute_uri(path)
        return path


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
            'id', 'lms_student_id', 'lms_student_name',
            'lms_exam_id', 'lms_exam_name',
            'exam_record',
            'status', 'risk_score', 'total_flags', 'confirmed_flags', 'started_at',
        )
