from django.contrib import admin

from .models import ExamRecord, ExamProctor


@admin.register(ExamRecord)
class ExamRecordAdmin(admin.ModelAdmin):
    list_display = ('exam_code', 'exam_name', 'institution', 'course', 'scheduled_date', 'scheduled_time')
    list_filter = ('institution',)
    search_fields = ('exam_code', 'title')
    readonly_fields = ('exam_code', 'created_at')


@admin.register(ExamProctor)
class ExamProctorAdmin(admin.ModelAdmin):
    list_display = ('exam_record', 'proctor')
    list_filter = ('exam_record__institution',)
