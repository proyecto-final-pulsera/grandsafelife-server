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
        """Lee el documento de resumen tal como se guarda en Firestore."""
        try:
            document = (self.db.collection('devices').document(device_id).collection('stats').document('summary').get())
            return document.to_dict() if document.exists else {}
        except Exception as error:
            raise RuntimeError(f'Error fetching device stats summary: {error}') from error

    def update_stats_summary(self, device_id, build_updates):
        """Lee el resumen y guarda los campos modificados y su historial atómicamente."""
        stats = self.db.collection("devices").document(device_id).collection("stats")

        @firestore.transactional
        def update(transaction):
            summary = stats.document("summary")
            current = summary.get(transaction=transaction).to_dict() or {}
            fields, history = build_updates(current)
            transaction.set(summary, fields, merge=True)
            for period, values in history.items():
                transaction.set(stats.document(period), values, merge=True)

        update(self.db.transaction())
