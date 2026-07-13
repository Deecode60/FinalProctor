from django.contrib import admin

from .models import Faculty, Department, Course, CourseProctor


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ('name', 'institution')
    list_filter = ('institution',)
    search_fields = ('name',)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'faculty')
    list_filter = ('faculty__institution',)
    search_fields = ('name',)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('course_code', 'course_name', 'department')
    list_filter = ('department__faculty__institution',)
    search_fields = ('course_code', 'title')


@admin.register(CourseProctor)
class CoursePrctorAdmin(admin.ModelAdmin):
    list_display = ('course', 'proctor')
    list_filter = ('course__department__faculty__institution',)
