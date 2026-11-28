"""Consultas de métricas de dispositivos mediante Cloud Firestore."""
from datetime import datetime, timezone
from ..database import get_firestore_client


class DevicesStatsRepository:
    def __init__(self, db=None):
        self._db = db

    @property
    def db(self):
        if self._db is None:
            self._db = get_firestore_client()
        return self._db

    def get_stats_summary(self, device_id):
        """Lee el resumen del monitor desde devices/<id>/stats/summary."""
        try:
            document = (self.db.collection('devices').document(device_id)
                        .collection('stats').document('summary').get())
            return self._metrics_data(document)
        except Exception as error:
            raise RuntimeError(f'Error fetching device stats summary: {error}') from error

    def update_stats_summary(self, device_id, stats_data, *, metric):
        """Guarda datos y la fecha UTC de recepción de la métrica indicada."""
        timestamp_fields = {
            'falls': 'last_fall_at',
            'steps': 'last_steps_at',
            'panic': 'last_panic_at',
        }
        if metric not in timestamp_fields:
            raise ValueError('La métrica debe ser falls, steps o panic')
        try:
            data = dict(stats_data)
            # El sedentarismo se calculará a partir de las métricas.
            data.pop('sedentarism_level', None)
            now = datetime.now(timezone.utc)
            data['updated_at'] = now
            data[timestamp_fields[metric]] = now
            (self.db.collection('devices').document(device_id)
             .collection('stats').document('summary').set(data, merge=True))
        except Exception as error:
            raise RuntimeError(f'Error updating device stats summary: {error}') from error

    @staticmethod
    def _metrics_data(document):
        if not document.exists:
            return {}
        data = document.to_dict()
        data['id'] = document.id
        # Conserva las fechas guardadas; una consulta no las actualiza.
        for field in ('updated_at', 'last_fall_at', 'last_steps_at', 'last_panic_at'):
            if isinstance(data.get(field), datetime):
                data[field] = data[field].astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')
        return data
