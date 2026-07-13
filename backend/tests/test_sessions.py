"""
Tests: /api/sessions/ endpoints

Covers:
  GET  /api/sessions/
  GET  /api/sessions/{id}/
  POST /api/sessions/{id}/terminate/
  GET  /api/sessions/flags/
  GET  /api/sessions/flags/{id}/
  POST /api/sessions/flags/{id}/review/
  POST /api/sessions/flags/{id}/escalate/
"""
from django.test import TestCase
from rest_framework.test import APIClient

from apps.sessions.models import FlaggedEvent, ProctoringSession

from .base import (
    auth_client,
    make_admin,
    make_course,
    make_department,
    make_exam,
    make_faculty,
    make_flag,
    make_institution,
    make_proctor,
    make_session,
)


# ── Session list / retrieve ───────────────────────────────────────────────────

class SessionListRetrieveTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst)
        self.proctor = make_proctor(self.inst)
        self.session = make_session(self.inst)

        self.other_inst = make_institution('other.edu', 'Other University')
        self.other_session = make_session(self.other_inst)

    def test_proctor_can_list_sessions(self):
        client = auth_client(self.proctor)
        response = client.get('/api/sessions/')
        self.assertEqual(response.status_code, 200)

    def test_admin_can_list_sessions(self):
        client = auth_client(self.admin)
        response = client.get('/api/sessions/')
        self.assertEqual(response.status_code, 200)

    def test_list_sessions_scoped_to_own_institution(self):
        client = auth_client(self.proctor)
        response = client.get('/api/sessions/')
        ids = [s['id'] for s in response.json()['results']]
        self.assertIn(str(self.session.pk), ids)
        self.assertNotIn(str(self.other_session.pk), ids)

    def test_unauthenticated_cannot_list_sessions(self):
        response = APIClient().get('/api/sessions/')
        self.assertEqual(response.status_code, 401)

    def test_retrieve_session_returns_full_detail(self):
        client = auth_client(self.proctor)
        response = client.get(f'/api/sessions/{self.session.pk}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['lms_student_name'], self.session.lms_student_name)
        self.assertIn('events', data)
        self.assertIn('pending_flags', data)

    def test_retrieve_session_other_institution_returns_404(self):
        client = auth_client(self.proctor)
        response = client.get(f'/api/sessions/{self.other_session.pk}/')
        self.assertEqual(response.status_code, 404)

    def test_filter_sessions_by_status(self):
        completed = make_session(
            self.inst,
            student_id='stu002',
            exam_id='exam002',
            status=ProctoringSession.Status.COMPLETED,
        )
        client = auth_client(self.proctor)
        response = client.get('/api/sessions/?status=completed')
        self.assertEqual(response.status_code, 200)
        ids = [s['id'] for s in response.json()['results']]
        self.assertIn(str(completed.pk), ids)
        self.assertNotIn(str(self.session.pk), ids)


# ── Session terminate ─────────────────────────────────────────────────────────

class SessionTerminateTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.proctor = make_proctor(self.inst)
        self.client = auth_client(self.proctor)
        self.session = make_session(self.inst, status=ProctoringSession.Status.ACTIVE)

    def test_terminate_active_session_returns_200(self):
        response = self.client.post(f'/api/sessions/{self.session.pk}/terminate/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['detail'], 'Session terminated.')

    def test_terminate_changes_status_to_terminated(self):
        self.client.post(f'/api/sessions/{self.session.pk}/terminate/')
        self.session.refresh_from_db()
        self.assertEqual(self.session.status, ProctoringSession.Status.TERMINATED)

    def test_terminate_sets_ended_at(self):
        self.client.post(f'/api/sessions/{self.session.pk}/terminate/')
        self.session.refresh_from_db()
        self.assertIsNotNone(self.session.ended_at)

    def test_terminate_computes_risk_score(self):
        self.client.post(f'/api/sessions/{self.session.pk}/terminate/')
        self.session.refresh_from_db()
        self.assertIsNotNone(self.session.risk_score)

    def test_terminate_already_terminated_session_returns_400(self):
        self.client.post(f'/api/sessions/{self.session.pk}/terminate/')
        response = self.client.post(f'/api/sessions/{self.session.pk}/terminate/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('not active', response.json()['detail'])

    def test_terminate_completed_session_returns_400(self):
        self.session.status = ProctoringSession.Status.COMPLETED
        self.session.save()
        response = self.client.post(f'/api/sessions/{self.session.pk}/terminate/')
        self.assertEqual(response.status_code, 400)

    def test_unauthenticated_cannot_terminate_session(self):
        response = APIClient().post(f'/api/sessions/{self.session.pk}/terminate/')
        self.assertEqual(response.status_code, 401)


# ── Risk score computation ────────────────────────────────────────────────────

class RiskScoreTests(TestCase):
    """Verify the compute_risk_score() logic against the spec."""

    def setUp(self):
        self.inst = make_institution()
        self.session = make_session(self.inst)

    def test_zero_flags_gives_low_risk(self):
        self.session.total_flags = 0
        self.session.confirmed_flags = 0
        self.assertEqual(self.session.compute_risk_score(), ProctoringSession.RiskScore.LOW)

    def test_two_flags_gives_low_risk(self):
        self.session.total_flags = 2
        self.session.confirmed_flags = 0
        self.assertEqual(self.session.compute_risk_score(), ProctoringSession.RiskScore.LOW)

    def test_three_total_flags_gives_medium_risk(self):
        self.session.total_flags = 3
        self.session.confirmed_flags = 0
        self.assertEqual(self.session.compute_risk_score(), ProctoringSession.RiskScore.MEDIUM)

    def test_one_confirmed_flag_gives_medium_risk(self):
        self.session.total_flags = 1
        self.session.confirmed_flags = 1
        self.assertEqual(self.session.compute_risk_score(), ProctoringSession.RiskScore.MEDIUM)

    def test_six_total_flags_gives_high_risk(self):
        self.session.total_flags = 6
        self.session.confirmed_flags = 0
        self.assertEqual(self.session.compute_risk_score(), ProctoringSession.RiskScore.HIGH)

    def test_two_confirmed_flags_gives_high_risk(self):
        self.session.total_flags = 2
        self.session.confirmed_flags = 2
        self.assertEqual(self.session.compute_risk_score(), ProctoringSession.RiskScore.HIGH)


# ── Flagged events list / retrieve ────────────────────────────────────────────

class FlagListRetrieveTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.proctor = make_proctor(self.inst)
        self.session = make_session(self.inst)
        self.flag = make_flag(self.session)

        self.other_inst = make_institution('other.edu', 'Other University')
        self.other_session = make_session(self.other_inst)
        self.other_flag = make_flag(self.other_session)

        self.client = auth_client(self.proctor)

    def test_list_flags_returns_200(self):
        response = self.client.get('/api/sessions/flags/')
        self.assertEqual(response.status_code, 200)

    def test_list_flags_scoped_to_own_institution(self):
        response = self.client.get('/api/sessions/flags/')
        ids = [f['id'] for f in response.json()['results']]
        self.assertIn(str(self.flag.pk), ids)
        self.assertNotIn(str(self.other_flag.pk), ids)

    def test_list_flags_includes_enriched_fields(self):
        response = self.client.get('/api/sessions/flags/')
        flag_data = response.json()['results'][0]
        self.assertIn('event_type', flag_data)
        self.assertIn('student_name', flag_data)
        self.assertIn('exam_name', flag_data)
        self.assertIn('confidence_score', flag_data)

    def test_retrieve_flag_returns_200(self):
        response = self.client.get(f'/api/sessions/flags/{self.flag.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['event_type'], 'phone_detected')

    def test_retrieve_flag_other_institution_returns_404(self):
        response = self.client.get(f'/api/sessions/flags/{self.other_flag.pk}/')
        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_cannot_list_flags(self):
        response = APIClient().get('/api/sessions/flags/')
        self.assertEqual(response.status_code, 401)


# ── Flag review ───────────────────────────────────────────────────────────────

class FlagReviewTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.proctor = make_proctor(self.inst)
        self.session = make_session(self.inst)
        self.flag = make_flag(self.session)
        self.client = auth_client(self.proctor)

    def test_review_flag_as_valid_returns_200(self):
        response = self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {'verdict': 'valid', 'comments': 'Phone clearly visible'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)

    def test_review_persists_verdict_and_status(self):
        self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {'verdict': 'valid'},
            format='json',
        )
        self.flag.refresh_from_db()
        self.assertEqual(self.flag.status, FlaggedEvent.Status.REVIEWED)
        self.assertEqual(self.flag.verdict, FlaggedEvent.Verdict.VALID)
        self.assertEqual(self.flag.reviewed_by, self.proctor)
        self.assertIsNotNone(self.flag.reviewed_at)

    def test_review_valid_flag_increments_confirmed_flags(self):
        self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {'verdict': 'valid'},
            format='json',
        )
        self.session.refresh_from_db()
        self.assertEqual(self.session.confirmed_flags, 1)

    def test_review_invalid_flag_does_not_increment_confirmed_flags(self):
        self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {'verdict': 'invalid'},
            format='json',
        )
        self.session.refresh_from_db()
        self.assertEqual(self.session.confirmed_flags, 0)

    def test_review_already_reviewed_flag_returns_400(self):
        self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {'verdict': 'valid'},
            format='json',
        )
        response = self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {'verdict': 'invalid'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('Already reviewed', response.json()['detail'])

    def test_review_invalid_verdict_returns_400(self):
        response = self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {'verdict': 'not_a_real_verdict'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_review_missing_verdict_returns_400(self):
        response = self.client.post(
            f'/api/sessions/flags/{self.flag.pk}/review/',
            {},
            format='json',
        )
        self.assertEqual(response.status_code, 400)


# ── Flag escalate ─────────────────────────────────────────────────────────────

class FlagEscalateTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.proctor = make_proctor(self.inst)
        self.session = make_session(self.inst)
        self.flag = make_flag(self.session)
        self.client = auth_client(self.proctor)

    def test_escalate_flag_returns_200(self):
        response = self.client.post(f'/api/sessions/flags/{self.flag.pk}/escalate/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['detail'], 'Escalated.')

    def test_escalate_sets_escalated_at_timestamp(self):
        self.client.post(f'/api/sessions/flags/{self.flag.pk}/escalate/')
        self.flag.refresh_from_db()
        self.assertIsNotNone(self.flag.escalated_at)

    def test_escalate_other_institution_flag_returns_404(self):
        other_inst = make_institution('other.edu', 'Other University')
        other_session = make_session(other_inst)
        other_flag = make_flag(other_session)
        response = self.client.post(f'/api/sessions/flags/{other_flag.pk}/escalate/')
        self.assertEqual(response.status_code, 404)
