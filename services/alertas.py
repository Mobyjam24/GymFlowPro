from datetime import date, timedelta


DIAS_ALERTA_MEMBRESIA = 7
PORCENTAJE_ALTA_DEMANDA = 0.85
DIAS_INACTIVO = 60


def generar_todas_alertas(mysql):
    """Genera alertas automáticas sin duplicar registros no leídos."""
    cur = mysql.connection.cursor()

    _alertas_membresias(cur)
    _alertas_pagos_pendientes(cur)
    _alertas_clases_llenas(cur)
    _alertas_alta_demanda(cur)
    _alertas_usuarios_inactivos(cur)

    mysql.connection.commit()


def _alertas_membresias(cur):
    hoy = date.today()
    limite = hoy + timedelta(days=DIAS_ALERTA_MEMBRESIA)

    cur.execute("""
        SELECT mem.id, mem.fecha_fin, mi.nombre_completo
        FROM membresias mem
        JOIN miembros mi ON mi.id = mem.miembro_id
        WHERE mem.estado = 'activa'
          AND mem.fecha_fin BETWEEN %s AND %s
    """, (hoy, limite))

    for row in cur.fetchall():
        cur.execute("""
            SELECT id FROM alertas
            WHERE tipo = 'membresia_vencimiento'
              AND referencia_id = %s
              AND entidad IN ('membresia', 'miembro')
            LIMIT 1
        """, (row['id'],))
        if cur.fetchone():
            continue

        dias = (row['fecha_fin'] - hoy).days
        msg = (
            f"Membresía de {row['nombre_completo']} vence "
            f"{'hoy' if dias == 0 else f'en {dias} día(s)'}."
        )
        _insertar_alerta(
            cur, 'membresia_vencimiento', msg, row['id'], 'membresia',
            'alta' if dias <= 2 else 'media'
        )


def _alertas_pagos_pendientes(cur):
    cur.execute("""
        SELECT p.id, p.monto, mi.nombre_completo
        FROM pagos p
        JOIN membresias mem ON mem.id = p.membresia_id
        JOIN miembros mi ON mi.id = mem.miembro_id
        WHERE p.estado = 'pendiente'
    """)

    for row in cur.fetchall():
        if _ya_existe_alerta(cur, 'pago_pendiente', row['id'], 'general'):
            continue

        msg = f"Pago pendiente de {row['nombre_completo']} por ${row['monto']:.2f}."
        _insertar_alerta(cur, 'pago_pendiente', msg, row['id'], 'general', 'media')


def _alertas_clases_llenas(cur):
    cur.execute("""
        SELECT id, nombre, cupo_maximo, cupo_actual
        FROM actividades
        WHERE estado = 'activa'
          AND cupo_actual >= cupo_maximo
    """)

    for row in cur.fetchall():
        if _ya_existe_alerta(cur, 'clase_llena', row['id'], 'actividad'):
            continue

        msg = (
            f'La clase "{row["nombre"]}" está llena '
            f'({row["cupo_actual"]}/{row["cupo_maximo"]} lugares).'
        )
        _insertar_alerta(cur, 'clase_llena', msg, row['id'], 'actividad', 'media')


def _alertas_alta_demanda(cur):
    cur.execute("""
        SELECT id, nombre, cupo_maximo, cupo_actual
        FROM actividades
        WHERE estado = 'activa'
          AND cupo_maximo > 0
          AND cupo_actual < cupo_maximo
          AND (cupo_actual / cupo_maximo) >= %s
    """, (PORCENTAJE_ALTA_DEMANDA,))

    for row in cur.fetchall():
        if _ya_existe_alerta(cur, 'alta_demanda', row['id'], 'actividad'):
            continue

        pct = int((row['cupo_actual'] / row['cupo_maximo']) * 100)
        msg = (
            f'Alta demanda en "{row["nombre"]}": '
            f'{pct}% de capacidad ({row["cupo_actual"]}/{row["cupo_maximo"]}).'
        )
        _insertar_alerta(cur, 'alta_demanda', msg, row['id'], 'actividad', 'baja')


def _alertas_usuarios_inactivos(cur):
    limite = date.today() - timedelta(days=DIAS_INACTIVO)

    cur.execute("""
        SELECT m.id, m.nombre_completo
        FROM miembros m
        WHERE m.estado = 'activo'
          AND m.id NOT IN (
              SELECT DISTINCT ins.miembro_id
              FROM inscripciones ins
              WHERE ins.estado = 'activa'
                AND ins.fecha_inscripcion >= %s
          )
    """, (limite,))

    for row in cur.fetchall():
        if _ya_existe_alerta(cur, 'usuario_inactivo', row['id'], 'miembro'):
            continue

        msg = (
            f'{row["nombre_completo"]} no tiene clases activas '
            f'en los últimos {DIAS_INACTIVO} días.'
        )
        _insertar_alerta(cur, 'usuario_inactivo', msg, row['id'], 'miembro', 'baja')


def _ya_existe_alerta(cur, tipo, referencia_id, entidad):
    cur.execute("""
        SELECT id FROM alertas
        WHERE tipo = %s
          AND referencia_id = %s
          AND entidad = %s
        LIMIT 1
    """, (tipo, referencia_id, entidad))
    return cur.fetchone() is not None


def _insertar_alerta(cur, tipo, mensaje, referencia_id, entidad, prioridad):
    cur.execute("""
        INSERT INTO alertas
          (tipo, mensaje, referencia_id, entidad, prioridad, leida)
        VALUES (%s, %s, %s, %s, %s, 0)
    """, (tipo, mensaje[:255], referencia_id, entidad, prioridad))


def resumen_alertas(mysql):
    """Devuelve conteos de alertas no leídas agrupados por tipo."""
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT tipo, COUNT(*) AS total
        FROM alertas
        WHERE leida = 0
        GROUP BY tipo
    """)
    return {row['tipo']: row['total'] for row in cur.fetchall()}
