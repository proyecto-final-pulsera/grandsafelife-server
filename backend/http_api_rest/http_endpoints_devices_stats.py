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
#Helpers compartidos
#==========================

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def metric_timestamp(stats, field):
    value = stats.get(field)
    return datetime.fromisoformat(value).astimezone(timezone.utc) if value else None


def format_timestamp(value):
    return value.isoformat().replace("+00:00", "Z")


def monthly_counts(stats, metric, updated, now):
    current = stats.get(f"{metric}_current_month", 0)
    previous = stats.get(f"{metric}_previous_month", 0)
    if updated is None:
        return 0, 0
    elapsed = (now.year - updated.year) * 12 + now.month - updated.month
    if elapsed <= 0:
        return current, previous
    return 0, current if elapsed == 1 else 0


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
    updated_steps = metric_timestamp(stats, "update_steps")
    updated_falls = metric_timestamp(stats, "updated_falls")
    updated_panic = metric_timestamp(stats, "updated_panic")
    dates = [updated for updated in (updated_steps, updated_falls, updated_panic) if updated]
    steps_date = updated_steps.date() if updated_steps else None
    stored_steps = stats.get("weekly_steps", {})
    falls_current, falls_previous = monthly_counts(stats, "falls", updated_falls, now)
    panic_current, panic_previous = monthly_counts(stats, "panic", updated_panic, now)

    # Cada posición representa la última ocurrencia del día al actualizar la cola.
    weekly_steps = {}
    if steps_date:
        for index, day in enumerate(WEEKDAYS):
            stored_date = steps_date - timedelta(days=(steps_date.weekday() - index) % 7)
            if week_start <= stored_date <= today and day in stored_steps:
                weekly_steps[day] = stored_steps[day]

    return {
        "today_steps": stats.get("today_steps", 0) if steps_date == today else 0,
        "weekly_steps": weekly_steps,
        "falls_current_month": falls_current,
        "falls_previous_month": falls_previous,
        "sedentarism_level": process_sedentary_lifestyle(stored_steps) if stored_steps else "No data",
        "panic_current_month": panic_current,
        "panic_previous_month": panic_previous,
        "updated_at": format_timestamp(max(dates)) if dates else None,
    }


#==========================
#Procesamiento carga de métricas
#==========================

def monthly_event_updates(stats, metric, timestamp_field, now):
    updated = metric_timestamp(stats, timestamp_field)
    current, previous = monthly_counts(stats, metric, updated, now)
    fields = {
        f"{metric}_current_month": current + 1,
        timestamp_field: format_timestamp(now),
    }
    history = {}
    previous_field = f"{metric}_previous_month"
    if stats.get(previous_field) != previous:
        fields[previous_field] = previous
    if updated and (updated.year, updated.month) != (now.year, now.month):
        history[updated.strftime("%Y-%m")] = {metric: stats[f"{metric}_current_month"]}
    return fields, history


#==========================
#Endpoints
#==========================

class DevicesStatsEndpoints:
    """Agrupa las rutas de métricas e inyecta su procesador HTTP."""

    def __init__(self, repository, devices_repository, homes_repository):
        self.repository = repository
        self.devices = devices_repository
        self.homes = homes_repository
        self.authentication = Authentication()
        self.blueprint = Blueprint("devices_stats", __name__, url_prefix="/grandsafelife/api/v1")
        self._register_routes()

    def _register_routes(self):
        self._register_read_routes()
        self._register_write_routes()

    # Endpoint de lectura
    def _register_read_routes(self):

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

    # Endpoint de carga y su procesamiento
    def load_steps_stats(self, device_id, steps):
        def build_updates(stats):
            now = datetime.now(timezone.utc)
            today = now.date()
            updated = metric_timestamp(stats, "update_steps")
            history = {}
            weekly_steps = {}
            total = steps
            if updated is None:
                weekly_steps = dict.fromkeys(WEEKDAYS, 0)
            elif updated.date() == today:
                total += stats["today_steps"]
            else:
                previous_day = updated.date()
                history[previous_day.isoformat()] = {"steps": stats["today_steps"]}
                # Limpia los días saltados al avanzar la cola circular.
                for days_ago in range(1, min((today - previous_day).days, 7)):
                    skipped_day = today - timedelta(days=days_ago)
                    weekly_steps[WEEKDAYS[skipped_day.weekday()]] = 0

            weekly_steps[WEEKDAYS[today.weekday()]] = total
            return {
                "today_steps": total,
                "update_steps": format_timestamp(now),
                "weekly_steps": weekly_steps,
            }, history

        self.repository.update_stats_summary(device_id, build_updates)

    def _register_write_routes(self):
        @self.blueprint.post("/wristband-add-daily-steps")
        def wristband_add_daily_steps():
            authorization, body, _ = validate_request(body_model=WristbandStepsInput)
            error = authorize_wristband(
                self.authentication, authorization, body.device_id, self.devices, self.homes,
            )
            if error is not None:
                return error
            self.load_steps_stats(body.device_id, body.steps)
            return build_api_response(API_OP_OK)
