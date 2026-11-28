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
        """Simula el documento almacenado en devices/<id>/stats/summary."""
        # TODO Mock provisorio hasta que se cargue el resumen en Firestore.
        now = datetime.now(timezone.utc)
        updated_at = now.isoformat(timespec="seconds").replace("+00:00", "Z")
        weekly_steps = {
            "monday": 4200,
            "tuesday": 3850,
            "wednesday": 5100,
            "thursday": 4600,
            "friday": 3250,
            "saturday": 1800,
            "sunday": 3000,
        }
        weekly_steps[tuple(weekly_steps)[now.weekday()]] = 1800
        return {
            "today_steps": 1800,
            "update_steps": updated_at,
            "weekly_steps": weekly_steps,
            "falls_current_month": 1,
            "updated_falls": updated_at,
            "falls_previous_month": 2,
            "panic_current_month": 0,
            "updated_panic": updated_at,
            "panic_previous_month": 1,
        }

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
