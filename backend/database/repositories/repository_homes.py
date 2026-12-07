"""Repositorio de hogares autenticados mediante Cloud Firestore."""
from datetime import datetime, timezone
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from google.cloud.firestore_v1.field_path import FieldPath
from ..database import get_firestore_client


class HomesRepository:
    def __init__(self, db=None):
        self._db = db

    @property
    def db(self):
        if self._db is None:
            self._db = get_firestore_client()
        return self._db

    def get_home_by_id(self, home_id):
        try:
            document = self.db.collection('homes').document(home_id).get()
            if not document.exists:
                return None
            data = document.to_dict()
            data['id'] = document.id
            # El contrato HTTP expresa las fechas en milisegundos Unix.
            for field in ('created_at', 'updated_at'):
                if isinstance(data.get(field), datetime):
                    data[field] = int(data[field].timestamp() * 1000)
            return data
        except Exception as error:
            raise RuntimeError(f'Error fetching home: {error}') from error

    def create_home(self, home_data, home_id=None):
        try:
            data = dict(home_data)
            now = datetime.now(timezone.utc)
            data['created_at'] = now
            data['updated_at'] = now
            collection = self.db.collection('homes')
            document = collection.document(home_id) if home_id else collection.document()
            document.set(data)
            return document.id
        except Exception as error:
            raise RuntimeError(f'Error creating home: {error}') from error

    def update_home(self, home_id, home_data):
        try:
            data = dict(home_data)
            data['updated_at'] = datetime.now(timezone.utc)
            created_at = data.get('created_at')
            if isinstance(created_at, (int, float)) and not isinstance(created_at, bool):
                data['created_at'] = datetime.fromtimestamp(created_at / 1000, timezone.utc)
            self.db.collection('homes').document(home_id).update(data)
        except Exception as error:
            raise RuntimeError(f'Error updating home: {error}') from error

    def accept_invitation(self, home_id, user_id):
        home_ref = self.db.collection('homes').document(home_id)
        user_ref = self.db.collection('users').document(user_id)
        batch = self.db.batch()
        batch.update(home_ref, {
            FieldPath('members', user_id, 'role').to_api_repr(): 'observer',
            'updated_at': firestore.SERVER_TIMESTAMP,
        })
        batch.update(user_ref, {
            FieldPath('homes', home_id, 'role').to_api_repr(): 'observer',
        })
        batch.commit()

    def remove_member(self, home_id, user_id):
        home_ref = self.db.collection('homes').document(home_id)
        user_ref = self.db.collection('users').document(user_id)
        batch = self.db.batch()
        batch.update(home_ref, {
            FieldPath('members', user_id).to_api_repr(): firestore.DELETE_FIELD,
            'updated_at': firestore.SERVER_TIMESTAMP,
        })
        if user_ref.get().exists:
            batch.update(user_ref, {
                FieldPath('homes', home_id).to_api_repr(): firestore.DELETE_FIELD,
            })
        batch.commit()

    def delete_home(self, home_id):
        try:
            home_ref = self.db.collection('homes').document(home_id)
            home = home_ref.get()
            members = (home.to_dict() or {}).get('members') or {}
            batch = self.db.batch()
            home_field = FieldPath('homes', home_id).to_api_repr()

            # Quitar solo este hogar, sin reemplazar los demás del usuario.
            for user_id in members:
                user_ref = self.db.collection('users').document(user_id)
                if user_ref.get().exists:
                    batch.update(user_ref, {home_field: firestore.DELETE_FIELD})

            devices = self.db.collection('devices').where(
                filter=FieldFilter('home_id', '==', home_id),
            ).get()
            for device in devices:
                if (device.to_dict() or {}).get('type') == 'pulsera':
                    batch.delete(device.reference)
                else:
                    batch.update(device.reference, {
                        'home_id': firestore.DELETE_FIELD,
                        'updated_at': firestore.SERVER_TIMESTAMP,
                    })

            # El documento contiene el mapa de miembros del hogar.
            batch.delete(home_ref)
            batch.commit()
        except Exception as error:
            raise RuntimeError(f'Error deleting home: {error}') from error
