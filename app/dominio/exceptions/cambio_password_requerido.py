class CambioPasswordRequeridoException(Exception):
    def __init__(self, mensaje: str = 'Debes cambiar tu contraseña para continuar'):
        super().__init__(mensaje)
