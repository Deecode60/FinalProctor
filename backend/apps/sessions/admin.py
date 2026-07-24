from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import EventLog, FlaggedEvent, PeriodicSnapshot, ProctoringSession


@admin.register(ProctoringSession)
class ProctoringSessionAdmin(ModelAdmin):
    list_display = ('lms_student_name', 'lms_exam_name', 'status', 'risk_score', 'total_flags', 'confirmed_flags', 'started_at')
    list_filter = ('status', 'risk_score', 'institution')
    search_fields = ('lms_student_name', 'lms_student_id', 'lms_exam_name')
    readonly_fields = ('id', 'started_at', 'total_flags', 'confirmed_flags')
    list_filter_submit = True


@admin.register(FlaggedEvent)
class FlaggedEventAdmin(ModelAdmin):
    list_display = ('get_event_type', 'get_student', 'status', 'verdict', 'flagged_at', 'reviewed_by')
    list_filter = ('status', 'verdict')
    search_fields = ('log__session__lms_student_name', 'log__event_type')
    readonly_fields = ('id', 'flagged_at', 'reviewed_at', 'escalated_at')
    list_filter_submit = True

    @admin.display(description='Event type')
    def get_event_type(self, obj):
        return obj.log.event_type

    @admin.display(description='Student')
    def get_student(self, obj):
        return obj.log.session.lms_student_name
