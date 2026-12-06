"""Verificación de identidad mediante un ID token de Firebase.

Firebase Admin debe estar inicializado antes de verificar tokens.
"""
from firebase_admin import auth

class Authentication:
    def get_current_user_uid(self, authorization: str) -> str:
        """Recibe Authorization: Bearer <ID token> y retorna el UID.

        Propaga los errores de Firebase si el token no es válido o expiró.
        """
        if not isinstance(authorization, str):
            raise ValueError("Token inválido o no proporcionado")

        parts = authorization.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise ValueError("Token inválido o no proporcionado")

        decoded_token = auth.verify_id_token(parts[1])
        return decoded_token["uid"]


def get_current_user_uid(authorization: str) -> str:
    """Acceso a la autenticación para consumidores que usan la función del módulo."""
    return Authentication().get_current_user_uid(authorization)
