import uuid

from django.db import models


SEMESTER_CHOICES = [
    ('first', 'First Semester'),
    ('second', 'Second Semester'),
]


class AcademicSession(models.Model):
    name = models.CharField(max_length=20, unique=True)  # e.g. "2024/2025"
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'academic_sessions'
        ordering = ['-name']

    def __str__(self):
        return self.name


class Faculty(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institution = models.ForeignKey(
        'accounts.Institution',
        on_delete=models.CASCADE,
        related_name='faculties',
    )
    name = models.CharField(max_length=255)

    class Meta:
        db_table = 'faculties'
        unique_together = ('institution', 'name')
        verbose_name_plural = 'faculties'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} — {self.institution.name}'


class Department(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    faculty = models.ForeignKey(
        Faculty,
        on_delete=models.CASCADE,
        related_name='departments',
    )
    name = models.CharField(max_length=255)

    class Meta:
        db_table = 'departments'
        unique_together = ('faculty', 'name')
        ordering = ['name']

    def __str__(self):
        return f'{self.name} — {self.faculty.name}'


class Course(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name='courses',
    )
    course_code = models.CharField(max_length=20)
    course_name = models.CharField(max_length=255)
    semester = models.CharField(max_length=10, choices=SEMESTER_CHOICES)
    moodle_course_id = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = 'courses'
        unique_together = ('department', 'course_code')
        ordering = ['semester', 'course_code']

    def __str__(self):
        return f'{self.course_code} — {self.course_name} ({self.get_semester_display()})'


class CourseProctor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='default_proctors',
    )
    proctor = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='default_courses',
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'course_proctors'
        unique_together = ('course', 'proctor')

    def __str__(self):
        return f'{self.proctor.name} → {self.course.course_code}'
