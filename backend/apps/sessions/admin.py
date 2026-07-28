from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import EventLog, FlaggedEvent, PeriodicSnapshot, ProctoringSession


def _is_inst_admin(user):
    return user.is_superuser or getattr(user, 'is_admin', False)


@admin.register(ProctoringSession)
class ProctoringSessionAdmin(ModelAdmin):
    list_display  = ('lms_student_name', 'lms_exam_name', 'status', 'risk_score', 'total_flags', 'confirmed_flags', 'started_at')
    list_filter   = ('status', 'risk_score', 'institution')
    search_fields = ('lms_student_name', 'lms_student_id', 'lms_exam_name')
    readonly_fields = ('id', 'started_at', 'total_flags', 'confirmed_flags')
    list_filter_submit = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(institution=request.user.institution)

    # Proctoring sessions are created by the LTI/monitoring flow — no one should
    # create or delete them manually from the admin.
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)


@admin.register(FlaggedEvent)
class FlaggedEventAdmin(ModelAdmin):
    list_display  = ('get_event_type', 'get_student', 'status', 'verdict', 'flagged_at', 'reviewed_by')
    list_filter   = ('status', 'verdict')
    search_fields = ('log__session__lms_student_name', 'log__event_type')
    readonly_fields = ('id', 'flagged_at', 'reviewed_at', 'escalated_at')
    list_filter_submit = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(log__session__institution=request.user.institution)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    @admin.display(description='Event type')
    def get_event_type(self, obj):
        return obj.log.event_type

    @admin.display(description='Student')
    def get_student(self, obj):
        return obj.log.session.lms_student_name
