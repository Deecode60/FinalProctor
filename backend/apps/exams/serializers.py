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
    assigned_proctors = ExamProctorSerializer(many=True, read_only=True)

    class Meta:
        model = ExamRecord
        fields = (
            'id', 'exam_code', 'exam_name',
            'course', 'course_code', 'course_name',
            'scheduled_date', 'scheduled_time',
            'assigned_proctors', 'created_at',
        )
        read_only_fields = ('id', 'exam_code', 'assigned_proctors', 'created_at')

    def validate(self, attrs):
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            attrs['institution'] = request.user.institution
            attrs['created_by'] = request.user
        return attrs


class ExamRecordCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExamRecord
        fields = ('exam_name', 'course', 'scheduled_date', 'scheduled_time')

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
            'scheduled_date', 'scheduled_time',
            'academic_session', 'academic_session_name', 'semester',
            'status', 'student_count', 'open_flags', 'created_at',
        )
        read_only_fields = fields

    def get_status(self, obj):
        if obj.sessions.filter(status='active').exists():
            return 'active'
        if obj.scheduled_date >= timezone.now().date():
            return 'upcoming'
        return 'completed'

    def get_student_count(self, obj):
        return obj.sessions.count()

    def get_open_flags(self, obj):
        from apps.sessions.models import FlaggedEvent
        return FlaggedEvent.objects.filter(
            log__session__exam_record=obj,
            status=FlaggedEvent.Status.PENDING,
        ).count()
