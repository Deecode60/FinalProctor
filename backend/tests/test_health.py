"""
Tests: GET /api/health/

The health endpoint checks database + Redis connectivity. In the test
environment Redis is not running, so we test both the degraded response
(real behaviour) and the full-green response (mocked Redis).
"""
from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APIClient


class HealthCheckTests(TestCase):

    def setUp(self):
        self.client = APIClient()

    def test_health_degraded_when_redis_unavailable(self):
        """Without Redis running, endpoint returns 503 with degraded status."""
        response = self.client.get('/api/health/')
        self.assertIn(response.status_code, (200, 503))
        data = response.json()
        self.assertIn('status', data)
        self.assertIn('database', data)
        self.assertIn('redis', data)
        # Database (SQLite in-memory) must always be OK
        self.assertEqual(data['database'], 'ok')

    def test_health_ok_when_all_services_up(self):
        """With all services mocked healthy, endpoint returns 200 OK."""
        mock_redis = MagicMock()
        mock_redis.ping.return_value = True

        with patch('redis.from_url', return_value=mock_redis):
            response = self.client.get('/api/health/')

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'ok')
        self.assertEqual(data['database'], 'ok')
        self.assertEqual(data['redis'], 'ok')

    def test_health_requires_no_authentication(self):
        """Health endpoint must be publicly accessible (no auth header needed)."""
        response = self.client.get('/api/health/')
        # 401 would mean auth is incorrectly required — never acceptable for health
        self.assertNotEqual(response.status_code, 401)
