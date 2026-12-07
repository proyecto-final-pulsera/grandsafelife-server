"""Reglas de validación y endpoints HTTP de dispositivos."""

from typing import Literal

from flask import Blueprint
from firebase_admin import auth
from google.cloud import firestore
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from ..authentication.authentication import Authentication
from .api_op_codes import (
    API_OP_DEVICE_LINK_LOST,
    API_OP_FORBIDDEN,
    API_OP_OK,
    API_OP_PROCESS_FAILED,
    API_OP_UNAUTHORIZED,
    build_api_response,
)
from .http_endpoints_users import NotificationsTokenInput
from .http_validation import validate_request


#==========================
#Reglas de validación
#==========================


class DeviceNameInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, pattern=r"\S")


class DeviceLocationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    long: float = Field(ge=-180, le=180, allow_inf_nan=False)


class DeviceLocationUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    coords: DeviceLocationInput | None


class DeviceCreateInput(BaseModel):
    """Separa el ID del documento de los campos que se guardarán en él."""

    model_config = ConfigDict(extra="forbid")
    device_id: str | None = Field(default=None, min_length=1)
    data: dict[str, JsonValue]


class WristbandInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=1, pattern=r"\S")


class WristbandBatteryInput(WristbandInput):
    level: int = Field(strict=True, ge=0, le=100)


class WristbandBleStatusInput(WristbandInput):
    connected: bool = Field(strict=True)


class WristbandStateInput(WristbandInput):
    state: Literal["WORN", "NOT_WORN"]

#==========================
#Validez de vinculacion
#==========================

def validate_wristband_link(device, current_uid, homes):
    """Devuelve el hogar autorizado o el error del vínculo."""
    home_id = (device or {}).get("home_id")
    if not device or device.get("owner_id") != current_uid or not home_id:
        return None, (build_api_response(API_OP_DEVICE_LINK_LOST), 403)

    home = homes.get_home_by_id(home_id)
    if home is None:
        return None, (build_api_response(API_OP_DEVICE_LINK_LOST), 403)

    member = (home.get("members") or {}).get(current_uid) or {}
    if member.get("role") != "admin":
        return None, (build_api_response(API_OP_FORBIDDEN), 403)
    return home, None


def authorize_wristband(authentication, authorization, device_id, devices, homes):
    try:
        current_uid = authentication.get_current_user_uid(authorization)
    except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
        return build_api_response(API_OP_UNAUTHORIZED), 401

    device = devices.get_device_by_id(device_id)
    _, error = validate_wristband_link(device, current_uid, homes)
    return error


#==========================
#Endpoints
#==========================

