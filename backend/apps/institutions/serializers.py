from rest_framework import serializers

from .models import Faculty, Department, Course, CourseProctor


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ('id', 'name', 'faculty')
        read_only_fields = ('id',)


class FacultySerializer(serializers.ModelSerializer):
    departments = DepartmentSerializer(many=True, read_only=True)

    class Meta:
        model = Faculty
        fields = ('id', 'name', 'institution', 'departments')
        read_only_fields = ('id',)


class CourseSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = Course
        fields = ('id', 'course_code', 'course_name', 'department', 'department_name', 'moodle_course_id')
        read_only_fields = ('id',)


class CoursePrctorSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseProctor
        fields = ('id', 'course', 'proctor', 'assigned_at')
        read_only_fields = ('id', 'assigned_at')
