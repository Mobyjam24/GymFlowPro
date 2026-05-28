# ============================================================
#  GymFlow Pro — Servicio inteligente de mantenimiento
#  Archivo: services/mantenimiento.py
# ============================================================

from datetime import date, timedelta

HORAS_LIMITE        = 500
HORAS_CRITICAS      = 900
DIAS_SIN_MANT_MEDIO = 90
DIAS_SIN_MANT_ALTO  = 180


def evaluar_maquina(maquina):
    """
    Evalúa el estado de una máquina y devuelve un diccionario con:
        - prioridad       : 'alta' | 'media' | 'baja' | 'ok'
        - motivos         : lista de strings con los problemas detectados
        - necesita_alerta : bool
    """
    motivos   = []
    prioridad = 'ok'
    hoy       = date.today()

    # 1. Estado explícito
    if maquina['estado'] == 'fuera_de_servicio':
        motivos.append('La máquina está fuera de servicio.')
        prioridad = 'alta'
    elif maquina['estado'] == 'mantenimiento':
        motivos.append('La máquina está en mantenimiento.')
        prioridad = 'media'

    # 2. Horas de uso
    horas = maquina.get('horas_uso', 0) or 0
    if horas >= HORAS_CRITICAS:
        motivos.append(f'Uso crítico: {horas} horas acumuladas (límite: {HORAS_CRITICAS} h).')
        prioridad = _escalar_prioridad(prioridad, 'alta')
    elif horas >= HORAS_LIMITE:
        motivos.append(f'Alto uso: {horas} horas acumuladas (revisión recomendada a partir de {HORAS_LIMITE} h).')
        prioridad = _escalar_prioridad(prioridad, 'media')

    # 3. Tiempo sin mantenimiento
    ultimo = maquina.get('ultimo_mantenimiento')
    if ultimo is None:
        motivos.append('Sin registro de mantenimiento previo.')
        prioridad = _escalar_prioridad(prioridad, 'media')
    else:
        if isinstance(ultimo, str):
            ultimo = date.fromisoformat(ultimo)
        dias = (hoy - ultimo).days
        if dias >= DIAS_SIN_MANT_ALTO:
            motivos.append(f'{dias} días sin mantenimiento (límite: {DIAS_SIN_MANT_ALTO} días).')
            prioridad = _escalar_prioridad(prioridad, 'alta')
        elif dias >= DIAS_SIN_MANT_MEDIO:
            motivos.append(f'{dias} días sin mantenimiento (revisión cada {DIAS_SIN_MANT_MEDIO} días).')
            prioridad = _escalar_prioridad(prioridad, 'media')

    return {
        'prioridad'       : prioridad,
        'motivos'         : motivos,
        'necesita_alerta' : prioridad in ('alta', 'media'),
    }


def calcular_prioridad_mantenimiento(maquina):
    return evaluar_maquina(maquina)['prioridad']


def generar_alertas_mantenimiento(maquinas, mysql):
    """Evalúa todas las máquinas e inserta alertas sin duplicar."""
    cur = mysql.connection.cursor()

    for maq in maquinas:
        resultado = evaluar_maquina(maq)
        if not resultado['necesita_alerta']:
            continue

        cur.execute("""
            SELECT id FROM alertas
            WHERE referencia_id = %s
              AND entidad = 'maquina'
              AND tipo IN ('mantenimiento', 'maquina_fuera_servicio')
            LIMIT 1
        """, (maq['id'],))
        if cur.fetchone():
            continue

        tipo_alerta = (
            'maquina_fuera_servicio'
            if maq['estado'] == 'fuera_de_servicio'
            else 'mantenimiento'
        )
        mensaje = (maq['nombre'] + ': ' + ' | '.join(resultado['motivos']))[:255]

        cur.execute("""
            INSERT INTO alertas (tipo, mensaje, referencia_id, entidad, prioridad, leida)
            VALUES (%s, %s, %s, 'maquina', %s, 0)
        """, (tipo_alerta, mensaje, maq['id'], resultado['prioridad']))

    mysql.connection.commit()


def _escalar_prioridad(actual, nueva):
    orden = {'ok': 0, 'baja': 1, 'media': 2, 'alta': 3}
    return nueva if orden.get(nueva, 0) > orden.get(actual, 0) else actual
