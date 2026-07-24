from rest_framework import serializers

from .models import AcademicSession, Course, CourseProctor, Department, Faculty


class AcademicSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicSession
        fields = ('id', 'name', 'created_at')
        read_only_fields = ('id', 'created_at')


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

    class Meta:
        model = Course
        fields = ('id', 'course_code', 'course_name', 'department', 'department_name', 'faculty_name', 'moodle_course_id')
        read_only_fields = ('id', 'department_name', 'faculty_name')


class CoursePrctorSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseProctor
        fields = ('id', 'course', 'proctor', 'assigned_at')
        read_only_fields = ('id', 'assigned_at')
