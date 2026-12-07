"""Notificaciones de batería sin envíos reales ni acceso a Firebase."""
import unittest
from unittest.mock import Mock, patch

from flask import Flask

from backend.database.repositories.repository_devices import DevicesRepository
from backend.http_api_rest.http_endpoints_devices import DevicesEndpoints
from backend.http_api_rest.http_validation import RequestValidationError
from backend.notifications.notifications import Notifications


class LowBatteryTests(unittest.TestCase):
    def setUp(self):
        self.devices, self.homes, self.users, self.notifier = [Mock() for _ in range(4)]
        self.devices.get_device_by_id.return_value = {
            'owner_id': 'owner', 'home_id': 'home', 'name': 'Abuela',
        }
        self.device = self.devices.get_device_by_id.return_value
        self.db = Mock()
        document = self.db.collection.return_value.document.return_value
        document.get.return_value.exists = True
        document.get.return_value.to_dict.side_effect = lambda: dict(self.device)
        self.db.transaction.return_value.update.side_effect = lambda _, data: self.device.update(data)
        transactional = patch(
            'backend.database.repositories.repository_devices.firestore.transactional',
            side_effect=lambda callback: callback,
        )
        transactional.start()
        self.addCleanup(transactional.stop)
        self.devices.update_battery.side_effect = DevicesRepository(self.db).update_battery
        self.homes.get_home_by_id.return_value = {'members': {
            'owner': {'role': 'admin'}, 'monitor': {'role': 'member'},
            'duplicate': {'role': 'member'}, 'no-token': {'role': 'member'},
        }}
        self.user_data = {
            'owner': {'notifications_token': 'owner-token'},
            'monitor': {'notifications_token': 'monitor-token'},
            'duplicate': {'notifications_token': 'monitor-token'},
            'no-token': {},
        }
        self.users.get_user_by_id.side_effect = self.user_data.get
        endpoints = DevicesEndpoints(self.devices, self.homes, self.users, self.notifier)
        self.authentication = Mock()
        endpoints.authentication = self.authentication
        self.authentication.get_current_user_uid.return_value = 'owner'
        app = Flask(__name__)
        app.register_blueprint(endpoints.blueprint)

        @app.errorhandler(RequestValidationError)
        def invalid_request(error):
            return {'detail': error.errors}, 422

        self.client = app.test_client()

    def post(self, level):
        return self.client.post('/grandsafelife/api/v1/wristband-battery',
                                json={'device_id': 'band', 'level': level},
                                headers={'Authorization': 'Bearer test'})

    def test_low_levels_notify_home_members_and_save_battery(self):
        for level, threshold in ((30, 30), (29, 30), (0, 10)):
            with self.subTest(level=level):
                self.device.pop('battery_notified_thresholds', None)
                self.notifier.reset_mock()
                response = self.post(level)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json['op_status'], 0)
                self.devices.update_battery.assert_called_with('band', level)
                self.assertEqual(self.device['battery'], level)
                self.notifier.send_low_battery_notification.assert_called_once_with(
                    ['owner-token', 'monitor-token'], 'home', 'band', 'Abuela', threshold=threshold)
                self.homes.get_home_by_id.assert_called_with('home')

    def test_above_threshold_only_saves_battery(self):
        self.assertEqual(self.post(31).status_code, 200)
        self.devices.update_battery.assert_called_once_with('band', 31)
        self.assertEqual(self.device['battery'], 31)
        self.users.get_user_by_id.assert_not_called()
        self.notifier.send_low_battery_notification.assert_not_called()

    def test_descent_notifies_each_threshold_once(self):
        for level in (35, 30, 30, 29, 28, 27, 21, 20, 19, 11, 10, 9, 0, 0):
            self.assertEqual(self.post(level).status_code, 200)
        self.assertEqual(
            [call.kwargs['threshold'] for call in self.notifier.send_low_battery_notification.call_args_list],
            [30, 20, 10],
        )
        self.assertEqual(self.device['battery'], 0)

    def test_rearming_requires_strictly_exceeding_each_reset_level(self):
        for threshold in (30, 20, 10):
            with self.subTest(threshold=threshold):
                self.device.pop('battery_notified_thresholds', None)
                self.notifier.reset_mock()
                for level in (threshold, threshold + 1, threshold, threshold + 2, threshold):
                    self.post(level)
                self.assertEqual(self.notifier.send_low_battery_notification.call_count, 1)
                self.post(threshold + 3)
                self.post(threshold)
                self.assertEqual(self.notifier.send_low_battery_notification.call_count, 2)
                self.assertEqual(self.notifier.send_low_battery_notification.call_args.kwargs,
                                 {'threshold': threshold})

    def test_partial_recharge_rearms_only_lower_thresholds(self):
        for level in (30, 20, 10, 23, 20, 10, 13, 10):
            self.post(level)
        self.assertEqual(
            [call.kwargs['threshold'] for call in self.notifier.send_low_battery_notification.call_args_list],
            [30, 20, 10, 20, 10, 10],
        )

    def test_skipped_thresholds_send_only_most_critical_notice(self):
        for level in (40, 9, 8, 10, 20, 30):
            self.post(level)
        self.assertEqual(
            [call.kwargs['threshold'] for call in self.notifier.send_low_battery_notification.call_args_list],
            [10],
        )

    def test_persisted_state_survives_repository_restart(self):
        self.post(30)
        self.devices.update_battery.side_effect = DevicesRepository(self.db).update_battery
        self.post(29)
        self.assertEqual(self.notifier.send_low_battery_notification.call_count, 1)

    def test_devices_have_independent_threshold_state(self):
        states = {'band-a': {}, 'band-b': {}}
        documents = {}
        for device_id, state in states.items():
            document = Mock(id=device_id)
            document.get.return_value.exists = True
            document.get.return_value.to_dict.side_effect = lambda state=state: dict(state)
            documents[device_id] = document
        self.db.collection.return_value.document.side_effect = documents.get
        self.db.transaction.return_value.update.side_effect = (
            lambda document, data: states[document.id].update(data)
        )
        repository = DevicesRepository(self.db)
        self.assertEqual(repository.update_battery('band-a', 30), 30)
        self.assertEqual(repository.update_battery('band-b', 30), 30)
        self.assertIsNone(repository.update_battery('band-a', 29))
        self.assertIsNone(repository.update_battery('band-b', 33))
        self.assertIsNone(repository.update_battery('band-a', 29))
        self.assertEqual(repository.update_battery('band-b', 30), 30)

    @patch('backend.notifications.notifications.messaging.send')
    def test_battery_push_body_identifies_each_threshold(self, send):
        for threshold in (30, 20, 10):
            Notifications().send_low_battery_notification(
                ['token'], 'home', 'band', 'Abuela', threshold=threshold)
            self.assertEqual(send.call_args.args[0].notification.body,
                             f'La batería de Abuela está al {threshold}% o menos. Recargá la pulsera.')

    def test_missing_tokens_still_saves_battery(self):
        self.users.get_user_by_id.side_effect = lambda _: {}
        self.assertEqual(self.post(20).status_code, 200)
        self.devices.update_battery.assert_called_once()
        self.users.get_user_by_id.side_effect = self.user_data.get
        self.post(19)
        self.notifier.send_low_battery_notification.assert_not_called()

    def test_invalid_levels_do_not_write_or_notify(self):
        for level in (-1, 101, '20', True, None):
            with self.subTest(level=level):
                self.assertEqual(self.post(level).status_code, 422)
        self.devices.update_device.assert_not_called()
        self.devices.update_battery.assert_not_called()
        self.notifier.send_low_battery_notification.assert_not_called()

    def test_unauthorized_reports_do_not_write_or_notify(self):
        self.authentication.get_current_user_uid.side_effect = ValueError('Invalid token')
        self.assertEqual(self.post(20).status_code, 401)
        self.authentication.get_current_user_uid.side_effect = None
        self.authentication.get_current_user_uid.return_value = 'other'
        self.assertEqual(self.post(20).status_code, 403)
        self.authentication.get_current_user_uid.return_value = 'owner'
        self.homes.get_home_by_id.return_value = {'members': {'owner': {'role': 'member'}}}
        self.assertEqual(self.post(20).status_code, 403)
        self.devices.update_device.assert_not_called()
        self.devices.update_battery.assert_not_called()
        self.notifier.send_low_battery_notification.assert_not_called()

    @patch('backend.notifications.notifications.messaging.send')
    def test_push_has_visible_notification_normal_priority_and_routing_data(self, send):
        Notifications().send_low_battery_notification(['token-a', 'token-b'], 'home', 'band', 'Abuela')
        self.assertEqual(send.call_count, 2)
        for call, token in zip(send.call_args_list, ['token-a', 'token-b']):
            message = call.args[0]
            self.assertEqual(message.token, token)
            self.assertEqual(message.notification.title, 'Batería Abuela baja')
            self.assertEqual(message.android.priority, 'normal')
            self.assertEqual(message.data, {
                'type': 'low_battery', 'home_id': 'home', 'deviceUID': 'band', 'name': 'Abuela',
            })

    def test_disconnect_and_removal_save_state_and_notify_home(self):
        for path, payload, saved, method in [
            ('wristband-ble-status', {'connected': False}, {'ble_connected': False},
             'send_ble_disconnected_notification'),
            ('wristband-state', {'state': 'NOT_WORN'}, {'is_worn': False},
             'send_wristband_removed_notification'),
        ]:
            with self.subTest(path=path):
                self.notifier.reset_mock()
                response = self.client.post('/grandsafelife/api/v1/' + path,
                    json={'device_id': 'band', **payload},
                    headers={'Authorization': 'Bearer test'})
                self.assertEqual(response.status_code, 200)
                self.devices.update_device.assert_called_with('band', saved)
                getattr(self.notifier, method).assert_called_once_with(
                    ['owner-token', 'monitor-token'], 'home', 'band', 'Abuela')
                self.assertEqual(len(self.notifier.mock_calls), 1)

    def test_connected_and_worn_reports_do_not_notify(self):
        for path, payload in [
            ('wristband-ble-status', {'connected': True}),
            ('wristband-state', {'state': 'WORN'}),
        ]:
            response = self.client.post('/grandsafelife/api/v1/' + path,
                json={'device_id': 'band', **payload},
                headers={'Authorization': 'Bearer test'})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.notifier.mock_calls, [])

    def test_disconnect_and_removal_without_tokens_still_save_state(self):
        self.users.get_user_by_id.side_effect = lambda _: {}
        for path, payload in [
            ('wristband-ble-status', {'connected': False}),
            ('wristband-state', {'state': 'NOT_WORN'}),
        ]:
            response = self.client.post('/grandsafelife/api/v1/' + path,
                json={'device_id': 'band', **payload},
                headers={'Authorization': 'Bearer test'})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.devices.update_device.call_count, 2)
        self.assertEqual(self.notifier.mock_calls, [])

    def test_invalid_or_unauthorized_secondary_reports_do_not_notify(self):
        for path, payload in [
            ('wristband-ble-status', {'connected': 'false'}),
            ('wristband-state', {'state': 'REMOVED'}),
        ]:
            response = self.client.post('/grandsafelife/api/v1/' + path,
                json={'device_id': 'band', **payload},
                headers={'Authorization': 'Bearer test'})
            self.assertEqual(response.status_code, 422)
        self.authentication.get_current_user_uid.return_value = 'other'
        for path, payload in [
            ('wristband-ble-status', {'connected': False}),
            ('wristband-state', {'state': 'NOT_WORN'}),
        ]:
            response = self.client.post('/grandsafelife/api/v1/' + path,
                json={'device_id': 'band', **payload},
                headers={'Authorization': 'Bearer test'})
            self.assertEqual(response.status_code, 403)
        self.devices.update_device.assert_not_called()
        self.assertEqual(self.notifier.mock_calls, [])

    def test_each_secondary_event_filters_its_own_preference(self):
        self.user_data['owner']['secondary_notifications_config'] = {
            'battery': False, 'ble': True, 'worn': False,
        }
        self.user_data['monitor']['secondary_notifications_config'] = {
            'battery': True, 'ble': False, 'worn': True,
        }
        # El token duplicado solo puede incluirse si algún usuario lo habilita.
        self.user_data['duplicate']['secondary_notifications_config'] = {
            'battery': False, 'ble': False, 'worn': False,
        }
        for path, payload, method, expected in [
            ('wristband-battery', {'level': 20}, 'send_low_battery_notification', ['monitor-token']),
            ('wristband-ble-status', {'connected': False}, 'send_ble_disconnected_notification', ['owner-token']),
            ('wristband-state', {'state': 'NOT_WORN'}, 'send_wristband_removed_notification', ['monitor-token']),
        ]:
            with self.subTest(path=path):
                self.notifier.reset_mock()
                response = self.client.post('/grandsafelife/api/v1/' + path,
                    json={'device_id': 'band', **payload},
                    headers={'Authorization': 'Bearer test'})
                self.assertEqual(response.status_code, 200)
                getattr(self.notifier, method).assert_called_once_with(
                    expected, 'home', 'band', 'Abuela',
                    **({'threshold': 20} if path == 'wristband-battery' else {}))

    def test_all_disabled_still_save_device_state_without_sending(self):
        for user in self.user_data.values():
            user['secondary_notifications_config'] = dict.fromkeys(['battery', 'ble', 'worn'], False)
        for path, payload in [
            ('wristband-battery', {'level': 20}),
            ('wristband-ble-status', {'connected': False}),
            ('wristband-state', {'state': 'NOT_WORN'}),
        ]:
            response = self.client.post('/grandsafelife/api/v1/' + path,
                json={'device_id': 'band', **payload},
                headers={'Authorization': 'Bearer test'})
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.devices.update_device.call_count, 2)
        self.devices.update_battery.assert_called_once_with('band', 20)
        self.assertEqual(self.notifier.mock_calls, [])

    def test_preferences_are_reloaded_on_each_report_and_missing_fields_default_to_enabled(self):
        self.user_data['owner']['secondary_notifications_config'] = {'battery': False}
        self.user_data['duplicate'] = None
        self.post(20)
        self.notifier.send_low_battery_notification.assert_called_once_with(
            ['monitor-token'], 'home', 'band', 'Abuela', threshold=20)
        self.notifier.reset_mock()
        self.post(33)
        self.user_data['owner']['secondary_notifications_config']['battery'] = True
        self.user_data['monitor']['secondary_notifications_config'] = {'battery': False}
        self.post(20)
        self.notifier.send_low_battery_notification.assert_called_once_with(
            ['owner-token'], 'home', 'band', 'Abuela', threshold=20)
        self.notifier.reset_mock()
        self.client.post('/grandsafelife/api/v1/wristband-state',
            json={'device_id': 'band', 'state': 'NOT_WORN'},
            headers={'Authorization': 'Bearer test'})
        self.notifier.send_wristband_removed_notification.assert_called_once_with(
            ['owner-token', 'monitor-token'], 'home', 'band', 'Abuela')

    @patch('backend.notifications.notifications.messaging.send')
    def test_disconnect_and_removal_push_payloads(self, send):
        notifier = Notifications()
        for method, event_type, title in [
            (notifier.send_ble_disconnected_notification, 'ble_disconnected', 'BLE desconectado: Abuela'),
            (notifier.send_wristband_removed_notification, 'wristband_removed', 'Pulsera quitada: Abuela'),
        ]:
            with self.subTest(event_type=event_type):
                send.reset_mock()
                method(['token-a', 'token-b'], 'home', 'band', 'Abuela')
                self.assertEqual(send.call_count, 2)
                for call, token in zip(send.call_args_list, ['token-a', 'token-b']):
                    message = call.args[0]
                    self.assertEqual(message.token, token)
                    self.assertEqual(message.android.priority, 'normal')
                    self.assertEqual(message.notification.title, title)
                    self.assertTrue(message.notification.body)
                    self.assertEqual(message.data, {
                        'type': event_type, 'home_id': 'home', 'deviceUID': 'band', 'name': 'Abuela',
                    })


if __name__ == '__main__':
    unittest.main()
