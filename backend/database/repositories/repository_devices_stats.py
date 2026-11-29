"""Consultas de métricas de dispositivos mediante Cloud Firestore."""
from google.cloud import firestore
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
        """Lee el campo stats del documento del dispositivo."""
        try:
            device = self.db.collection("devices").document(device_id).get()
            return (device.to_dict() or {}).get("stats", {})
        except Exception as error:
            raise RuntimeError(f'Error fetching device stats summary: {error}') from error

    def update_stats_summary(self, device_id, build_updates):
        """Lee el resumen y guarda los campos modificados y su historial atómicamente."""
        device = self.db.collection("devices").document(device_id)
        history_collection = device.collection("stats")

        @firestore.transactional
        def update(transaction):
            current = device.get(transaction=transaction).to_dict() or {}
            fields, history = build_updates(current.get("stats", {}))
            transaction.set(device, {"stats": fields}, merge=True)
            for period, values in history.items():
                transaction.set(history_collection.document(period), values, merge=True)

        update(self.db.transaction())
