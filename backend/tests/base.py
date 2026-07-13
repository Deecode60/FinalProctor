"""
Shared factory helpers for the test suite.

All helpers create objects directly via the ORM — no serializers, no HTTP.
Tests that exercise the API use these helpers only to set up preconditions
(institution, users, courses) and verify post-conditions.
"""
from datetime import date, time

from apps.accounts.models import Institution, User
from apps.exams.models import ExamRecord
from apps.institutions.models import Course, Department, Faculty
from apps.sessions.models import EventLog, FlaggedEvent, ProctoringSession
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


# ── Auth helpers ──────────────────────────────────────────────────────────────

def auth_client(user: User) -> APIClient:
    """Return an APIClient pre-loaded with a valid JWT for *user*."""
    client = APIClient()
    refresh = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {str(refresh.access_token)}')
    return client


# ── Object factories ──────────────────────────────────────────────────────────

def make_institution(email_domain: str = 'university.edu', name: str = 'Test University') -> Institution:
    return Institution.objects.create(name=name, email_domain=email_domain)


def make_admin(institution: Institution, *, email: str = None, password: str = 'Admin@secure99') -> User:
    email = email or f'admin@{institution.email_domain}'
    return User.objects.create_user(
        email=email,
        password=password,
        name='Admin User',
        role=User.Role.INSTITUTION_ADMIN,
        institution=institution,
    )


def make_proctor(institution: Institution, *, email: str = None, password: str = 'Proctor@secure99') -> User:
    email = email or f'proctor@{institution.email_domain}'
    return User.objects.create_user(
        email=email,
        password=password,
        name='Proctor User',
        role=User.Role.PROCTOR,
        institution=institution,
    )


def make_faculty(institution: Institution, name: str = 'Faculty of Engineering') -> Faculty:
    return Faculty.objects.create(institution=institution, name=name)


def make_department(faculty: Faculty, name: str = 'Computer Science') -> Department:
    return Department.objects.create(faculty=faculty, name=name)


def make_course(department: Department, code: str = 'CS101', name: str = 'Intro to CS') -> Course:
    return Course.objects.create(
        department=department,
        course_code=code,
        course_name=name,
    )


def make_exam(
    institution: Institution,
    course: Course,
    admin: User,
    *,
    name: str = 'Final Exam',
) -> ExamRecord:
    return ExamRecord.objects.create(
        institution=institution,
        course=course,
        exam_name=name,
        scheduled_date=date(2026, 12, 1),
        scheduled_time=time(10, 0),
        created_by=admin,
    )


def make_session(
    institution: Institution,
    *,
    exam_record: ExamRecord = None,
    student_id: str = 'stu001',
    student_name: str = 'Alice Smith',
    exam_id: str = 'exam001',
    exam_name: str = 'Final Exam',
    status: str = ProctoringSession.Status.ACTIVE,
) -> ProctoringSession:
    return ProctoringSession.objects.create(
        institution=institution,
        exam_record=exam_record,
        lms_student_id=student_id,
        lms_student_name=student_name,
        lms_exam_id=exam_id,
        lms_exam_name=exam_name,
        status=status,
    )


def make_flag(
    session: ProctoringSession,
    *,
    event_type: str = 'phone_detected',
    confidence: float = 0.92,
) -> FlaggedEvent:
    log = EventLog.objects.create(
        session=session,
        event_type=event_type,
        confidence_score=confidence,
        raw_metadata={'source': 'test'},
    )
    return FlaggedEvent.objects.create(log=log)
