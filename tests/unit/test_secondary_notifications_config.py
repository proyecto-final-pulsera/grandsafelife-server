"""Preferencias a través del repositorio real, con Firestore simulado."""
from copy import deepcopy
import unittest
from unittest.mock import ANY, Mock

from flask import Flask

from backend.database.repositories.repository_users import UsersRepository
from backend.http_api_rest.http_endpoints_users import UsersEndpoints
from backend.http_api_rest.http_validation import RequestValidationError


class SecondaryNotificationsConfigTests(unittest.TestCase):
    def setUp(self):
        self.data = {'name': 'Monitor', 'email': 'monitor@example.com',
                     'notifications_token': 'token', 'homes': {'home': {'role': 'admin'}},
                     'secondary_notifications_config': {'battery': True, 'worn': True, 'ble': True}}
        self.db = Mock()
        self.document = self.db.collection.return_value.document.return_value
        snapshot = Mock(id='monitor', exists=True)
        snapshot.to_dict.side_effect = lambda: deepcopy(self.data)
        self.document.get.return_value = snapshot
        self.document.update.side_effect = self.data.update
        self.repository = UsersRepository(self.db)
        endpoints = UsersEndpoints(self.repository)
        self.authentication = Mock()
        self.authentication.get_current_user_uid.return_value = ('monitor', 'MONITOR_APP')
        endpoints.authentication = self.authentication
        app = Flask(__name__)
        app.register_blueprint(endpoints.blueprint)

        @app.errorhandler(RequestValidationError)
        def invalid_request(error):
            return {'detail': error.errors}, 422

        self.client = app.test_client()
        self.url = '/grandsafelife/api/v1/users/monitor/secondary_notifications_config'
        self.headers = {'Authorization': 'Bearer test'}

    def test_post_persists_and_get_reads_saved_preferences(self):
        defaults = {'battery': True, 'worn': True, 'ble': True}
        self.assertEqual(self.client.get(self.url, headers=self.headers).json['resp'], defaults)
        self.document.update.assert_not_called()
        for config in [defaults, dict.fromkeys(defaults, False), {**defaults, 'worn': False}]:
            response = self.client.post(self.url, headers=self.headers, json=config)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json['op_status'], 0)
            self.assertEqual(response.json['resp'], config)
            self.document.update.assert_called_with({
                'secondary_notifications_config': config, 'updated_at': ANY,
            })
            self.assertEqual(self.data['secondary_notifications_config'], config)
            self.assertEqual(self.client.get(self.url, headers=self.headers).json['resp'], config)
        self.assertEqual(self.data['name'], 'Monitor')
        self.assertEqual(self.data['notifications_token'], 'token')
        self.assertEqual(self.data['homes'], {'home': {'role': 'admin'}})
        self.db.collection.assert_called_with('users')
        self.db.collection.return_value.document.assert_called_with('monitor')

    def test_missing_preferences_default_to_enabled_without_writes(self):
        self.data.pop('secondary_notifications_config')
        response = self.client.get(self.url, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['resp'], {'battery': True, 'worn': True, 'ble': True})
        self.document.update.assert_not_called()

    def test_missing_users_return_404_without_creating_documents(self):
        self.document.get.return_value.exists = False
        for method in ['GET', 'POST']:
            body = {'json': {'battery': True, 'worn': False, 'ble': True}} if method == 'POST' else {}
            response = self.client.open(self.url, method=method, headers=self.headers, **body)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json['op_status'], 7)
        self.document.update.assert_not_called()
        self.document.set.assert_not_called()

    def test_post_rejects_missing_extra_or_non_boolean_fields(self):
        config = {'battery': True, 'worn': False, 'ble': True}
        for body in [{}, {'battery': True}, {**config, 'extra': True}]:
            self.assertEqual(self.client.post(self.url, headers=self.headers, json=body).status_code, 422)
        for field in config:
            for value in ['true', 'false', 0, 1, None]:
                with self.subTest(field=field, value=value):
                    response = self.client.post(self.url, headers=self.headers, json={**config, field: value})
                    self.assertEqual(response.status_code, 422)
        self.assertEqual(self.db.mock_calls, [])

    def test_authentication_and_ownership_are_required(self):
        config = {'battery': True, 'worn': True, 'ble': True}
        for method in ['GET', 'POST']:
            body = {'json': config} if method == 'POST' else {}
            self.assertEqual(self.client.open(self.url, method=method, **body).status_code, 422)
            self.authentication.get_current_user_uid.side_effect = ValueError('Invalid token')
            self.assertEqual(self.client.open(self.url, method=method, headers=self.headers, **body).status_code, 401)
            self.authentication.get_current_user_uid.side_effect = None
            self.authentication.get_current_user_uid.return_value = ('other', 'MONITOR_APP')
            self.assertEqual(self.client.open(self.url, method=method, headers=self.headers, **body).status_code, 403)
        self.assertEqual(self.db.mock_calls, [])


class NewUserNotificationDefaultsTests(unittest.TestCase):
    def test_creation_passes_enabled_defaults_to_repository(self):
        repository = Mock()
        repository.create_user.return_value = {'user_id': 'monitor'}
        endpoints = UsersEndpoints(repository)
        endpoints.authentication = Mock()
        endpoints.authentication.get_current_user_uid.return_value = ('monitor', 'MONITOR_APP')
        app = Flask(__name__)
        app.register_blueprint(endpoints.blueprint)
        response = app.test_client().post('/grandsafelife/api/v1/users',
            json={'user_id': 'monitor', 'data': {'name': 'Monitor'}},
            headers={'Authorization': 'Bearer test'})
        self.assertEqual(response.status_code, 200)
        repository.create_user.assert_called_once_with({
            'name': 'Monitor',
            'secondary_notifications_config': {'battery': True, 'worn': True, 'ble': True},
        }, 'monitor')


if __name__ == '__main__':
    unittest.main()
