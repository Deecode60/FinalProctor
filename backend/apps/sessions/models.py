import uuid

from django.db import models
from django.utils import timezone


class ProctoringSession(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        COMPLETED = 'completed', 'Completed'
        TERMINATED = 'terminated', 'Terminated'

    class RiskScore(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution = models.ForeignKey(
        'accounts.Institution',
        on_delete=models.CASCADE,
        related_name='sessions',
    )
    exam_record = models.ForeignKey(
        'exams.ExamRecord',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sessions',
    )
    lms_student_id = models.CharField(max_length=255)
    lms_student_name = models.CharField(max_length=255)
    lms_exam_id = models.CharField(max_length=255)
    lms_exam_name = models.CharField(max_length=255)
    lms_course_id = models.CharField(max_length=255, blank=True, null=True)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    has_live_proctor = models.BooleanField(default=False)
    risk_score = models.CharField(max_length=10, choices=RiskScore.choices, null=True, blank=True)
    total_flags = models.PositiveIntegerField(default=0)
    confirmed_flags = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'proctoring_sessions'
        indexes = [
            models.Index(fields=['institution', 'status']),
            models.Index(fields=['started_at']),
        ]

    def compute_risk_score(self) -> str:
        if self.total_flags >= 6 or self.confirmed_flags >= 2:
            return self.RiskScore.HIGH
        if self.total_flags >= 3 or self.confirmed_flags >= 1:
            return self.RiskScore.MEDIUM
        return self.RiskScore.LOW

    def close(self):
        self.ended_at = timezone.now()
        self.status = self.Status.COMPLETED
        self.risk_score = self.compute_risk_score()
        self.save(update_fields=['ended_at', 'status', 'risk_score'])

    def __str__(self):
        return f'{self.lms_student_name} — {self.lms_exam_name}'


class PeriodicSnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        ProctoringSession,
        on_delete=models.CASCADE,
        related_name='periodic_snapshots',
    )
    captured_at = models.DateTimeField(default=timezone.now)
    image_path = models.CharField(max_length=500)

    class Meta:
        db_table = 'periodic_snapshots'
        indexes = [models.Index(fields=['session', 'captured_at'])]
        ordering = ['captured_at']

    def __str__(self):
        return f'Snapshot {self.session_id} @ {self.captured_at}'


class EventLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        ProctoringSession,
        on_delete=models.CASCADE,
        related_name='events',
    )
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    event_type = models.CharField(max_length=100)
    confidence_score = models.FloatField(null=True, blank=True)
    raw_metadata = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'event_logs'
        indexes = [
            models.Index(fields=['session', 'timestamp']),
            models.Index(fields=['event_type']),
        ]
        ordering = ['timestamp']

    def __str__(self):
        return f'{self.event_type} @ {self.timestamp}'


class FlaggedEvent(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        REVIEWED = 'reviewed', 'Reviewed'

    class Verdict(models.TextChoices):
        VALID = 'valid', 'Valid'
        INVALID = 'invalid', 'Invalid'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    log = models.OneToOneField(
        EventLog,
        on_delete=models.CASCADE,
        related_name='flag',
    )
    reviewed_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_flags',
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    verdict = models.CharField(max_length=10, choices=Verdict.choices, null=True, blank=True)
    comments = models.TextField(blank=True, null=True)
    video_snippet_path = models.CharField(max_length=500, null=True, blank=True)
    flagged_at = models.DateTimeField(default=timezone.now)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    escalated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'flagged_events'
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['flagged_at']),
        ]

    def __str__(self):
        return f'Flag: {self.log.event_type} [{self.status}]'
