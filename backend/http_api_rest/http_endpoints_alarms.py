"""Reglas de validación y endpoints HTTP de alarmas de dispositivos."""

from flask import Blueprint, current_app
from firebase_admin import auth, exceptions
from pydantic import BaseModel, ConfigDict, Field, RootModel

from ..authentication.authentication import Authentication
from ..notifications import NOTIFICATION_ADD, NOTIFICATION_DELETE, NOTIFICATION_UPDATE
from .api_op_codes import API_OP_OK, API_OP_UNAUTHORIZED, build_api_response
from .http_validation import validate_request


#==========================
#Reglas de validación
#==========================

class AlarmInput(BaseModel):
    """Campos de una alarma enviados por la aplicación; fechas en milisegundos Unix."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    time_in_minutes: int = Field(ge=0, le=1439)
    days: int
    is_active: bool
    state: str = "none"
    created_at: int | None = None
    updated_at: int | None = None


class AlarmMapInput(RootModel[dict[str, AlarmInput]]):
    """Representación completa de alarmas indexadas por su ID."""


#==========================
#Endpoints
#==========================

class AlarmsEndpoints:
    """Agrupa las rutas de alarmas e inyecta su procesador HTTP."""

    def __init__(self, repository, devices_repository, notifier_mng=None):
        self.repository = repository
        self._devices = devices_repository
        self._notifier = notifier_mng
        self.authentication = Authentication()
        self.blueprint = Blueprint("alarms", __name__, url_prefix="/grandsafelife/api/v1/devices/<device_id>/alarms",)
        self._register_routes()

    def _notify_alarm_changes(self, device_id, previous, current):
        if self._notifier is None:
            return

        changes = [
            (NOTIFICATION_DELETE, alarm.get("name") or alarm_id)
            for alarm_id, alarm in previous.items()
            if alarm_id not in current
        ]
        fields = ("name", "time_in_minutes", "days", "is_active")
        for alarm_id, alarm in current.items():
            if alarm_id not in previous:
                changes.append((NOTIFICATION_ADD, alarm["name"]))
            elif any(previous[alarm_id].get(field) != alarm[field] for field in fields):
                changes.append((NOTIFICATION_UPDATE, alarm["name"]))

        if not changes:
            return

        try:
            token = self._devices.get_notifications_token(device_id)
        except RuntimeError:
            current_app.logger.exception("Could not read the alarm notification token for %s", device_id)
            return
        if not token:
            return

        for action, name in changes:
            try:
                self._notifier.send_alarm_notification(token, action, name)
            except (exceptions.FirebaseError, ValueError):
                current_app.logger.exception("Could not send alarm action %s for %s", action, device_id)

    def _register_routes(self):
        """Registra las operaciones HTTP disponibles para alarmas."""

        @self.blueprint.get("")
        def get_alarms_by_device_id(device_id):
            # Validación de formato.
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)


            # Procesamiento del request con los datos listos para ejecutar la acción.
            alarms = self.repository.get_alarms_by_device_id(device_id)
            return build_api_response(API_OP_OK, alarms)

        @self.blueprint.put("")
        def set_alarms_by_device_id(device_id):
            # Validación de formato.
            authorization, body, _ = validate_request(body_model=AlarmMapInput)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)


            alarms = body.model_dump(exclude_unset=True)
            previous = self.repository.set_alarms_by_device_id(device_id, alarms)
            self._notify_alarm_changes(device_id, previous, alarms)

            return build_api_response(API_OP_OK)
