from rest_framework import serializers

from .models import AcademicSession, Course, Department, Faculty


class AcademicSessionSerializer(serializers.ModelSerializer):
    institution_name = serializers.CharField(source='institution.name', read_only=True)
    total_exams      = serializers.SerializerMethodField()
    first_sem_exams  = serializers.SerializerMethodField()
    second_sem_exams = serializers.SerializerMethodField()
    live_exams       = serializers.SerializerMethodField()
    total_proctors   = serializers.SerializerMethodField()

    class Meta:
        model = AcademicSession
        fields = (
            'id', 'name', 'is_current', 'institution_name', 'created_at',
            'total_exams', 'first_sem_exams', 'second_sem_exams',
            'live_exams', 'total_proctors',
        )
        read_only_fields = fields

    def get_total_exams(self, obj):
        return obj.exam_records.count()

    def get_first_sem_exams(self, obj):
        return obj.exam_records.filter(semester='first').count()

    def get_second_sem_exams(self, obj):
        return obj.exam_records.filter(semester='second').count()

    def get_live_exams(self, obj):
        try:
            return obj.exam_records.filter(sessions__status='active').distinct().count()
        except Exception:
            return 0

    def get_total_proctors(self, obj):
        from apps.exams.models import ExamProctor
        return ExamProctor.objects.filter(
            exam_record__academic_session=obj
        ).values('proctor').distinct().count()


class FacultySerializer(serializers.ModelSerializer):
    institution_name = serializers.CharField(source='institution.name', read_only=True)

    class Meta:
        model = Faculty
        fields = ('id', 'name', 'institution_name')
        read_only_fields = ('id', 'institution_name')


class DepartmentSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source='faculty.name', read_only=True)

    class Meta:
        model = Department
        fields = ('id', 'name', 'faculty', 'faculty_name')
        read_only_fields = ('id', 'faculty_name')


class CourseSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    faculty_name = serializers.CharField(source='department.faculty.name', read_only=True)
    semester_display = serializers.CharField(source='get_semester_display', read_only=True)

    class Meta:
        model = Course
        fields = (
            'id', 'course_code', 'course_name',
            'department', 'department_name', 'faculty_name',
            'semester', 'semester_display',
            'moodle_course_id',
        )
        read_only_fields = ('id', 'department_name', 'faculty_name', 'semester_display')
