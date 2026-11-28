"""Reglas de validación y endpoints HTTP de métricas de dispositivos."""

from datetime import datetime, timedelta, timezone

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
#Procesamiento retorno de métricas
#==========================

def process_sedentary_lifestyle(weekly_steps):
    """Clasifica el promedio de los siete valores de la cola circular."""
    thresholds = (
        (2000, "Very sedentary"),
        (3000, "Sedentary"),
        (6000, "Moderate"),
        (7000, "Active"),
        (8000, "Very active"),
    )
    average = sum(weekly_steps.values()) / len(weekly_steps)
    for threshold, level in thresholds:
        if average <= threshold:
            return level
    return thresholds[-1][1]


def process_metrics(stats, *, now=None):
    """Convierte el resumen almacenado al formato de la app."""
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(timezone.utc).date()
    week_start = today - timedelta(days=today.weekday())
    updated_steps, updated_falls, updated_panic = (
        datetime.fromisoformat(stats[field]).astimezone(timezone.utc)
        for field in ("update_steps", "updated_falls", "updated_panic")
    )
    steps_date = updated_steps.date()
    weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    stored_steps = stats["weekly_steps"]

    # Cada posición representa la última ocurrencia del día al actualizar la cola.
    weekly_steps = {}
    for index, day in enumerate(weekdays):
        stored_date = steps_date - timedelta(days=(steps_date.weekday() - index) % 7)
        if week_start <= stored_date <= today:
            weekly_steps[day] = stored_steps[day]

    return {
        "today_steps": stats["today_steps"] if steps_date == today else 0,
        "weekly_steps": weekly_steps,
        "falls_current_month": stats["falls_current_month"],
        "falls_previous_month": stats["falls_previous_month"],
        "sedentarism_level": process_sedentary_lifestyle(stored_steps),
        "panic_current_month": stats["panic_current_month"],
        "panic_previous_month": stats["panic_previous_month"],
        "updated_at": max(updated_steps, updated_falls, updated_panic).isoformat().replace("+00:00", "Z"),
    }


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

            stats = self.repository.get_stats_summary(device_id)
            return build_api_response(API_OP_OK, process_metrics(stats))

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
