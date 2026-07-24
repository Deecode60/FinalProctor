from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import AcademicSession, Course, CourseProctor, Department, Faculty


def _is_inst_admin(user):
    return user.is_superuser or getattr(user, 'is_admin', False)


# ── AcademicSession ───────────────────────────────────────────────────────────
# Sessions are global (shared across institutions); only superusers manage them.

@admin.register(AcademicSession)
class AcademicSessionAdmin(ModelAdmin):
    list_display   = ('name', 'created_at')
    search_fields  = ('name',)
    readonly_fields = ('created_at',)
    list_filter_submit = True

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


# ── Inlines ───────────────────────────────────────────────────────────────────

class DepartmentInline(TabularInline):
    model = Department
    extra = 0
    fields = ('name',)
    show_change_link = True


class CourseInline(TabularInline):
    model = Course
    extra = 0
    fields = ('course_code', 'course_name', 'semester', 'moodle_course_id')
    show_change_link = True


# ── Faculty ───────────────────────────────────────────────────────────────────

@admin.register(Faculty)
class FacultyAdmin(ModelAdmin):
    list_display  = ('name', 'institution')
    list_filter   = ('institution',)
    search_fields = ('name',)
    list_filter_submit = True
    inlines = (DepartmentInline,)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(institution=request.user.institution)

    def has_add_permission(self, request):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)


# ── Department ────────────────────────────────────────────────────────────────

@admin.register(Department)
class DepartmentAdmin(ModelAdmin):
    list_display  = ('name', 'faculty', 'get_institution')
    list_filter   = ('faculty__institution',)
    search_fields = ('name',)
    list_filter_submit = True
    inlines = (CourseInline,)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(faculty__institution=request.user.institution)

    def has_add_permission(self, request):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    @admin.display(description='Institution')
    def get_institution(self, obj):
        return obj.faculty.institution.name


# ── Course ────────────────────────────────────────────────────────────────────

@admin.register(Course)
class CourseAdmin(ModelAdmin):
    list_display  = ('course_code', 'course_name', 'semester', 'department', 'get_faculty', 'get_institution')
    list_filter   = ('semester', 'department__faculty__institution')
    search_fields = ('course_code', 'course_name')
    list_filter_submit = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(department__faculty__institution=request.user.institution)

    def has_add_permission(self, request):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    @admin.display(description='Faculty')
    def get_faculty(self, obj):
        return obj.department.faculty.name

    @admin.display(description='Institution')
    def get_institution(self, obj):
        return obj.department.faculty.institution.name


# ── CourseProctor ─────────────────────────────────────────────────────────────

@admin.register(CourseProctor)
class CourseProctorAdmin(ModelAdmin):
    list_display = ('course', 'proctor')
    list_filter  = ('course__department__faculty__institution',)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(course__department__faculty__institution=request.user.institution)

    def has_add_permission(self, request):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)
