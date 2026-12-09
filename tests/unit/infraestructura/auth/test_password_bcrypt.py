import pytest

from app.infraestructura.auth.jwt_authentication_service import JwtAuthenticationService

# Hash bcrypt producido por passlib (antes de la migración I-04) y la contraseña
# que cifra. Comprueba que `bcrypt` directo sigue verificándolo: los usuarios
# existentes no deben perder el acceso.
HASH_PASSLIB = '$2b$12$LwtptXY3Cjuo1aQNuzLI9OITtL5bp59dgnXv.uptXZxHaJGOZygvK'
PASSWORD_PASSLIB = 'password-ficticia-solo-timing'


@pytest.mark.unit
class TestPasswordBcrypt:

    def test_hash_nuevo_se_verifica(self):
        service = JwtAuthenticationService()
        hash_nuevo = service.hash_password('secreta-123')

        assert service.verificar_password('secreta-123', hash_nuevo) is True

    def test_hash_passlib_se_sigue_verificando(self):
        """I-04: compat — un hash bcrypt heredado (passlib) sigue autenticando."""
        service = JwtAuthenticationService()

        assert service.verificar_password(PASSWORD_PASSLIB, HASH_PASSLIB) is True

    def test_password_incorrecta_no_verifica(self):
        service = JwtAuthenticationService()
        hash_nuevo = service.hash_password('secreta-123')

        assert service.verificar_password('otra', hash_nuevo) is False

    def test_hash_malformado_no_lanza(self):
        service = JwtAuthenticationService()

        assert service.verificar_password('secreta-123', 'no-es-un-hash-bcrypt') is False