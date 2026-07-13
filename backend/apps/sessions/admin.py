from django.contrib import admin

from .models import ProctoringSession, PeriodicSnapshot, EventLog, FlaggedEvent


@admin.register(ProctoringSession)
class ProctoringSessionAdmin(admin.ModelAdmin):
    list_display = ('lms_student_name', 'lms_exam_name', 'status', 'risk_score', 'started_at')
    list_filter = ('status', 'risk_score', 'institution')
    search_fields = ('lms_student_name', 'lms_student_id', 'lms_exam_name')
    readonly_fields = ('id', 'started_at')


@admin.register(FlaggedEvent)
class FlaggedEventAdmin(admin.ModelAdmin):
    list_display = ('log', 'status', 'verdict', 'flagged_at', 'reviewed_by')
    list_filter = ('status', 'verdict')
    readonly_fields = ('id', 'flagged_at', 'reviewed_at')