class DevicesEndpoints:
    """Agrupa las rutas de dispositivos e inyecta su procesador HTTP."""

    def __init__(self, repository, homes_repository, users_repository=None, notifier_mng=None):
        self.repository = repository
        self.homes = homes_repository
        self.users = users_repository
        self.notifier_mng = notifier_mng
        self.last_wristband_data = {}
        self.authentication = Authentication()
        self.blueprint = Blueprint("devices", __name__, url_prefix="/grandsafelife/api/v1",)
        self._register_routes()

    #==========================
    # Helpers notificaciones
    #==========================

    def _get_secondary_notification_tokens(self, home_id, config_key):
        """Retorna tokens únicos de miembros que tienen habilitado este aviso."""
        home = self.homes.get_home_by_id(home_id) if home_id else None
        members = (home or {}).get("members") or {}
        tokens = []
        for user_id in members:
            user = self.users.get_user_by_id(user_id)
            if not user:
                continue
            config = user.get("secondary_notifications_config") or {}
            if config.get(config_key, True) is False:
                continue
            token = user.get("notifications_token")
            if token:
                tokens.append(token)
        return list(dict.fromkeys(tokens))

    def _process_secondary_notification(self, device_id, operation, *, threshold=None):
        """Envía el aviso secundario a los miembros del hogar real del dispositivo."""
        if self.notifier_mng is None or self.users is None:
            return
        device = self.repository.get_device_by_id(device_id)
        home_id = device.get("home_id") if device else None
        config_key = {"battery": "battery", "ble_status": "ble", "state": "worn"}[operation]
        tokens = self._get_secondary_notification_tokens(home_id, config_key)
        if tokens:
            send_notification = {
                "battery": self.notifier_mng.send_low_battery_notification,
                "ble_status": self.notifier_mng.send_ble_disconnected_notification,
                "state": self.notifier_mng.send_wristband_removed_notification,
            }[operation]
            send_notification(
                tokens, home_id, device_id, device.get("name") or device_id,
                **({"threshold": threshold} if operation == "battery" else {}),
            )
    #==========================
    # Helper permisos
    #==========================
    def _is_home_admin(self, home_id, current_uid):
        if not isinstance(home_id, str) or not home_id.strip():
            return False
        home = self.homes.get_home_by_id(home_id)
        member = ((home or {}).get("members") or {}).get(current_uid)
        return isinstance(member, dict) and member.get("role") == "admin"

    #==========================
    # Helper de datos parciales
    #==========================

    def _receive_wristband_data(self, model, operation):
        authorization, body, _ = validate_request(body_model=model)
        error = authorize_wristband(
            self.authentication, authorization, body.device_id, self.repository, self.homes,
        )
        if error is not None:
            return error
        if operation == "battery":
            threshold = self.repository.update_battery(body.device_id, body.level)
            if threshold is not None:
                self._process_secondary_notification(body.device_id, operation, threshold=threshold)
        elif operation == "app_keep_alive":
            self.repository.update_device(body.device_id, {
                "app_keep_alive": firestore.SERVER_TIMESTAMP,
            })
        elif operation == "ble_status":
            self.repository.update_device(body.device_id, {"ble_connected": body.connected})
            if not body.connected:
                self._process_secondary_notification(body.device_id, operation)
        elif operation == "state":
            self.repository.update_device(body.device_id, {"is_worn": body.state == "WORN"})
            if body.state == "NOT_WORN":
                self._process_secondary_notification(body.device_id, operation)
        data = body.model_dump()
        self.last_wristband_data[operation] = data
        print(f"[WRISTBAND {operation}] {data}", flush=True)
        return build_api_response(API_OP_OK)
    
    #==========================
    # Endpointss
    #==========================
    def _register_routes(self):
        """Registra las operaciones HTTP disponibles para dispositivos."""

        #==========================
        # Keep Alive
        #==========================
        @self.blueprint.post("/wristband-app-keep-alive")
        def keep_alive_wristband_app():
            return self._receive_wristband_data(WristbandInput, "app_keep_alive")

        #==========================
        # Estado pulsera
        #==========================

        @self.blueprint.post("/wristband-ble-status")
        def set_ble_status():
            return self._receive_wristband_data(WristbandBleStatusInput, "ble_status")

        @self.blueprint.post("/wristband-battery")
        def wristband_battery():
            return self._receive_wristband_data(WristbandBatteryInput, "battery")

        @self.blueprint.post("/wristband-state")
        def wristband_state():
            return self._receive_wristband_data(WristbandStateInput, "state")

        #==========================
        # Info pulsera CRUD
        #==========================

        #--------------------------
        #Create 
        #-------------------------

        @self.blueprint.post("/devices")
        def create_device():
            authorization, body, _ = validate_request(body_model=DeviceCreateInput)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            if not self._is_home_admin(body.data.get("home_id"), current_uid):
                return build_api_response(API_OP_FORBIDDEN), 403

            existing = None
            if body.device_id is not None:
                existing = self.repository.get_device_by_id(body.device_id)
                if existing is not None and not self._is_home_admin(existing.get("home_id"), current_uid):
                    return build_api_response(API_OP_FORBIDDEN), 403

            data = body.data
            if data.get("type") == "pulsera" and data.get("battery") is None:
                previous_battery = (existing or {}).get("battery")
                data = {**data, "battery": 100 if previous_battery is None else previous_battery}

            device_id = self.repository.create_device(data, body.device_id)
            return build_api_response(API_OP_OK, device_id)

        #--------------------------
        #Update
        #-------------------------

        @self.blueprint.patch("/devices/<device_id>/name")
        def update_device_name(device_id):
            authorization, body, _ = validate_request(body_model=DeviceNameInput)
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            device = self.repository.get_device_by_id(device_id)
            if device is None or not self._is_home_admin(device.get("home_id"), current_uid):
                return build_api_response(API_OP_FORBIDDEN), 403

            self.repository.update_device(device_id, {"name": body.name})
            return build_api_response(API_OP_OK)

        #--------------------------
        #Delete
        #-------------------------

        @self.blueprint.delete("/devices/<device_id>")
        def delete_device(device_id):
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            device = self.repository.get_device_by_id(device_id)
            if device is None or not self._is_home_admin(device.get("home_id"), current_uid):
                return build_api_response(API_OP_FORBIDDEN), 403

            self.repository.delete_device(device_id)
            return build_api_response(API_OP_OK)

        #--------------------------
        #Read
        #-------------------------

        @self.blueprint.get("/devices/<device_id>")
        def get_device_by_id(device_id):
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            device = self.repository.get_device_by_id(device_id)
            return build_api_response(API_OP_OK, device)

        @self.blueprint.get("/users/<owner_id>/devices")
        def get_devices_by_owner(owner_id):
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            devices = self.repository.get_devices_by_owner(owner_id,)
            return build_api_response(API_OP_OK, devices)

        @self.blueprint.get("/homes/<home_id>/devices")
        def get_devices_by_home(home_id):
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            devices = self.repository.get_devices_by_home(home_id,)
            return build_api_response(API_OP_OK, devices)

        #==========================
        # Token de notificaciones
        #==========================

        def _authorize_notifications_token(authorization, device_id):
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            device = self.repository.get_device_by_id(device_id)
            _, error = validate_wristband_link(device, current_uid, self.homes)
            return error

        @self.blueprint.post("/devices/<device_id>/notifications_token")
        def set_notifications_token(device_id):
            authorization, body, _ = validate_request(body_model=NotificationsTokenInput)
            error = _authorize_notifications_token(authorization, device_id)
            if error is not None:
                return error

            if not self.repository.set_notifications_token(device_id, body.token):
                return build_api_response(API_OP_PROCESS_FAILED), 404
            return build_api_response(API_OP_OK)

        @self.blueprint.delete("/devices/<device_id>/notifications_token")
        def delete_notifications_token(device_id):
            authorization, _, _ = validate_request()
            error = _authorize_notifications_token(authorization, device_id)
            if error is not None:
                return error

            if not self.repository.delete_notifications_token(device_id):
                return build_api_response(API_OP_PROCESS_FAILED), 404
            return build_api_response(API_OP_OK)

        #==========================
        # Ubicacion
        #==========================

        @self.blueprint.patch("/devices/<device_id>/location")
        def update_device_location(device_id):
            authorization, body, _ = validate_request(body_model=DeviceLocationUpdateInput)
            error = authorize_wristband(
                self.authentication, authorization, device_id, self.repository, self.homes,
            )
            if error is not None:
                return error

            coords = body.coords.model_dump() if body.coords is not None else {"lat": None, "long": None}
            self.repository.update_device(device_id, {"coords": coords})
            return build_api_response(API_OP_OK)

        @self.blueprint.get("/devices/<device_id>/location")
        def get_device_location(device_id):
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            device = self.repository.get_device_by_id(device_id)
            home_id = device.get("home_id") if device else None
            home = self.homes.get_home_by_id(home_id) if home_id else None
            if not home or current_uid not in (home.get("members") or {}):
                return build_api_response(API_OP_FORBIDDEN), 403

            location = self.repository.get_device_location(device_id)
            return build_api_response(API_OP_OK, location)
