import os


# ============================================================
#  GymFlow Pro - Configuracion central
#  Aqui se definen los valores principales de seguridad,
#  conexion a MySQL y reglas inteligentes del sistema.
# ============================================================

def env_o_default(nombre, valor_default):
    valor = os.environ.get(nombre)
    return valor if valor not in (None, '') else valor_default


class Config:
    # Seguridad de Flask. En otro equipo se puede cambiar con variables de entorno.
    SECRET_KEY = env_o_default('GYMFLOW_SECRET_KEY', 'cambia-esta-clave-en-tu-equipo')
    DEBUG = os.environ.get('GYMFLOW_DEBUG', '0') == '1'

    # Conexion a MySQL. Cada integrante puede ajustar estos valores en su equipo.
    MYSQL_HOST     = env_o_default('MYSQL_HOST', 'localhost')
    MYSQL_USER     = env_o_default('MYSQL_USER', 'root')
    MYSQL_PASSWORD = env_o_default('MYSQL_PASSWORD', '')
    MYSQL_DB       = env_o_default('MYSQL_DB', 'gymflow_pro')
    MYSQL_PORT     = int(env_o_default('MYSQL_PORT', '3306'))

    # Reglas usadas por los servicios inteligentes.
    HORAS_MANTENIMIENTO     = 500
    DIAS_SIN_MANTENIMIENTO  = 90
    DIAS_ALERTA_MEMBRESIA   = 7
    PORCENTAJE_ALTA_DEMANDA = 0.85
