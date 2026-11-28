"""Reglas de validación y endpoints HTTP de métricas de dispositivos."""

from flask import Blueprint
from firebase_admin import auth
from pydantic import Field

from ..authentication.authentication import Authentication
from .api_op_codes import API_OP_OK, API_OP_UNAUTHORIZED, API_OP_FORBIDDEN, build_api_response
from .http_validation import validate_request
from .http_endpoints_devices import WristbandInput, authorize_wristband


#==========================
#Reglas de validación
#==========================

class WristbandStepsInput(WristbandInput):
    steps: int = Field(strict=True, ge=0)


#==========================
#Endpoints
#==========================

class DevicesStatsEndpoints:
    """Agrupa las rutas de métricas e inyecta su procesador HTTP."""

    def __init__(self, repository, devices_repository, homes_repository):
        self.repository = repository
        self.devices = devices_repository
        self.homes = homes_repository
        self.last_wristband_steps = None
        self.authentication = Authentication()
        self.blueprint = Blueprint("devices_stats", __name__, url_prefix="/grandsafelife/api/v1")
        self._register_routes()

    def _register_routes(self):
        """Registra las consultas HTTP de métricas de dispositivos."""

        @self.blueprint.get("/devices/<device_id>/stats")
        def get_stats_summary(device_id):
            authorization, _, _ = validate_request()
            try:
                current_uid, _ = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            device = self.devices.get_device_by_id(device_id)
            home_id = (device or {}).get("home_id")
            home = self.homes.get_home_by_id(home_id) if home_id else None
            # Los monitores del hogar también pueden consultar; no exige ser dueño.
            if current_uid not in ((home or {}).get("members") or {}):
                return build_api_response(API_OP_FORBIDDEN), 403

            #TODO Mock provisorio
            stats = {
                "today_steps": 1800,
                "weekly_steps": {
                    "monday": 4200,
                    "tuesday": 3850,
                    "wednesday": 5100,
                    "thursday": 4600,
                    "friday": 3250,
                    "saturday": 1800,
                    "sunday": 0,
                },
                "falls_current_month": 1,
                "falls_previous_month": 2,
                "sedentarism_level": "Moderate",
                "panic_current_month": 0,
                "panic_previous_month": 1,
                "updated_at": "2026-11-28T15:00:00Z",
            }
            return build_api_response(API_OP_OK, stats)
            #            return build_api_response(API_OP_OK, self.repository.get_stats_summary(device_id))

        @self.blueprint.post("/wristband-add-daily-steps")
        def wristband_add_daily_steps():
            authorization, body, _ = validate_request(body_model=WristbandStepsInput)
            error = authorize_wristband(
                self.authentication, authorization, body.device_id, self.devices, self.homes,
            )
            if error is not None:
                return error
            data = body.model_dump()
            self.last_wristband_steps = data
            print(f"[WRISTBAND steps] {data}", flush=True)
            return build_api_response(API_OP_OK)
