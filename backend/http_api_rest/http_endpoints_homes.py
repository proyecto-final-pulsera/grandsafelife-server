"""Reglas de validación y endpoints HTTP de hogares."""

from flask import Blueprint
from firebase_admin import auth
from pydantic import BaseModel, ConfigDict, Field, JsonValue, RootModel

from ..authentication.authentication import Authentication
from .api_op_codes import API_OP_OK, API_OP_UNAUTHORIZED, API_OP_FORBIDDEN, build_api_response
from .http_validation import validate_request


#==========================
#Reglas de validación
#==========================

class HomeCreateInput(BaseModel):
    """Campos que la aplicación puede proporcionar al crear un hogar."""

    model_config = ConfigDict(extra="forbid")

    home_id: str | None = Field(default=None, min_length=1)
    data: dict[str, JsonValue]


class HomeUpdateInput(RootModel[dict[str, JsonValue]]):
    """Campos parciales del documento, incluidos nulos y rutas con puntos."""


#==========================
#Endpoints
#==========================

class HomesEndpoints:
    """Agrupa las rutas de hogares e inyecta su procesador HTTP."""

    def __init__(self, repository):
        self.repository = repository
        self.authentication = Authentication()
        self.blueprint = Blueprint(
            "homes", __name__, url_prefix="/grandsafelife/api/v1/homes",
        )
        self._register_routes()

    @staticmethod
    def _is_home_admin(home, current_uid):
        members = (home.get("members") or {}) if home else {}
        member = members.get(current_uid)
        return isinstance(member, dict) and member.get("role") == "admin"

    def _register_routes(self):
        """Registra las operaciones HTTP disponibles para hogares."""

        @self.blueprint.get("/<home_id>")
        def get_home_by_id(home_id):
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            home = self.repository.get_home_by_id(home_id)
            if not home or current_uid not in (home.get("members") or {}):
                return build_api_response(API_OP_FORBIDDEN), 403
            return build_api_response(API_OP_OK, home)

        @self.blueprint.post("")
        def create_home():
            authorization, body, _ = validate_request(body_model=HomeCreateInput)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            if body.home_id is not None:
                home = self.repository.get_home_by_id(body.home_id)
                if home is not None and not self._is_home_admin(home, current_uid):
                    return build_api_response(API_OP_FORBIDDEN), 403

            home_id = self.repository.create_home(body.data, body.home_id)
            return build_api_response(API_OP_OK, home_id)

        @self.blueprint.patch("/<home_id>")
        def update_home(home_id):
            authorization, body, _ = validate_request(body_model=HomeUpdateInput)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            if not self._is_home_admin(self.repository.get_home_by_id(home_id), current_uid):
                return build_api_response(API_OP_FORBIDDEN), 403

            self.repository.update_home(
                home_id, body.model_dump(exclude_unset=True),
            )
            return build_api_response(API_OP_OK)

        @self.blueprint.post("/<home_id>/invitation/accept")
        def accept_invitation(home_id):
            authorization, _, _ = validate_request()
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            home = self.repository.get_home_by_id(home_id)
            member = ((home or {}).get("members") or {}).get(current_uid)
            if not isinstance(member, dict) or member.get("role") not in ("pending", "observer"):
                return build_api_response(API_OP_FORBIDDEN), 403

            self.repository.accept_invitation(home_id, current_uid)
            return build_api_response(API_OP_OK)

        @self.blueprint.delete("/<home_id>/members/<user_id>")
        def remove_member(home_id, user_id):
            authorization, _, _ = validate_request()
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            home = self.repository.get_home_by_id(home_id)
            members = (home or {}).get("members") or {}
            member = members.get(user_id)
            is_admin = self._is_home_admin(home, current_uid)
            if not home or (current_uid != user_id and not is_admin):
                return build_api_response(API_OP_FORBIDDEN), 403
            if member is not None and (
                not isinstance(member, dict) or member.get("role") == "admin"
            ):
                return build_api_response(API_OP_FORBIDDEN), 403

            self.repository.remove_member(home_id, user_id)
            return build_api_response(API_OP_OK)

        @self.blueprint.delete("/<home_id>")
        def delete_home(home_id):
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            if not self._is_home_admin(self.repository.get_home_by_id(home_id), current_uid):
                return build_api_response(API_OP_FORBIDDEN), 403

            self.repository.delete_home(home_id)
            return build_api_response(API_OP_OK)
