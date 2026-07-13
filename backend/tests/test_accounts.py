"""
Tests: /api/accounts/ endpoints

Covers:
  POST   /api/accounts/register/
  POST   /api/accounts/login/
  POST   /api/accounts/token/refresh/
  GET    /api/accounts/me/
  PATCH  /api/accounts/me/
  PUT    /api/accounts/me/change-password/
  GET    /api/accounts/institutions/
  PATCH  /api/accounts/institutions/{id}/
  GET    /api/accounts/users/
  GET    /api/accounts/users/{id}/
  POST   /api/accounts/users/{id}/deactivate/
  POST   /api/accounts/users/{id}/activate/
"""
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .base import auth_client, make_admin, make_institution, make_proctor


# ── Registration ──────────────────────────────────────────────────────────────

class RegisterTests(TestCase):

    def setUp(self):
        self.inst = make_institution('uni.edu', 'State University')
        self.client = APIClient()
        self.url = '/api/accounts/register/'

    def _payload(self, **overrides):
        base = {
            'name': 'New Proctor',
            'email': 'newproctor@uni.edu',
            'role': 'proctor',
            'password': 'SecureP@ss99',
            'password_confirm': 'SecureP@ss99',
        }
        base.update(overrides)
        return base

    def test_register_success_returns_201(self):
        response = self.client.post(self.url, self._payload(), format='json')
        self.assertEqual(response.status_code, 201)

    def test_register_creates_user_with_correct_institution(self):
        self.client.post(self.url, self._payload(), format='json')
        from apps.accounts.models import User
        user = User.objects.get(email='newproctor@uni.edu')
        self.assertEqual(user.institution, self.inst)
        self.assertEqual(user.role, 'proctor')

    def test_register_unknown_domain_returns_400(self):
        response = self.client.post(
            self.url, self._payload(email='user@unknown-domain.com'), format='json'
        )
        self.assertEqual(response.status_code, 400)
        # Custom exception handler wraps validation errors as {'error': {'code': ..., 'message': ...}}
        data = response.json()
        self.assertIn('error', data)
        self.assertIn('domain', data['error']['message'].lower())

    def test_register_password_mismatch_returns_400(self):
        response = self.client.post(
            self.url, self._payload(password_confirm='DifferentP@ss!'), format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_register_weak_password_returns_400(self):
        response = self.client.post(
            self.url, self._payload(password='123', password_confirm='123'), format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_register_duplicate_email_returns_400(self):
        self.client.post(self.url, self._payload(), format='json')
        response = self.client.post(self.url, self._payload(), format='json')
        self.assertEqual(response.status_code, 400)

    def test_register_inactive_institution_domain_rejected(self):
        self.inst.is_active = False
        self.inst.save()
        response = self.client.post(self.url, self._payload(), format='json')
        self.assertEqual(response.status_code, 400)


# ── Login / Token ─────────────────────────────────────────────────────────────

class LoginTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst, password='Admin@secure99')
        self.client = APIClient()
        self.login_url = '/api/accounts/login/'
        self.refresh_url = '/api/accounts/token/refresh/'

    def test_login_valid_credentials_returns_200_with_tokens(self):
        response = self.client.post(
            self.login_url,
            {'email': self.admin.email, 'password': 'Admin@secure99'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('access', data)
        self.assertIn('refresh', data)

    def test_login_wrong_password_returns_401(self):
        response = self.client.post(
            self.login_url,
            {'email': self.admin.email, 'password': 'WrongPassword!'},
            format='json',
        )
        self.assertEqual(response.status_code, 401)

    def test_login_nonexistent_user_returns_401(self):
        response = self.client.post(
            self.login_url,
            {'email': 'nobody@university.edu', 'password': 'Pass@123'},
            format='json',
        )
        self.assertEqual(response.status_code, 401)

    def test_token_refresh_returns_new_access_token(self):
        login = self.client.post(
            self.login_url,
            {'email': self.admin.email, 'password': 'Admin@secure99'},
            format='json',
        )
        refresh_token = login.json()['refresh']
        response = self.client.post(
            self.refresh_url, {'refresh': refresh_token}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.json())

    def test_token_refresh_invalid_token_returns_401(self):
        response = self.client.post(
            self.refresh_url, {'refresh': 'not-a-real-token'}, format='json'
        )
        self.assertEqual(response.status_code, 401)


# ── Me / Profile ──────────────────────────────────────────────────────────────

class MeTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst)
        self.client = auth_client(self.admin)

    def test_get_me_returns_own_profile(self):
        response = self.client.get('/api/accounts/me/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['email'], self.admin.email)
        self.assertEqual(data['role'], 'institution_admin')

    def test_get_me_unauthenticated_returns_401(self):
        response = APIClient().get('/api/accounts/me/')
        self.assertEqual(response.status_code, 401)

    def test_patch_me_updates_name(self):
        response = self.client.patch(
            '/api/accounts/me/', {'name': 'Updated Name'}, format='json'
        )
        self.assertEqual(response.status_code, 200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.name, 'Updated Name')

    def test_patch_me_does_not_expose_password(self):
        response = self.client.patch(
            '/api/accounts/me/', {'name': 'Test'}, format='json'
        )
        self.assertNotIn('password', response.json())


# ── Change Password ───────────────────────────────────────────────────────────

class ChangePasswordTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst, password='OldP@ss99')
        self.client = auth_client(self.admin)
        self.url = '/api/accounts/me/change-password/'

    def test_change_password_success_returns_200(self):
        response = self.client.put(
            self.url,
            {'old_password': 'OldP@ss99', 'new_password': 'NewP@ss99!'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['detail'], 'Password updated.')

    def test_change_password_wrong_old_password_returns_400(self):
        response = self.client.put(
            self.url,
            {'old_password': 'WrongOld!', 'new_password': 'NewP@ss99!'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_change_password_unauthenticated_returns_401(self):
        response = APIClient().put(
            self.url,
            {'old_password': 'OldP@ss99', 'new_password': 'NewP@ss99!'},
            format='json',
        )
        self.assertEqual(response.status_code, 401)

    def test_changed_password_allows_new_login(self):
        self.client.put(
            self.url,
            {'old_password': 'OldP@ss99', 'new_password': 'NewP@ss99!'},
            format='json',
        )
        response = APIClient().post(
            '/api/accounts/login/',
            {'email': self.admin.email, 'password': 'NewP@ss99!'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)


# ── Institution ViewSet ───────────────────────────────────────────────────────

class InstitutionViewSetTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst)
        self.proctor = make_proctor(self.inst)
        self.admin_client = auth_client(self.admin)
        self.proctor_client = auth_client(self.proctor)

    def test_admin_can_list_own_institution(self):
        response = self.admin_client.get('/api/accounts/institutions/')
        self.assertEqual(response.status_code, 200)
        results = response.json()['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['email_domain'], self.inst.email_domain)

    def test_proctor_cannot_list_institutions(self):
        response = self.proctor_client.get('/api/accounts/institutions/')
        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_cannot_list_institutions(self):
        response = APIClient().get('/api/accounts/institutions/')
        self.assertEqual(response.status_code, 401)

    def test_admin_can_retrieve_own_institution(self):
        response = self.admin_client.get(f'/api/accounts/institutions/{self.inst.pk}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['name'], self.inst.name)
        # Detail serializer includes api_key
        self.assertIn('api_key', data)

    def test_admin_cannot_retrieve_other_institution(self):
        other_inst = make_institution('other.edu', 'Other University')
        response = self.admin_client.get(f'/api/accounts/institutions/{other_inst.pk}/')
        self.assertEqual(response.status_code, 404)

    def test_admin_can_update_institution(self):
        response = self.admin_client.patch(
            f'/api/accounts/institutions/{self.inst.pk}/',
            {'review_deadline_hrs': 72},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.inst.refresh_from_db()
        self.assertEqual(self.inst.review_deadline_hrs, 72)

    def test_admin_cannot_update_other_institution(self):
        other_inst = make_institution('other.edu', 'Other University')
        response = self.admin_client.patch(
            f'/api/accounts/institutions/{other_inst.pk}/',
            {'review_deadline_hrs': 72},
            format='json',
        )
        self.assertEqual(response.status_code, 404)


# ── User ViewSet ──────────────────────────────────────────────────────────────

class UserViewSetTests(TestCase):

    def setUp(self):
        self.inst = make_institution()
        self.admin = make_admin(self.inst)
        self.proctor = make_proctor(self.inst)
        self.admin_client = auth_client(self.admin)

        # Second institution — should be invisible to this admin
        self.other_inst = make_institution('other.edu', 'Other University')
        self.other_proctor = make_proctor(self.other_inst, email='other@other.edu')

    def test_admin_lists_only_own_institution_users(self):
        response = self.admin_client.get('/api/accounts/users/')
        self.assertEqual(response.status_code, 200)
        emails = [u['email'] for u in response.json()['results']]
        self.assertIn(self.admin.email, emails)
        self.assertIn(self.proctor.email, emails)
        self.assertNotIn(self.other_proctor.email, emails)

    def test_proctor_cannot_list_users(self):
        client = auth_client(self.proctor)
        response = client.get('/api/accounts/users/')
        self.assertEqual(response.status_code, 403)

    def test_admin_can_retrieve_user_in_same_institution(self):
        response = self.admin_client.get(f'/api/accounts/users/{self.proctor.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['email'], self.proctor.email)

    def test_admin_cannot_retrieve_user_in_other_institution(self):
        response = self.admin_client.get(f'/api/accounts/users/{self.other_proctor.pk}/')
        self.assertEqual(response.status_code, 404)

    def test_admin_can_deactivate_user(self):
        response = self.admin_client.post(
            f'/api/accounts/users/{self.proctor.pk}/deactivate/'
        )
        self.assertEqual(response.status_code, 200)
        self.proctor.refresh_from_db()
        self.assertFalse(self.proctor.is_active)

    def test_admin_can_activate_user(self):
        self.proctor.is_active = False
        self.proctor.save()
        response = self.admin_client.post(
            f'/api/accounts/users/{self.proctor.pk}/activate/'
        )
        self.assertEqual(response.status_code, 200)
        self.proctor.refresh_from_db()
        self.assertTrue(self.proctor.is_active)

    def test_deactivate_user_in_other_institution_returns_404(self):
        response = self.admin_client.post(
            f'/api/accounts/users/{self.other_proctor.pk}/deactivate/'
        )
        self.assertEqual(response.status_code, 404)
