from rest_framework import serializers

from .models import ExamRecord, ExamProctor


class ExamProctorSerializer(serializers.ModelSerializer):
    proctor_name = serializers.CharField(source='proctor.name', read_only=True)

    class Meta:
        model = ExamProctor
        fields = ('id', 'proctor', 'proctor_name', 'assigned_at')
        read_only_fields = ('id', 'assigned_at')


class ExamRecordSerializer(serializers.ModelSerializer):
    assigned_proctors = ExamProctorSerializer(many=True, read_only=True)
    course_code = serializers.CharField(source='course.course_code', read_only=True)
    course_name = serializers.CharField(source='course.course_name', read_only=True)

    class Meta:
        model = ExamRecord
        fields = (
            'id', 'exam_code', 'exam_name',
            'course', 'course_code', 'course_name',
            'scheduled_date', 'scheduled_time',
            'assigned_proctors', 'created_at',
        )
        read_only_fields = ('id', 'exam_code', 'created_at')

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
        return attrs

    def create(self, validated_data):
        return ExamRecord.objects.create(**validated_data)
