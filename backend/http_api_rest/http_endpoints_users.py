"""Reglas de validación y endpoints HTTP de usuarios."""

from flask import Blueprint
from firebase_admin import auth
from pydantic import BaseModel, ConfigDict, Field, JsonValue, RootModel

from ..authentication.authentication import Authentication
from .api_op_codes import (
    API_OP_FORBIDDEN,
    API_OP_OK,
    API_OP_UNAUTHORIZED,
    API_OP_USER_NOT_REGISTERED,
    build_api_response,
)
from .http_validation import validate_request


#==========================
#Reglas de validación
#==========================

class UserProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str | None = Field(default=None, min_length=1)
    data: dict[str, JsonValue]


class UserProfileUpdate(RootModel[dict[str, JsonValue]]):
    """Campos parciales del documento, incluidos nulos y rutas con puntos."""


class UserEmailQuery(BaseModel):
    email: str = Field(min_length=1)


class NotificationsTokenInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, pattern=r"\S")


class SecondaryNotificationsConfigInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    battery: bool = Field(strict=True)
    worn: bool = Field(strict=True)
    ble: bool = Field(strict=True)


#==========================
#Endpoints
#==========================

class UsersEndpoints:
    def __init__(self, repository):
        self.repository = repository
        self.authentication = Authentication()
        self.blueprint = Blueprint("users", __name__, url_prefix="/grandsafelife/api/v1/users")
        self._register_routes()

    def _register_routes(self):

        #==================================
        # Endpoints de CRUD de usuarios
        #==================================

        @self.blueprint.get("/<user_id>")
        def get_user_by_id(user_id):
            #Validacion de formato
            authorization, _, _ = validate_request()

            # Autenticación antes de ejecutar el process.
            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)
            #Procesamiento del request
            user = self.repository.get_user_by_id(user_id)
            return build_api_response(API_OP_OK, user)


        @self.blueprint.get("/by-email")
        def get_user_by_email():
            #Validacion de formato
            authorization, _, query = validate_request(query_model=UserEmailQuery)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            #Procesamiento del request
            user = self.repository.get_user_by_email(query.email)
            return build_api_response(API_OP_OK, user)

        @self.blueprint.post("")
        def create_user():
            #Validacion de formato
            authorization, body, _ = validate_request(body_model=UserProfileInput)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            #Procesamiento del request
            data = {
                **body.data,
                "secondary_notifications_config": {
                    "battery": True, "worn": True, "ble": True,
                },
            }
            result = self.repository.create_user(data, body.user_id)
            return build_api_response(API_OP_OK, result)

        @self.blueprint.patch("/<user_id>")
        def update_user(user_id):
            #Validacion de formato
            authorization, body, _ = validate_request(body_model=UserProfileUpdate)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)


            #Procesamiento del request
            self.repository.update_user(user_id, body.model_dump(exclude_unset=True),)
            return build_api_response(API_OP_OK)

        #==================================
        # Endpoints de notificaciones
        #==================================

        @self.blueprint.post("/<user_id>/notifications_token")
        def set_notifications_token(user_id):
            #Validacion de formato
            authorization, body, _ = validate_request(body_model=NotificationsTokenInput)

            # Autenticación antes de ejecutar el process.
            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            #Procesamiento del request
            if not self.repository.set_notifications_token(user_id, body.token):
                return build_api_response(API_OP_USER_NOT_REGISTERED), 404
            return build_api_response(API_OP_OK)

        @self.blueprint.delete("/<user_id>/notifications_token")
        def delete_notifications_token(user_id):
            authorization, _, _ = validate_request()

            try:
                current_uid, app_type = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401

            print(f"[AUTH SERVER] uid={current_uid}", flush=True)

            self.repository.delete_notifications_token(user_id)
            return build_api_response(API_OP_OK)

        @self.blueprint.get("/<user_id>/secondary_notifications_config")
        def get_secondary_notifications_config(user_id):
            authorization, _, _ = validate_request()

            try:
                current_uid, _ = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401
            if current_uid != user_id:
                return build_api_response(API_OP_FORBIDDEN), 403

            user = self.repository.get_user_by_id(user_id)
            if user is None:
                return build_api_response(API_OP_USER_NOT_REGISTERED), 404
            config = {
                "battery": True, "worn": True, "ble": True,
                **(user.get("secondary_notifications_config") or {}),
            }
            return build_api_response(API_OP_OK, config)

        @self.blueprint.post("/<user_id>/secondary_notifications_config")
        def set_secondary_notifications_config(user_id):
            authorization, body, _ = validate_request(body_model=SecondaryNotificationsConfigInput)

            try:
                current_uid, _ = self.authentication.get_current_user_uid(authorization)
            except (ValueError, auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
                return build_api_response(API_OP_UNAUTHORIZED), 401
            if current_uid != user_id:
                return build_api_response(API_OP_FORBIDDEN), 403

            if self.repository.get_user_by_id(user_id) is None:
                return build_api_response(API_OP_USER_NOT_REGISTERED), 404
            config = body.model_dump()
            self.repository.update_user(user_id, {"secondary_notifications_config": config})
            return build_api_response(API_OP_OK, config)
