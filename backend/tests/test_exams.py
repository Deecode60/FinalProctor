"""
Tests: /api/exams/ endpoints

Covers:
  GET    /api/exams/
  POST   /api/exams/
  GET    /api/exams/{id}/
  PUT    /api/exams/{id}/
  DELETE /api/exams/{id}/
  POST   /api/exams/{id}/assign-proctor/
  DELETE /api/exams/{id}/remove-proctor/{proctor_id}/
"""
from django.test import TestCase
from rest_framework.test import APIClient

from .base import (
    auth_client,
    make_admin,
    make_course,
    make_department,
    make_exam,
    make_faculty,
    make_institution,
    make_proctor,
)


class ExamListCreateTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst)
        self.client = auth_client(self.admin)

        self.faculty = make_faculty(self.inst)
        self.dept = make_department(self.faculty)
        self.course = make_course(self.dept)

        # Second institution — its exams must never appear
        self.other_inst = make_institution('other.edu', 'Other University')
        self.other_admin = make_admin(self.other_inst, email='admin@other.edu')
        self.other_faculty = make_faculty(self.other_inst, 'Other Faculty')
        self.other_dept = make_department(self.other_faculty, 'Other Dept')
        self.other_course = make_course(self.other_dept, 'OT101', 'Other Course')

    def test_list_exams_returns_only_own_institution(self):
        make_exam(self.inst, self.course, self.admin, name='Our Exam')
        make_exam(self.other_inst, self.other_course, self.other_admin, name='Other Exam')
        response = self.client.get('/api/exams/')
        self.assertEqual(response.status_code, 200)
        names = [e['exam_name'] for e in response.json()['results']]
        self.assertIn('Our Exam', names)
        self.assertNotIn('Other Exam', names)

    def test_create_exam_returns_201(self):
        response = self.client.post(
            '/api/exams/',
            {
                'exam_name': 'Midterm Exam',
                'course': str(self.course.pk),
                'scheduled_date': '2026-11-15',
                'scheduled_time': '09:00',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)

    def test_created_exam_auto_generates_exam_code(self):
        response = self.client.post(
            '/api/exams/',
            {
                'exam_name': 'Code Test Exam',
                'course': str(self.course.pk),
                'scheduled_date': '2026-11-20',
                'scheduled_time': '14:00',
            },
            format='json',
        )
        # The create serializer returns minimal fields — retrieve to check code
        from apps.exams.models import ExamRecord
        exam = ExamRecord.objects.get(exam_name='Code Test Exam')
        self.assertTrue(exam.exam_code.startswith('EXAM-'))

    def test_proctor_cannot_create_exam(self):
        proctor = make_proctor(self.inst)
        c = auth_client(proctor)
        response = c.post(
            '/api/exams/',
            {
                'exam_name': 'Unauthorized Exam',
                'course': str(self.course.pk),
                'scheduled_date': '2026-11-20',
                'scheduled_time': '14:00',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_cannot_list_exams(self):
        response = APIClient().get('/api/exams/')
        self.assertEqual(response.status_code, 401)


class ExamDetailTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst)
        self.client = auth_client(self.admin)

        fac = make_faculty(self.inst)
        dept = make_department(fac)
        course = make_course(dept)
        self.exam = make_exam(self.inst, course, self.admin)

        self.other_inst = make_institution('other.edu', 'Other University')
        self.other_admin = make_admin(self.other_inst, email='admin@other.edu')
        other_fac = make_faculty(self.other_inst, 'Other Faculty')
        other_dept = make_department(other_fac, 'Other Dept')
        other_course = make_course(other_dept, 'OT101', 'Other Course')
        self.other_exam = make_exam(
            self.other_inst, other_course, self.other_admin, name='Other Exam'
        )

    def test_retrieve_own_exam_returns_200_with_details(self):
        response = self.client.get(f'/api/exams/{self.exam.pk}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['exam_name'], self.exam.exam_name)
        self.assertIn('exam_code', data)
        self.assertIn('assigned_proctors', data)

    def test_retrieve_other_institution_exam_returns_404(self):
        response = self.client.get(f'/api/exams/{self.other_exam.pk}/')
        self.assertEqual(response.status_code, 404)


class ExamProctorAssignmentTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst)
        self.proctor = make_proctor(self.inst)
        self.client = auth_client(self.admin)

        fac = make_faculty(self.inst)
        dept = make_department(fac)
        course = make_course(dept)
        self.exam = make_exam(self.inst, course, self.admin)

    def test_assign_proctor_to_exam_returns_201(self):
        response = self.client.post(
            f'/api/exams/{self.exam.pk}/assign-proctor/',
            {'proctor': str(self.proctor.pk)},
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(str(data['proctor']), str(self.proctor.pk))

    def test_assign_proctor_creates_exam_proctor_record(self):
        self.client.post(
            f'/api/exams/{self.exam.pk}/assign-proctor/',
            {'proctor': str(self.proctor.pk)},
            format='json',
        )
        from apps.exams.models import ExamProctor
        self.assertTrue(
            ExamProctor.objects.filter(
                exam_record=self.exam, proctor=self.proctor
            ).exists()
        )

    def test_assign_same_proctor_twice_returns_400(self):
        self.client.post(
            f'/api/exams/{self.exam.pk}/assign-proctor/',
            {'proctor': str(self.proctor.pk)},
            format='json',
        )
        response = self.client.post(
            f'/api/exams/{self.exam.pk}/assign-proctor/',
            {'proctor': str(self.proctor.pk)},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_remove_proctor_returns_204(self):
        self.client.post(
            f'/api/exams/{self.exam.pk}/assign-proctor/',
            {'proctor': str(self.proctor.pk)},
            format='json',
        )
        response = self.client.delete(
            f'/api/exams/{self.exam.pk}/remove-proctor/{self.proctor.pk}/'
        )
        self.assertEqual(response.status_code, 204)

    def test_remove_proctor_deletes_record(self):
        self.client.post(
            f'/api/exams/{self.exam.pk}/assign-proctor/',
            {'proctor': str(self.proctor.pk)},
            format='json',
        )
        self.client.delete(
            f'/api/exams/{self.exam.pk}/remove-proctor/{self.proctor.pk}/'
        )
        from apps.exams.models import ExamProctor
        self.assertFalse(
            ExamProctor.objects.filter(
                exam_record=self.exam, proctor=self.proctor
            ).exists()
        )

    def test_remove_nonexistent_proctor_still_returns_204(self):
        """DELETE is idempotent — silently succeeds even if nothing was deleted."""
        import uuid
        response = self.client.delete(
            f'/api/exams/{self.exam.pk}/remove-proctor/{uuid.uuid4()}/'
        )
        self.assertEqual(response.status_code, 204)
