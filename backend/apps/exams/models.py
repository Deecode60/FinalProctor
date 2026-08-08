import secrets
import uuid

from django.db import models
from django.utils import timezone


def _generate_exam_code() -> str:
    return f'EXAM-{secrets.token_hex(3).upper()}-{secrets.token_hex(2).upper()}'


class ExamRecord(models.Model):
    class Semester(models.TextChoices):
        FIRST = 'first', 'First Semester'
        SECOND = 'second', 'Second Semester'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution = models.ForeignKey(
        'accounts.Institution',
        on_delete=models.CASCADE,
        related_name='exam_records',
    )
    course = models.ForeignKey(
        'institutions.Course',
        on_delete=models.CASCADE,
        related_name='exam_records',
    )
    academic_session = models.ForeignKey(
        'institutions.AcademicSession',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='exam_records',
    )
    semester = models.CharField(
        max_length=10,
        choices=Semester.choices,
        null=True,
        blank=True,
    )
    exam_name = models.CharField(max_length=255)
    scheduled_date = models.DateField()
    scheduled_time = models.TimeField()
    duration_minutes = models.PositiveIntegerField(default=120)
    exam_code = models.CharField(max_length=20, unique=True, db_index=True)
    lms_exam_id = models.CharField(max_length=512, blank=True, null=True, db_index=True)
    created_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_exams',
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'exam_records'
        ordering = ['-scheduled_date', '-scheduled_time']

    def save(self, *args, **kwargs):
        if not self.exam_code:
            code = _generate_exam_code()
            while ExamRecord.objects.filter(exam_code=code).exists():
                code = _generate_exam_code()
            self.exam_code = code
        super().save(*args, **kwargs)

    def get_proctors(self):
        return [ep.proctor for ep in self.assigned_proctors.select_related('proctor')]

    def __str__(self):
        return f'{self.exam_name} ({self.exam_code})'


class ExamProctor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exam_record = models.ForeignKey(
        ExamRecord,
        on_delete=models.CASCADE,
        related_name='assigned_proctors',
    )
    proctor = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='assigned_exams',
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'exam_proctors'
        unique_together = ('exam_record', 'proctor')

    def __str__(self):
        return f'{self.proctor.name} → {self.exam_record.exam_name}'
