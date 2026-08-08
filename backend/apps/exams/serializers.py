from django.utils import timezone
from rest_framework import serializers

from .models import ExamProctor, ExamRecord


class ExamProctorSerializer(serializers.ModelSerializer):
    proctor_name = serializers.CharField(source='proctor.name', read_only=True)
    proctor_email = serializers.EmailField(source='proctor.email', read_only=True)

    class Meta:
        model = ExamProctor
        fields = ('id', 'proctor', 'proctor_name', 'proctor_email', 'assigned_at')
        read_only_fields = ('id', 'proctor_name', 'proctor_email', 'assigned_at')


class ExamRecordSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source='course.course_code', read_only=True)
    course_name = serializers.CharField(source='course.course_name', read_only=True)
    academic_session_name = serializers.CharField(source='academic_session.name', read_only=True, default=None)
    semester_display = serializers.CharField(source='get_semester_display', read_only=True, default=None)
    assigned_proctors = ExamProctorSerializer(many=True, read_only=True)
    status = serializers.SerializerMethodField()

    class Meta:
        model = ExamRecord
        fields = (
            'id', 'exam_code', 'exam_name',
            'course', 'course_code', 'course_name',
            'academic_session', 'academic_session_name',
            'semester', 'semester_display',
            'scheduled_date', 'scheduled_time', 'duration_minutes',
            'lms_exam_id',
            'assigned_proctors', 'status', 'created_at',
        )
        read_only_fields = (
            'id', 'exam_code', 'assigned_proctors',
            'academic_session_name', 'semester_display', 'status', 'created_at',
        )

    def get_status(self, obj):
        from datetime import datetime, timedelta
        now = timezone.now()
        start = timezone.make_aware(datetime.combine(obj.scheduled_date, obj.scheduled_time))
        end = start + timedelta(minutes=obj.duration_minutes)
        if now < start:
            return 'upcoming'
        if now < end:
            return 'active'
        return 'completed'


class ExamRecordCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExamRecord
        fields = ('exam_name', 'course', 'academic_session', 'semester', 'scheduled_date', 'scheduled_time', 'duration_minutes', 'lms_exam_id')

    def validate(self, attrs):
        request = self.context.get('request')
        if request:
            attrs['institution'] = request.user.institution
            attrs['created_by'] = request.user

            course = attrs.get('course')
            if course and course.department.faculty.institution_id != request.user.institution_id:
                raise serializers.ValidationError(
                    {'course': 'This course does not belong to your institution.'}
                )

            academic_session = attrs.get('academic_session')
            if academic_session and academic_session.institution_id != request.user.institution_id:
                raise serializers.ValidationError(
                    {'academic_session': 'This session does not belong to your institution.'}
                )

        return attrs

    def create(self, validated_data):
        return ExamRecord.objects.create(**validated_data)


class MyExamSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source='course.course_code', read_only=True)
    course_name = serializers.CharField(source='course.course_name', read_only=True)
    academic_session_name = serializers.CharField(source='academic_session.name', read_only=True, default=None)
    status = serializers.SerializerMethodField()
    student_count = serializers.SerializerMethodField()
    open_flags = serializers.SerializerMethodField()

    class Meta:
        model = ExamRecord
        fields = (
            'id', 'exam_code', 'exam_name',
            'course_code', 'course_name',
            'scheduled_date', 'scheduled_time', 'duration_minutes',
            'academic_session', 'academic_session_name', 'semester',
            'status', 'student_count', 'open_flags', 'created_at',
        )
        read_only_fields = fields

    def get_status(self, obj):
        from datetime import datetime, timedelta
        now = timezone.now()
        start = timezone.make_aware(datetime.combine(obj.scheduled_date, obj.scheduled_time))
        end = start + timedelta(minutes=obj.duration_minutes)
        if now < start:
            return 'upcoming'
        if now < end:
            return 'active'
        return 'completed'

    def get_student_count(self, obj):
        from apps.sessions.models import ProctoringSession
        from apps.sessions.utils import exam_session_q
        return ProctoringSession.objects.filter(exam_session_q(obj)).count()

    def get_open_flags(self, obj):
        from apps.sessions.models import FlaggedEvent, ProctoringSession
        from apps.sessions.utils import exam_session_q
        session_ids = ProctoringSession.objects.filter(exam_session_q(obj)).values_list('id', flat=True)
        return FlaggedEvent.objects.filter(
            log__session_id__in=session_ids,
            status=FlaggedEvent.Status.PENDING,
        ).count()
