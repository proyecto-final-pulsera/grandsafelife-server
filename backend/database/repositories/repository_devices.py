"""Repositorio de dispositivos autenticados mediante Cloud Firestore."""
from datetime import datetime, timedelta, timezone
from google.api_core.exceptions import NotFound
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from ..database import get_firestore_client


APP_KEEP_ALIVE_TIMEOUT = timedelta(minutes=15)
LOW_BATTERY_THRESHOLDS = (30, 20, 10)


class DevicesRepository:
    #---------------------------------------
    # Helpers comunes
    #---------------------------------------
    @staticmethod
    def _device_data(document):
        if not document.exists:
            return None
        data = document.to_dict()
        data.pop('notifications_token', None)
        data['id'] = document.id
        # Los hubs conservan su estado; las pulseras requieren app y BLE activos.
        if data.get('type') == 'pulsera':
            last_keep_alive = data.get('app_keep_alive')
            data['is_active'] = (
                isinstance(last_keep_alive, datetime)
                and last_keep_alive.tzinfo is not None
                and timedelta(0) <= datetime.now(timezone.utc) - last_keep_alive < APP_KEEP_ALIVE_TIMEOUT
                and data.get('ble_connected') is True
            )
        for field in ('created_at', 'updated_at', 'app_keep_alive'):
            if isinstance(data.get(field), datetime):
                data[field] = int(data[field].timestamp() * 1000)
        return data

    def _query_devices(self, field, value):
        documents = self.db.collection('devices').where(
            filter=FieldFilter(field, '==', value)
        ).get()
        # La API REST devuelve un mapa por ID; la app lo convierte en lista.
        return {document.id: self._device_data(document) for document in documents}

    def __init__(self, db=None):
        self._db = db

    @property
    def db(self):
        if self._db is None:
            self._db = get_firestore_client()
        return self._db


    #---------------------------------------
    # Dispositivos
    #---------------------------------------
    def create_device(self, device_data, device_id=None):
        try:
            data = dict(device_data)
            now = datetime.now(timezone.utc)
            data['created_at'] = now
            data['updated_at'] = now
            collection = self.db.collection('devices')
            document = collection.document(device_id) if device_id else collection.document()
            document.set(data)
            return document.id
        except Exception as error:
            raise RuntimeError(f'Error creating device: {error}') from error

    def get_device_by_id(self, device_id):
        try:
            return self._device_data(self.db.collection('devices').document(device_id).get())
        except Exception as error:
            raise RuntimeError(f'Error fetching device: {error}') from error

    def update_device(self, device_id, device_data):
        try:
            data = dict(device_data)
            data['updated_at'] = datetime.now(timezone.utc)
            created_at = data.get('created_at')
            if isinstance(created_at, (int, float)) and not isinstance(created_at, bool):
                data['created_at'] = datetime.fromtimestamp(created_at / 1000, timezone.utc)
            self.db.collection('devices').document(device_id).update(data)
        except Exception as error:
            raise RuntimeError(f'Error updating device: {error}') from error

    def update_battery(self, device_id, level):
        """Guarda el nivel y consume los umbrales de aviso de forma atómica.

        Cada umbral se rearma únicamente por encima de su valor + 2.
        Si se cruzan varios juntos, se devuelve solo el más crítico.
        """
        document = self.db.collection('devices').document(device_id)

        @firestore.transactional
        def update(transaction):
            snapshot = document.get(transaction=transaction)
            if not snapshot.exists:
                raise NotFound(f'Device {device_id} does not exist')
            device = snapshot.to_dict()
            notified = device.get('battery_notified_thresholds') or {}
            next_notified = {}
            crossed = []
            for threshold in LOW_BATTERY_THRESHOLDS:
                key = str(threshold)
                was_notified = notified.get(key, False)
                if level > threshold + 2:
                    was_notified = False
                if level <= threshold and not was_notified:
                    crossed.append(threshold)
                    was_notified = True
                next_notified[key] = was_notified
            transaction.update(document, {
                'battery': level,
                'battery_notified_thresholds': next_notified,
                'updated_at': firestore.SERVER_TIMESTAMP,
            })
            return min(crossed) if crossed else None

        return update(self.db.transaction())

    def delete_device(self, device_id):
        try:
            # Elimina solo el documento, sin borrar sus subcolecciones.
            self.db.collection('devices').document(device_id).delete()
        except Exception as error:
            raise RuntimeError(f'Error deleting device: {error}') from error

    def get_devices_by_owner(self, owner_id):
        try:
            return self._query_devices('owner_id', owner_id)
        except Exception as error:
            raise RuntimeError(f'Error querying devices: {error}') from error

    def get_devices_by_home(self, home_id):
        try:
            return self._query_devices('home_id', home_id)
        except Exception as error:
            raise RuntimeError(f'Error querying devices by home: {error}') from error

    def get_device_location(self, device_id):
        try:
            document = self.db.collection('devices').document(device_id).get()
            if not document.exists:
                return None
            return document.to_dict().get('coords')
        except Exception as error:
            raise RuntimeError(f'Error fetching device location: {error}') from error


    #---------------------------------------
    # Registros de caídas
    #---------------------------------------
    def add_fall_register(self, device_id, body, fall_detected):
        """Guarda una evaluación del detector en un documento con ID automático."""
        records = self.db.collection("devices").document(device_id).collection("fall_registers")
        records.document().create({"body": body, "fall_detected": fall_detected})


    #---------------------------------------
    # Token de notificaciones
    #---------------------------------------
    def _update_notifications_token(self, device_id, value):
        try:
            self.db.collection('devices').document(device_id).update({'notifications_token': value})
        except NotFound:
            return False
        except Exception as error:
            raise RuntimeError(f'Error updating device notifications token: {error}') from error
        return True

    def get_notifications_token(self, device_id):
        try:
            document = self.db.collection('devices').document(device_id).get()
            return document.to_dict().get('notifications_token') if document.exists else None
        except Exception as error:
            raise RuntimeError(f'Error fetching notifications token: {error}') from error

    def set_notifications_token(self, device_id, token):
        return self._update_notifications_token(device_id, token)

    def delete_notifications_token(self, device_id):
        return self._update_notifications_token(device_id, firestore.DELETE_FIELD)
