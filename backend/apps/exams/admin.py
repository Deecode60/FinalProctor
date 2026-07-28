from django import forms
from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from apps.institutions.models import AcademicSession, Course
from .models import ExamProctor, ExamRecord


def _is_inst_admin(user):
    return user.is_superuser or getattr(user, 'is_admin', False)


# ── Custom admin form ─────────────────────────────────────────────────────────

class ExamRecordAdminForm(forms.ModelForm):
    class Meta:
        model  = ExamRecord
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['academic_session'].required = True
        self.fields['semester'].required         = True


# ── Inline: assign proctors directly on the Exam change page ─────────────────

class ExamProctorInline(TabularInline):
    model  = ExamProctor
    extra  = 1
    fields = ('proctor',)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(exam_record__institution=request.user.institution)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'proctor' and not request.user.is_superuser:
            from apps.accounts.models import User
            kwargs['queryset'] = User.objects.filter(
                institution=request.user.institution,
                role='proctor',
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


# ── ExamRecord ────────────────────────────────────────────────────────────────

@admin.register(ExamRecord)
class ExamRecordAdmin(ModelAdmin):
    form          = ExamRecordAdminForm
    list_display  = ('exam_code', 'exam_name', 'institution', 'course', 'academic_session', 'semester', 'scheduled_date', 'scheduled_time')
    list_filter   = ('institution', 'academic_session', 'semester')
    search_fields = ('exam_code', 'exam_name')
    readonly_fields = ('exam_code', 'created_at')
    list_filter_submit = True
    inlines = (ExamProctorInline,)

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

    def get_readonly_fields(self, request, obj=None):
        base = list(self.readonly_fields)
        if not request.user.is_superuser:
            base.append('institution')
        return base

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            if db_field.name == 'course':
                kwargs['queryset'] = Course.objects.filter(
                    department__faculty__institution=request.user.institution
                )
            elif db_field.name == 'institution':
                from apps.accounts.models import Institution
                kwargs['queryset'] = Institution.objects.filter(
                    id=request.user.institution_id
                )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.institution = request.user.institution
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


# ── ExamProctor ───────────────────────────────────────────────────────────────
# Standalone admin for managing all exam-proctor assignments across exams.

@admin.register(ExamProctor)
class ExamProctorAdmin(ModelAdmin):
    list_display  = ('exam_record', 'proctor', 'assigned_at')
    list_filter   = ('exam_record__institution',)
    search_fields = ('proctor__name', 'exam_record__exam_name', 'exam_record__exam_code')
    readonly_fields = ('assigned_at',)
    list_filter_submit = True

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(exam_record__institution=request.user.institution)

    def has_module_perms(self, request):
        return _is_inst_admin(request.user)

    def has_view_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_add_permission(self, request):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            if db_field.name == 'exam_record':
                kwargs['queryset'] = ExamRecord.objects.filter(
                    institution=request.user.institution
                )
            elif db_field.name == 'proctor':
                from apps.accounts.models import User
                kwargs['queryset'] = User.objects.filter(
                    institution=request.user.institution,
                    role='proctor',
                )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
