from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Course, CourseProctor, Department, Faculty


class DepartmentInline(TabularInline):
    model = Department
    extra = 0
    fields = ('name',)
    show_change_link = True


class CourseInline(TabularInline):
    model = Course
    extra = 0
    fields = ('course_code', 'course_name', 'moodle_course_id')
    show_change_link = True


@admin.register(Faculty)
class FacultyAdmin(ModelAdmin):
    list_display = ('name', 'institution')
    list_filter = ('institution',)
    search_fields = ('name',)
    list_filter_submit = True
    inlines = (DepartmentInline,)


@admin.register(Department)
class DepartmentAdmin(ModelAdmin):
    list_display = ('name', 'faculty', 'get_institution')
    list_filter = ('faculty__institution',)
    search_fields = ('name',)
    list_filter_submit = True
    inlines = (CourseInline,)

    @admin.display(description='Institution')
    def get_institution(self, obj):
        return obj.faculty.institution.name


@admin.register(Course)
class CourseAdmin(ModelAdmin):
    list_display = ('course_code', 'course_name', 'department', 'get_faculty', 'get_institution')
    list_filter = ('department__faculty__institution',)
    search_fields = ('course_code', 'course_name')
    list_filter_submit = True

    @admin.display(description='Faculty')
    def get_faculty(self, obj):
        return obj.department.faculty.name

    @admin.display(description='Institution')
    def get_institution(self, obj):
        return obj.department.faculty.institution.name


@admin.register(CourseProctor)
class CourseProctorAdmin(ModelAdmin):
    list_display = ('course', 'proctor')
    list_filter = ('course__department__faculty__institution',)
