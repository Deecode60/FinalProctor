from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import ExamProctor, ExamRecord


@admin.register(ExamRecord)
class ExamRecordAdmin(ModelAdmin):
    list_display = ('exam_code', 'exam_name', 'institution', 'course', 'scheduled_date', 'scheduled_time')
    list_filter = ('institution',)
    search_fields = ('exam_code', 'exam_name')
    readonly_fields = ('exam_code', 'created_at')
    list_filter_submit = True


@admin.register(ExamProctor)
class ExamProctorAdmin(ModelAdmin):
    list_display = ('exam_record', 'proctor')
    list_filter = ('exam_record__institution',)
