from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from unfold.admin import ModelAdmin, StackedInline, TabularInline

from .models import Institution, User


# ── Hide celery internals ─────────────────────────────────────────────────────
def _unregister(*models):
    for m in models:
        try:
            admin.site.unregister(m)
        except admin.sites.NotRegistered:
            pass


try:
    from django_celery_beat.models import (
        ClockedSchedule, CrontabSchedule, IntervalSchedule,
        PeriodicTask, SolarSchedule,
    )
    _unregister(ClockedSchedule, CrontabSchedule, IntervalSchedule, PeriodicTask, SolarSchedule)
except ImportError:
    pass

try:
    from django_celery_results.models import GroupResult, TaskResult
    _unregister(GroupResult, TaskResult)
except ImportError:
    pass


# ── Inlines: Department inside Faculty, Faculty inside Institution ─────────────

class DepartmentInline(TabularInline):
    from apps.institutions.models import Department
    model = Department
    extra = 0
    fields = ('name',)
    show_change_link = True


class FacultyInline(StackedInline):
    from apps.institutions.models import Faculty
    model = Faculty
    extra = 0
    fields = ('name',)
    show_change_link = True


# ── Institution ───────────────────────────────────────────────────────────────

@admin.register(Institution)
class InstitutionAdmin(ModelAdmin):
    list_display = ('name', 'email_domain', 'is_active', 'created_at')
    search_fields = ('name', 'email_domain')
    readonly_fields = ('api_key', 'webhook_secret', 'created_at')
    list_filter_submit = True
    inlines = (FacultyInline,)


# ── User ──────────────────────────────────────────────────────────────────────

@admin.register(User)
class UserAdmin(ModelAdmin, BaseUserAdmin):
    list_display = ('email', 'name', 'role', 'institution', 'is_active')
    list_filter = ('role', 'is_active', 'institution')
    search_fields = ('email', 'name')
    ordering = ('email',)
    readonly_fields = ('last_login', 'created_at')
    list_filter_submit = True

    autocomplete_fields = []
    filter_horizontal = ()
    raw_id_fields = ('groups', 'user_permissions')

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal', {'fields': ('name',)}),
        ('Role & Institution', {'fields': ('role', 'institution', 'department')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Dates', {'fields': ('last_login', 'created_at')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'name', 'role', 'institution', 'password1', 'password2'),
        }),
    )
