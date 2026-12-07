"""Envío de alertas mediante Firebase Cloud Messaging."""
from firebase_admin import messaging

NOTIFICATION_DELETE = 0
NOTIFICATION_UPDATE = 1
NOTIFICATION_ADD = 2


class Notifications:

    #---------------------------------------
    # Notificaciones hacia monitores
    #---------------------------------------

    def _send_notification(self, tokens, home_id, device_uid, name, coords, *, event_type, title, body):
        for token in tokens:
            # La prioridad alta agiliza la entrega incluso en reposo.
            # El título y el cuerpo viajan en data para que Android cree el aviso.
            # Así la app puede adjuntar el intent de pantalla completa.
            messaging.send(messaging.Message(
                token=token,
                android=messaging.AndroidConfig(priority="high"),
                data={
                    "home_id": home_id,
                    "type": event_type,
                    "deviceUID": device_uid,
                    "name": name,
                    "lat": str(coords["lat"]),
                    "long": str(coords["long"]),
                    "alert_title": title,
                    "alert_body": body,
                },
            ))

    # TODO: Manejar fallos de envío sin propagar una excepción no controlada.
    # Evaluar reintentos cada 15 minutos, persistiendo los envíos pendientes
    # durante un máximo de 24 horas. Distinguir errores transitorios de tokens
    # no registrados (UnregisteredError/NotRegistered) para definir su limpieza.
    def send_fall_notification(self, tokens, home_id, device_uid, name, coords):
        self._send_notification(
            tokens, home_id, device_uid, name, coords,
            event_type="fall_detected", title="Caída detectada",
            body=f"Se detectó una caída: {name}.",
        )

    def send_panic_notification(self, tokens, home_id, device_uid, name, coords):
        self._send_notification(
            tokens, home_id, device_uid, name, coords,
            event_type="panic", title="Botón de pánico",
            body=f"{name} necesita ayuda.",
        )

    #---------------------------------------
    # Notificaciones secundarias hacia monitores
    #---------------------------------------

    def _send_secondary_notification(self, tokens, home_id, device_uid, name, *, event_type, title, body):
        for token in tokens:
            messaging.send(messaging.Message(
                token=token,
                notification=messaging.Notification(
                    title=title,
                    body=body,
                ),
                android=messaging.AndroidConfig(priority="normal"),
                data={
                    "type": event_type,
                    "home_id": home_id,
                    "deviceUID": device_uid,
                    "name": name,
                },
            ))

    def send_low_battery_notification(self, tokens, home_id, device_uid, name, *, threshold=30):
        self._send_secondary_notification(
            tokens, home_id, device_uid, name,
            event_type="low_battery", title=f"Batería {name} baja",
            body=f"La batería de {name} está al {threshold}% o menos. Recargá la pulsera.",
        )

    def send_ble_disconnected_notification(self, tokens, home_id, device_uid, name):
        self._send_secondary_notification(
            tokens, home_id, device_uid, name,
            event_type="ble_disconnected", title=f"BLE desconectado: {name}",
            body=f"La pulsera {name} perdió la conexión Bluetooth con el teléfono.",
        )

    def send_wristband_removed_notification(self, tokens, home_id, device_uid, name):
        self._send_secondary_notification(
            tokens, home_id, device_uid, name,
            event_type="wristband_removed", title=f"Pulsera quitada: {name}",
            body=f"Se detectó que la pulsera {name} fue quitada.",
        )

    #---------------------------------------
    # Notificaciones hacia wristband
    #---------------------------------------

    def send_alarm_notification(self, token: str, action: int, name: str) -> str:
        bodies = {
            NOTIFICATION_DELETE: "Se eliminó la alarma",
            NOTIFICATION_ADD: "Se agregó el recordatorio",
            NOTIFICATION_UPDATE: "Se modificó el recordatorio",
        }
        if action not in bodies:
            raise ValueError(f"Unknown alarm notification action: {action}")

        return messaging.send(messaging.Message(
            token=token,
            notification=messaging.Notification(
                title="Recordatorios",
                body=f"{bodies[action]} {name}",
            ),
            android=messaging.AndroidConfig(priority="normal"),
            data={
                "type": "alarm_changed",
                "action": str(action),
                "name": name,
            },
        ))
