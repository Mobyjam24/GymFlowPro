# ============================================================
#  GymFlow Pro — Servicio de recomendaciones de actividades
#  Archivo: services/recomendaciones.py
#
#  Lógica: reglas por objetivo fitness del miembro
# ============================================================


# ── Mapa de reglas ────────────────────────────────────────────
# Clave   : valor del campo objetivo_fitness en la BD
# Valor   : keywords que se buscan en el nombre de la actividad
#           (en minúsculas, coincidencia parcial)

REGLAS = {
    'bajar_peso': {
        'keywords'   : ['cardio', 'spinning', 'funcional', 'zumba', 'hiit'],
        'descripcion': (
            'Para bajar de peso necesitas actividades que eleven '
            'tu frecuencia cardíaca y quemen calorías sostenidamente. '
            'El cardio, el spinning y el entrenamiento funcional son '
            'ideales porque combinan trabajo aeróbico e intensidad.'
        ),
        'icono': '🔥',
    },
    'ganar_musculo': {
        'keywords'   : ['pesas', 'crossfit', 'musculación', 'fuerza'],
        'descripcion': (
            'Para ganar músculo necesitas estímulo mecánico progresivo. '
            'Las sesiones de pesas y crossfit aplican sobrecarga '
            'progresiva, que es el principal detonante del crecimiento '
            'muscular.'
        ),
        'icono': '💪',
    },
    'resistencia': {
        'keywords'   : ['spinning', 'crossfit', 'funcional', 'cardio', 'remo'],
        'descripcion': (
            'Para mejorar la resistencia necesitas entrenamientos que '
            'trabajen tu sistema cardiovascular y muscular de forma '
            'prolongada. El spinning, el crossfit y el funcional '
            'desarrollan ambos a la vez.'
        ),
        'icono': '⚡',
    },
    'salud_general': {
        'keywords'   : ['yoga', 'funcional', 'cardio', 'pilates', 'zumba'],
        'descripcion': (
            'Para mejorar tu salud general te recomendamos una mezcla '
            'de movilidad, fuerza ligera y cardio moderado. El yoga y '
            'el pilates cuidan tus articulaciones; el cardio y el '
            'funcional mantienen tu corazón sano.'
        ),
        'icono': '🌿',
    },
}

# Objetivo por defecto si el valor no está en el mapa
_DEFAULT_OBJETIVO = 'salud_general'


# ── Funciones públicas ────────────────────────────────────────

def recomendar_actividades(objetivo, actividades):
    """
    Filtra la lista de actividades y devuelve las que coinciden
    con el objetivo fitness del miembro.

    Parámetros:
        objetivo    (str)        : valor del campo objetivo_fitness
        actividades (list[dict]) : filas de la tabla `actividades`
                                   (deben tener la clave 'nombre')

    Retorna:
        list[dict] — subconjunto de actividades recomendadas,
                     cada una con la clave extra 'razon' (string)
    """
    regla    = REGLAS.get(objetivo, REGLAS[_DEFAULT_OBJETIVO])
    keywords = regla['keywords']

    recomendadas = []
    for act in actividades:
        nombre_lower = act['nombre'].lower()
        for kw in keywords:
            if kw in nombre_lower:
                # Añadir explicación corta sin mutar el dict original
                enriquecida = dict(act)
                enriquecida['razon'] = _razon_corta(kw, objetivo)
                recomendadas.append(enriquecida)
                break  # Evitar duplicar si coincide más de un keyword

    return recomendadas


def explicar_recomendacion(objetivo):
    """
    Devuelve un diccionario con la descripción larga y el icono
    asociados al objetivo fitness, para mostrar en el panel de usuario.

    Parámetros:
        objetivo (str): valor del campo objetivo_fitness

    Retorna:
        dict con claves 'descripcion' e 'icono'
    """
    regla = REGLAS.get(objetivo, REGLAS[_DEFAULT_OBJETIVO])
    return {
        'descripcion': regla['descripcion'],
        'icono'      : regla['icono'],
    }


def listar_objetivos():
    """
    Devuelve lista de tuplas (valor_bd, etiqueta_legible)
    para poblar selectores en formularios HTML.
    """
    return [
        ('bajar_peso',    'Bajar de peso'),
        ('ganar_musculo', 'Ganar músculo'),
        ('resistencia',   'Mejorar resistencia'),
        ('salud_general', 'Salud general'),
    ]


# ── Utilidad interna ──────────────────────────────────────────

def _razon_corta(keyword, objetivo):
    """Genera una frase de una línea que explica por qué se recomienda."""
    mapa = {
        'cardio'     : 'Quema calorías y mejora tu corazón.',
        'spinning'   : 'Alta intensidad, bajo impacto articular.',
        'funcional'  : 'Trabaja todo el cuerpo de forma práctica.',
        'zumba'      : 'Cardio divertido con ritmos latinos.',
        'hiit'       : 'Máxima quema de grasa en poco tiempo.',
        'pesas'      : 'Sobrecarga progresiva para hipertrofia.',
        'crossfit'   : 'Fuerza + acondicionamiento explosivo.',
        'musculación': 'Trabajo específico por grupos musculares.',
        'fuerza'     : 'Construcción de base de fuerza sólida.',
        'remo'       : 'Cardio de cuerpo completo sin impacto.',
        'yoga'       : 'Movilidad, flexibilidad y reducción de estrés.',
        'pilates'    : 'Core, postura y equilibrio muscular.',
    }
    return mapa.get(keyword, f'Recomendado para el objetivo: {objetivo}.')
