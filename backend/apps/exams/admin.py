from django import forms
from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.accounts.models import User
from apps.institutions.models import AcademicSession, Course
from .models import ExamProctor, ExamRecord


def _is_inst_admin(user):
    return user.is_superuser or getattr(user, 'is_admin', False)


# ── Custom admin form ─────────────────────────────────────────────────────────
# academic_session and semester are nullable on the model (for legacy reasons)
# but must always be supplied when creating/editing via admin.

class ExamRecordAdminForm(forms.ModelForm):
    class Meta:
        model  = ExamRecord
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['academic_session'].required = True
        self.fields['semester'].required         = True


# ── ExamRecord ────────────────────────────────────────────────────────────────

@admin.register(ExamRecord)
class ExamRecordAdmin(ModelAdmin):
    form          = ExamRecordAdminForm
    list_display  = ('exam_code', 'exam_name', 'institution', 'course', 'academic_session', 'semester', 'scheduled_date', 'scheduled_time')
    list_filter   = ('institution', 'academic_session', 'semester')
    search_fields = ('exam_code', 'exam_name')
    readonly_fields = ('exam_code', 'created_at')
    list_filter_submit = True

    # ── Visibility ─────────────────────────────────────────────────────────

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(institution=request.user.institution)

    # ── Write permissions: only institution admins (or superusers) ─────────

    def has_add_permission(self, request):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    # ── Lock institution field for non-superusers ──────────────────────────

    def get_readonly_fields(self, request, obj=None):
        base = list(self.readonly_fields)
        if not request.user.is_superuser:
            base.append('institution')
        return base

    # ── Restrict FK dropdowns to the admin's own institution ───────────────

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

    # ── Force institution on save — prevents cross-institution records ──────

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.institution = request.user.institution
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


# ── ExamProctor ───────────────────────────────────────────────────────────────

@admin.register(ExamProctor)
class ExamProctorAdmin(ModelAdmin):
    list_display  = ('exam_record', 'proctor')
    list_filter   = ('exam_record__institution',)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(exam_record__institution=request.user.institution)

    def has_add_permission(self, request):
        return _is_inst_admin(request.user)

    def has_change_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    def has_delete_permission(self, request, obj=None):
        return _is_inst_admin(request.user)

    # Restrict both dropdowns to the admin's institution
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not request.user.is_superuser:
            if db_field.name == 'exam_record':
                kwargs['queryset'] = ExamRecord.objects.filter(
                    institution=request.user.institution
                )
            elif db_field.name == 'proctor':
                kwargs['queryset'] = User.objects.filter(
                    institution=request.user.institution,
                    role=User.Role.PROCTOR,
                )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
