"""Conectividad de pulseras sin acceder a Firebase ni a servicios externos."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock

from flask import Flask
from google.cloud import firestore

from backend.database.repositories.repository_devices import DevicesRepository
from backend.http_api_rest.http_endpoints_devices import DevicesEndpoints
from backend.http_api_rest.http_validation import RequestValidationError


class DeviceConnectivityTests(unittest.TestCase):
    def setUp(self):
        self.data = {
            'type': 'pulsera', 'owner_id': 'owner', 'home_id': 'home',
            'is_active': True,
        }
        self.document = Mock(id='band', exists=True)
        self.document.to_dict.side_effect = lambda: deepcopy(self.data)
        self.db = Mock()
        collection = self.db.collection.return_value
        collection.document.return_value.get.return_value = self.document
        collection.where.return_value.get.return_value = [self.document]
        collection.document.return_value.update.side_effect = self.update
        self.repository = DevicesRepository(self.db)
        homes = Mock()
        homes.get_home_by_id.return_value = {'members': {'owner': {'role': 'admin'}}}
        self.endpoints = DevicesEndpoints(self.repository, homes)
        self.endpoints.authentication = Mock()
        self.endpoints.authentication.get_current_user_uid.return_value = ('owner', 'WRISTBAND_APP')
        app = Flask(__name__)
        app.register_blueprint(self.endpoints.blueprint)

        @app.errorhandler(RequestValidationError)
        def invalid_request(error):
            return {'detail': error.errors}, 422

        self.client = app.test_client()
        self.prefix = '/grandsafelife/api/v1'

    def update(self, fields):
        for field, value in fields.items():
            self.data[field] = datetime.now(timezone.utc) if value is firestore.SERVER_TIMESTAMP else value

    def post(self, path, body):
        return self.client.post(self.prefix + path, json=body, headers={'Authorization': 'Bearer test'})

    def test_activity_requires_fresh_app_keep_alive_and_connected_ble(self):
        now = datetime.now(timezone.utc)
        for timestamp, connected, expected in [
            (now - timedelta(minutes=1), True, True),
            (now - timedelta(minutes=1), False, False),
            (now - timedelta(minutes=1), None, False),
            (now - timedelta(minutes=1), 'true', False),
            (now - timedelta(minutes=5), True, True),
            (now - timedelta(minutes=14, seconds=59), True, True),
            (now - timedelta(minutes=15), True, False),
            (now - timedelta(minutes=16), True, False),
            (now + timedelta(minutes=1), True, False),
            (None, True, False),
            (12345, True, False),
        ]:
            with self.subTest(timestamp=timestamp, connected=connected):
                self.data.update(app_keep_alive=timestamp, ble_connected=connected)
                result = self.repository.get_device_by_id('band')
                self.assertIs(result['is_active'], expected)

    def test_keep_alive_and_ble_are_persisted_independently(self):
        response = self.post('/wristband-app-keep-alive', {'device_id': 'band'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['op_status'], 0)
        self.assertIsInstance(self.data['app_keep_alive'], datetime)
        self.assertNotIn('ble_connected', self.data)
        self.assertFalse(self.repository.get_device_by_id('band')['is_active'])
        timestamp = self.data['app_keep_alive']

        self.assertEqual(self.post('/wristband-ble-status', {
            'device_id': 'band', 'connected': True,
        }).status_code, 200)
        self.assertEqual(self.data['app_keep_alive'], timestamp)
        self.assertTrue(self.repository.get_device_by_id('band')['is_active'])

        self.post('/wristband-ble-status', {'device_id': 'band', 'connected': False})
        self.post('/wristband-app-keep-alive', {'device_id': 'band'})
        self.assertIs(self.data['ble_connected'], False)
        self.assertFalse(self.repository.get_device_by_id('band')['is_active'])

    def test_device_queries_return_computed_activity_and_serializable_timestamp(self):
        timestamp = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.data.update(app_keep_alive=timestamp, ble_connected=True, is_active=False)
        for path in ['/devices/band', '/homes/home/devices', '/users/owner/devices']:
            with self.subTest(path=path):
                response = self.client.get(self.prefix + path, headers={'Authorization': 'Bearer test'})
                self.assertEqual(response.status_code, 200)
                device = response.json['resp']
                if path != '/devices/band':
                    device = device['band']
                self.assertIs(device['is_active'], True)
                self.assertEqual(device['app_keep_alive'], int(timestamp.timestamp() * 1000))
        self.assertIs(self.data['is_active'], False)

    def test_wear_status_does_not_change_connectivity(self):
        timestamp = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.data.update(app_keep_alive=timestamp, ble_connected=True)
        for state, expected in [('WORN', True), ('NOT_WORN', False)]:
            with self.subTest(state=state):
                response = self.post('/wristband-state', {'device_id': 'band', 'state': state})
                self.assertEqual(response.status_code, 200)
                self.assertIs(self.data['is_worn'], expected)
                self.assertIs(self.data['ble_connected'], True)
                self.assertEqual(self.data['app_keep_alive'], timestamp)
                self.assertTrue(self.repository.get_device_by_id('band')['is_active'])
        for state in ('DISCONNECTED', 'WEARED', 'NO_WEARED'):
            self.assertEqual(self.post('/wristband-state', {
                'device_id': 'band', 'state': state,
            }).status_code, 422)
        self.assertIs(self.data['is_worn'], False)
        self.assertIs(self.data['ble_connected'], True)

    def test_hub_status_is_unchanged(self):
        self.data['type'] = 'hub'
        self.assertTrue(self.repository.get_device_by_id('band')['is_active'])

    def test_invalid_ble_values_are_rejected_without_writes(self):
        for connected in ['true', 1, None]:
            with self.subTest(connected=connected):
                self.assertEqual(self.post('/wristband-ble-status', {
                    'device_id': 'band', 'connected': connected,
                }).status_code, 422)
        self.assertEqual(self.post('/wristband-app-keep-alive', {}).status_code, 422)
        self.db.collection.return_value.document.return_value.update.assert_not_called()

    def test_unauthorized_reporting_does_not_write(self):
        self.endpoints.authentication.get_current_user_uid.return_value = ('other', 'WRISTBAND_APP')
        for path, body in [
            ('/wristband-app-keep-alive', {'device_id': 'band'}),
            ('/wristband-ble-status', {'device_id': 'band', 'connected': True}),
        ]:
            self.assertEqual(self.post(path, body).status_code, 403)
        self.db.collection.return_value.document.return_value.update.assert_not_called()


if __name__ == '__main__':
    unittest.main()
