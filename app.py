# ============================================================
#  GymFlow Pro - Aplicacion principal
#  Archivo: app.py
#  Como correr:  flask run  o  python app.py
# ============================================================

from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, jsonify, g)
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import date, datetime, timedelta
import calendar
import re
import pymysql

from config import Config
from services.mantenimiento import generar_alertas_mantenimiento
from services.recomendaciones import recomendar_actividades, explicar_recomendacion
from services.alertas import generar_todas_alertas

# ------------------------------------------------------------
app = Flask(__name__)
app.config.from_object(Config)

# Configuracion MySQL para PyMySQL
app.config['MYSQL_HOST']     = Config.MYSQL_HOST
app.config['MYSQL_USER']     = Config.MYSQL_USER
app.config['MYSQL_PASSWORD'] = Config.MYSQL_PASSWORD
app.config['MYSQL_DB']       = Config.MYSQL_DB
app.config['MYSQL_PORT']     = Config.MYSQL_PORT
app.config['SECRET_KEY']     = Config.SECRET_KEY


class PyMySQLConnection:
    """Compatibilidad simple con mysql.connection usando PyMySQL directo."""

    def __init__(self, flask_app):
        self.app = flask_app

    @property
    def connection(self):
        if 'mysql_connection' not in g:
            g.mysql_connection = pymysql.connect(
                host=self.app.config['MYSQL_HOST'],
                user=self.app.config['MYSQL_USER'],
                password=self.app.config['MYSQL_PASSWORD'],
                database=self.app.config['MYSQL_DB'],
                port=self.app.config['MYSQL_PORT'],
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=False,
            )
        return g.mysql_connection


mysql = PyMySQLConnection(app)


@app.teardown_appcontext
def cerrar_conexion_mysql(exception=None):
    conn = g.pop('mysql_connection', None)
    if conn is not None:
        conn.close()


# ------------------------------------------------------------

def login_requerido(f):
    """Redirige al login si no hay sesion activa."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'usuario_id' not in session:
            flash('Debes iniciar sesion para continuar.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def solo_admin(f):
    """Permite acceso unicamente al rol admin."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('rol') != 'admin':
            flash('No tienes permiso para acceder a esta seccion.', 'danger')
            return redirect(url_for('usuario_panel'))
        return f(*args, **kwargs)
    return decorated


# ------------------------------------------------------------

def get_cursor():
    """Devuelve un cursor con resultados como diccionarios."""
    return mysql.connection.cursor()


def alertas_no_leidas():
    """Cuenta alertas sin leer para el badge del sidebar."""
    cur = get_cursor()
    cur.execute("SELECT COUNT(*) AS total FROM alertas WHERE leida = 0")
    row = cur.fetchone()
    return row['total'] if row else 0


def sincronizar_cupos_actividades():
    """
    Mantiene cupo_actual consistente con las inscripciones activas.

    Esto evita que los datos semilla o una modificacion manual en MySQL
    dejen cupos desfasados respecto a las inscripciones reales.
    """
    cur = get_cursor()
    cur.execute("""
        UPDATE actividades a
        LEFT JOIN (
            SELECT actividad_id, COUNT(*) AS inscritos
            FROM inscripciones
            WHERE estado = 'activa'
            GROUP BY actividad_id
        ) conteo ON conteo.actividad_id = a.id
        SET a.cupo_actual = COALESCE(conteo.inscritos, 0)
    """)
    mysql.connection.commit()


def _sumar_meses(fecha_base, meses):
    """Suma meses respetando el ultimo dia valido del mes destino."""
    total_meses = (fecha_base.month - 1) + meses
    year = fecha_base.year + total_meses // 12
    month = (total_meses % 12) + 1
    day = min(fecha_base.day, calendar.monthrange(year, month)[1])
    return fecha_base.replace(year=year, month=month, day=day)


def calcular_fecha_fin_membresia(fecha_inicio, tipo):
    """
    Calcula la fecha fin de la membresia usando periodos calendario.
    La vigencia es inclusiva: el último día también está cubierto.
    Ejemplo: inicio 2025-01-01 mensual → fin 2025-01-31 (no 2025-02-00).
    """
    meses_por_tipo = {
        'mensual': 1,
        'trimestral': 3,
        'anual': 12,
    }
    meses = meses_por_tipo.get(tipo)
    if not meses:
        raise ValueError('Tipo de membresia no valido.')
    # Sumar los meses y luego retroceder 1 día para que la vigencia sea
    # el último día del período, no el primero del siguiente.
    siguiente = _sumar_meses(fecha_inicio, meses)
    return siguiente - timedelta(days=1)


def _nombre_humano_valido(valor):
    permitidos = set(" '.-")
    return all(ch.isalpha() or ch in permitidos for ch in valor)


def validar_datos_miembro(nombre, correo, edad, sexo, telefono, objetivo, password=None):
    objetivos_validos = {'bajar_peso', 'ganar_musculo', 'resistencia', 'salud_general'}
    sexos_validos = {'masculino', 'femenino', 'otro'}

    if not nombre or len(nombre) < 3:
        return 'Ingresa un nombre valido de al menos 3 caracteres.'
    if not _nombre_humano_valido(nombre):
        return 'El nombre solo puede contener letras, espacios y signos basicos.'
    if not correo or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo):
        return 'Ingresa un correo electronico valido.'
    if password is not None and len(password) < 6:
        return 'La contrasena debe tener al menos 6 caracteres.'
    if not str(edad).isdigit():
        return 'La edad debe ser numerica.'

    edad_num = int(edad)
    if edad_num < 12 or edad_num > 99:
        return 'La edad debe estar entre 12 y 99 anos.'
    if sexo not in sexos_validos:
        return 'Selecciona un sexo valido.'
    if telefono:
        telefono_limpio = re.sub(r"[\s()-]", "", telefono)
        if not telefono_limpio.isdigit() or len(telefono_limpio) != 10:
            return 'El telefono debe contener exactamente 10 digitos.'
    if objetivo not in objetivos_validos:
        return 'Selecciona un objetivo fitness valido.'
    return None


def validar_datos_instructor(nombre, especialidad, telefono, correo, experiencia, estado):
    estados_validos = {'activo', 'inactivo', 'vacaciones'}

    if not nombre or len(nombre) < 3:
        return 'Ingresa un nombre de instructor valido.'
    if not _nombre_humano_valido(nombre):
        return 'El nombre del instructor solo puede contener letras, espacios y signos basicos.'
    if not especialidad or len(especialidad) < 3:
        return 'Ingresa una especialidad valida.'
    if len(especialidad) > 100:
        return 'La especialidad es demasiado larga.'
    if correo and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo):
        return 'Ingresa un correo de instructor valido.'
    if telefono:
        telefono_limpio = re.sub(r"[\s()-]", "", telefono)
        if not telefono_limpio.isdigit() or len(telefono_limpio) != 10:
            return 'El telefono del instructor debe contener exactamente 10 digitos.'
    if not str(experiencia).isdigit():
        return 'La experiencia del instructor debe ser numerica.'
    if int(experiencia) < 0 or int(experiencia) > 60:
        return 'La experiencia del instructor debe estar entre 0 y 60 anos.'
    if estado not in estados_validos:
        return 'Selecciona un estado valido para el instructor.'
    return None


def validar_datos_maquina(nombre, tipo, marca, estado, horas_uso, ubicacion):
    estados_validos = {'activa', 'mantenimiento', 'fuera_de_servicio'}

    if not nombre or len(nombre) < 3:
        return 'Ingresa un nombre valido para la maquina.'
    if len(nombre) > 120:
        return 'El nombre de la maquina es demasiado largo.'
    if not tipo or len(tipo) < 3:
        return 'Ingresa un tipo valido para la maquina.'
    if len(tipo) > 80:
        return 'El tipo de maquina es demasiado largo.'
    if marca and len(marca) > 80:
        return 'La marca es demasiado larga.'
    if ubicacion and len(ubicacion) > 100:
        return 'La ubicacion es demasiado larga.'
    if not str(horas_uso).isdigit():
        return 'Las horas de uso deben ser numericas.'
    if int(horas_uso) < 0:
        return 'Las horas de uso no pueden ser negativas.'
    if estado not in estados_validos:
        return 'Selecciona un estado valido para la maquina.'
    return None


def actualizar_membresias_vencidas():
    """Marca como vencidas las membresias activas que ya pasaron su fecha fin."""
    cur = get_cursor()
    cur.execute("""
        UPDATE membresias
        SET estado = 'vencida'
        WHERE estado = 'activa'
          AND fecha_fin < CURDATE()
    """)
    mysql.connection.commit()


def crear_miembro(usuario_data, activo_usuario, estado_miembro):
    """Crea usuario y miembro en una sola transaccion."""
    cur = get_cursor()
    cur.execute("START TRANSACTION")

    pw_hash = generate_password_hash(usuario_data['password'])
    cur.execute("""
        INSERT INTO usuarios (nombre, correo, password_hash, rol, activo)
        VALUES (%s, %s, %s, 'usuario', %s)
    """, (
        usuario_data['nombre'],
        usuario_data['correo'],
        pw_hash,
        activo_usuario,
    ))
    nuevo_uid = cur.lastrowid

    cur.execute("""
        INSERT INTO miembros
          (usuario_id, nombre_completo, edad, sexo, telefono, objetivo_fitness, estado, fecha_registro)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        nuevo_uid,
        usuario_data['nombre'],
        usuario_data['edad'],
        usuario_data['sexo'],
        usuario_data['telefono'],
        usuario_data['objetivo'],
        estado_miembro,
        date.today(),
    ))

    return nuevo_uid


# ------------------------------------------------------------

@app.context_processor
def inject_globals():
    """Variables disponibles en todos los templates."""
    total_alertas = 0
    if 'usuario_id' in session and session.get('rol') == 'admin':
        total_alertas = alertas_no_leidas()
    return dict(
        usuario_nombre=session.get('nombre', ''),
        usuario_rol=session.get('rol', ''),
        total_alertas=total_alertas,
        anio_actual=datetime.now().year
    )


# ============================================================
#  AUTH - Login / Logout
# ============================================================

@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'usuario_id' in session:
        return redirect(url_for('dashboard') if session['rol'] == 'admin'
                        else url_for('usuario_panel'))

    if request.method == 'POST':
        correo   = request.form.get('correo', '').strip()
        password = request.form.get('password', '')

        if not correo or not password:
            flash('Completa todos los campos.', 'warning')
            return render_template('login.html')

        cur = get_cursor()
        cur.execute("SELECT * FROM usuarios WHERE correo = %s", (correo,))
        usuario = cur.fetchone()

        password_ok = False
        if usuario:
            try:
                password_ok = check_password_hash(usuario['password_hash'], password)
            except ValueError:
                password_ok = False

        if password_ok and not usuario['activo']:
            flash('Tu cuenta sigue pendiente de aprobacion administrativa. El pago y la activacion se completan despues de esa revision.', 'info')
        elif password_ok:
            session['usuario_id'] = usuario['id']
            session['nombre']     = usuario['nombre']
            session['rol']        = usuario['rol']
            session.permanent     = True

            if usuario['rol'] == 'admin':
                return redirect(url_for('dashboard'))
            else:
                return redirect(url_for('usuario_panel'))
        else:
            flash('Correo o contrasena incorrectos.', 'danger')

    return render_template('login.html')


@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if 'usuario_id' in session:
        return redirect(url_for('dashboard') if session.get('rol') == 'admin'
                        else url_for('usuario_panel'))

    if request.method == 'POST':
        nombre = request.form['nombre_completo'].strip()
        correo = request.form['correo'].strip()
        password = request.form['password']
        edad = request.form['edad']
        sexo = request.form['sexo']
        telefono = request.form.get('telefono', '').strip()
        objetivo = request.form['objetivo_fitness']

        if not nombre or not correo or not password:
            flash('Completa los campos obligatorios para registrarte.', 'warning')
            return render_template('registro.html')

        error_validacion = validar_datos_miembro(nombre, correo, edad, sexo, telefono, objetivo, password=password)
        if error_validacion:
            flash(error_validacion, 'warning')
            return render_template('registro.html')

        cur = get_cursor()
        cur.execute("SELECT id FROM usuarios WHERE correo = %s", (correo,))
        if cur.fetchone():
            flash('Ese correo ya esta registrado. Puedes iniciar sesion o usar otro correo.', 'danger')
            return render_template('registro.html')

        try:
            crear_miembro({
                'nombre': nombre,
                'correo': correo,
                'password': password,
                'edad': edad,
                'sexo': sexo,
                'telefono': telefono,
                'objetivo': objetivo,
            }, activo_usuario=0, estado_miembro='inactivo')
            mysql.connection.commit()
        except pymysql.MySQLError:
            mysql.connection.rollback()
            flash('No se pudo completar tu registro. Intenta nuevamente.', 'danger')
            return render_template('registro.html')

        flash('Registro enviado. Un administrador debe aprobar tu cuenta antes de activar acceso y pago.', 'success')
        return redirect(url_for('login'))

    return render_template('registro.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Sesion cerrada correctamente.', 'info')
    return redirect(url_for('login'))


# ============================================================
#  DASHBOARD ADMINISTRATIVO
# ============================================================

@app.route('/dashboard')
@login_requerido
@solo_admin
def dashboard():
    cur = get_cursor()
    actualizar_membresias_vencidas()
    sincronizar_cupos_actividades()

    # Generar alertas antes de consultar el resumen del dashboard.
    cur.execute("SELECT * FROM maquinas")
    maquinas_all = cur.fetchall()
    generar_alertas_mantenimiento(maquinas_all, mysql)
    generar_todas_alertas(mysql)

    # KPIs principales
    cur.execute("SELECT COUNT(*) AS total FROM miembros WHERE estado = 'activo'")
    total_miembros = cur.fetchone()['total']

    cur.execute("SELECT COUNT(*) AS total FROM instructores WHERE estado = 'activo'")
    total_instructores = cur.fetchone()['total']

    cur.execute("SELECT COUNT(*) AS total FROM actividades WHERE estado = 'activa'")
    total_clases = cur.fetchone()['total']

    cur.execute("SELECT COUNT(*) AS total FROM maquinas WHERE estado = 'mantenimiento'")
    maquinas_mant = cur.fetchone()['total']

    cur.execute("SELECT COUNT(*) AS total FROM maquinas WHERE estado = 'fuera_de_servicio'")
    maquinas_fuera = cur.fetchone()['total']

    # Membresias proximas a vencer (proximos 7 dias), resumidas para no exponer nombres en el dashboard.
    hoy     = date.today()
    limite  = hoy + timedelta(days=Config.DIAS_ALERTA_MEMBRESIA)
    cur.execute("""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN DATEDIFF(fecha_fin, CURDATE()) <= 2 THEN 1 ELSE 0 END), 0) AS criticas,
            COALESCE(MIN(DATEDIFF(fecha_fin, CURDATE())), 0) AS minimo_dias
        FROM membresias m
        WHERE m.estado = 'activa' AND m.fecha_fin BETWEEN %s AND %s
    """, (hoy, limite))
    vencimientos_resumen = cur.fetchone()

    # Ingresos del mes actual
    cur.execute("""
        SELECT COALESCE(SUM(monto), 0) AS total
        FROM pagos
        WHERE MONTH(fecha_pago) = MONTH(CURDATE())
          AND YEAR(fecha_pago)  = YEAR(CURDATE())
          AND estado = 'completado'
    """)
    ingresos_mes = cur.fetchone()['total']

    # Ingresos por mes (ultimos 6 meses) - para Chart.js
    cur.execute("""
        SELECT DATE_FORMAT(MIN(fecha_pago), '%b %Y') AS mes,
               SUM(monto) AS total
        FROM pagos
        WHERE estado = 'completado'
          AND fecha_pago >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
        GROUP BY YEAR(fecha_pago), MONTH(fecha_pago)
        ORDER BY YEAR(fecha_pago), MONTH(fecha_pago)
    """)
    ingresos_chart = cur.fetchall()

    # Clases mas populares - para Chart.js
    cur.execute("""
        SELECT a.nombre, COUNT(i.id) AS inscritos, MAX(a.cupo_maximo) AS cupo_maximo
        FROM actividades a
        LEFT JOIN inscripciones i ON i.actividad_id = a.id AND i.estado = 'activa'
        GROUP BY a.id, a.nombre
        ORDER BY inscritos DESC
        LIMIT 6
    """)
    clases_populares = cur.fetchall()

    # Estado de maquinas - para Chart.js (doughnut)
    cur.execute("""
        SELECT estado, COUNT(*) AS total
        FROM maquinas
        GROUP BY estado
    """)
    estado_maquinas = cur.fetchall()

    # Alertas no leidas resumidas para mantener el dashboard sin datos personales.
    cur.execute("""
        SELECT prioridad, COUNT(*) AS total
        FROM alertas
        WHERE leida = 0
        GROUP BY prioridad
    """)
    alertas_resumen = {'alta': 0, 'media': 0, 'baja': 0}
    for row in cur.fetchall():
        alertas_resumen[row['prioridad']] = row['total']

    return render_template('dashboard.html',
        total_miembros=total_miembros,
        total_instructores=total_instructores,
        total_clases=total_clases,
        maquinas_mant=maquinas_mant,
        maquinas_fuera=maquinas_fuera,
        vencimientos_resumen=vencimientos_resumen,
        ingresos_mes=ingresos_mes,
        ingresos_chart=ingresos_chart,
        clases_populares=clases_populares,
        estado_maquinas=estado_maquinas,
        alertas_resumen=alertas_resumen,
    )


# ============================================================
#  MIEMBROS
# ============================================================

@app.route('/miembros')
@login_requerido
@solo_admin
def miembros():
    busqueda = request.args.get('q', '').strip()
    cur = get_cursor()
    if busqueda:
        cur.execute("""
            SELECT m.*, u.correo, u.activo AS usuario_activo,
                   EXISTS(
                       SELECT 1
                       FROM membresias mem
                       WHERE mem.miembro_id = m.id
                         AND mem.estado = 'activa'
                         AND mem.fecha_fin >= CURDATE()
                   ) AS tiene_membresia_activa
            FROM miembros m
            JOIN usuarios u ON u.id = m.usuario_id
            WHERE m.nombre_completo LIKE %s OR u.correo LIKE %s
            ORDER BY m.nombre_completo
        """, (f'%{busqueda}%', f'%{busqueda}%'))
    else:
        cur.execute("""
            SELECT m.*, u.correo, u.activo AS usuario_activo,
                   EXISTS(
                       SELECT 1
                       FROM membresias mem
                       WHERE mem.miembro_id = m.id
                         AND mem.estado = 'activa'
                         AND mem.fecha_fin >= CURDATE()
                   ) AS tiene_membresia_activa
            FROM miembros m
            JOIN usuarios u ON u.id = m.usuario_id
            ORDER BY m.nombre_completo
        """)
    lista = cur.fetchall()
    return render_template('miembros.html', miembros=lista, busqueda=busqueda)


@app.route('/miembros/nuevo', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def miembro_nuevo():
    if request.method == 'POST':
        nombre   = request.form['nombre_completo'].strip()
        correo   = request.form['correo'].strip()
        password = request.form['password']
        edad     = request.form['edad']
        sexo     = request.form['sexo']
        telefono = request.form.get('telefono', '').strip()
        objetivo = request.form['objetivo_fitness']

        if not correo or not password or not nombre:
            flash('Nombre, correo y contrasena son obligatorios.', 'warning')
            return render_template('miembro_form.html', accion='nuevo')

        error_validacion = validar_datos_miembro(nombre, correo, edad, sexo, telefono, objetivo, password=password)
        if error_validacion:
            flash(error_validacion, 'warning')
            return render_template('miembro_form.html', accion='nuevo')

        cur = get_cursor()

        # Verificar correo unico
        cur.execute("SELECT id FROM usuarios WHERE correo = %s", (correo,))
        if cur.fetchone():
            flash('Ese correo ya esta registrado.', 'danger')
            return render_template('miembro_form.html', accion='nuevo')

        try:
            crear_miembro({
                'nombre': nombre,
                'correo': correo,
                'password': password,
                'edad': edad,
                'sexo': sexo,
                'telefono': telefono,
                'objetivo': objetivo,
            }, activo_usuario=1, estado_miembro='activo')
            mysql.connection.commit()
        except pymysql.MySQLError:
            mysql.connection.rollback()
            flash('No se pudo registrar el miembro. Revisa los datos e intenta otra vez.', 'danger')
            return render_template('miembro_form.html', accion='nuevo')

        flash(f'Miembro "{nombre}" registrado correctamente.', 'success')
        return redirect(url_for('miembros'))

    return render_template('miembro_form.html', accion='nuevo')


@app.route('/miembros/editar/<int:mid>', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def miembro_editar(mid):
    cur = get_cursor()
    cur.execute("""
        SELECT m.*, u.correo FROM miembros m
        JOIN usuarios u ON u.id = m.usuario_id
        WHERE m.id = %s
    """, (mid,))
    miembro = cur.fetchone()

    if not miembro:
        flash('Miembro no encontrado.', 'warning')
        return redirect(url_for('miembros'))

    if request.method == 'POST':
        nombre   = request.form['nombre_completo'].strip()
        correo   = miembro['correo'].strip()
        edad     = request.form['edad']
        sexo     = request.form['sexo']
        telefono = request.form.get('telefono', '').strip()
        objetivo = request.form['objetivo_fitness']
        estado   = request.form['estado']
        usuario_activo = 1 if estado == 'activo' else 0

        error_validacion = validar_datos_miembro(nombre, correo, edad, sexo, telefono, objetivo)
        if error_validacion:
            flash(error_validacion, 'warning')
            miembro.update({
                'nombre_completo': nombre,
                'edad': edad,
                'sexo': sexo,
                'telefono': telefono,
                'objetivo_fitness': objetivo,
                'estado': estado,
            })
            return render_template('miembro_form.html', accion='editar', miembro=miembro)

        cur.execute("""
            UPDATE miembros
            SET nombre_completo=%s, edad=%s, sexo=%s, telefono=%s,
                objetivo_fitness=%s, estado=%s
            WHERE id=%s
        """, (nombre, edad, sexo, telefono, objetivo, estado, mid))
        cur.execute("""
            UPDATE usuarios
            SET nombre=%s, activo=%s
            WHERE id=%s
        """, (nombre, usuario_activo, miembro['usuario_id']))
        mysql.connection.commit()
        flash('Miembro actualizado.', 'success')
        return redirect(url_for('miembros'))

    return render_template('miembro_form.html', accion='editar', miembro=miembro)


@app.route('/miembros/eliminar/<int:mid>', methods=['POST'])
@login_requerido
@solo_admin
def miembro_eliminar(mid):
    cur = get_cursor()
    cur.execute("SELECT usuario_id, nombre_completo FROM miembros WHERE id = %s", (mid,))
    m = cur.fetchone()
    if m:
        cur.execute("DELETE FROM usuarios WHERE id = %s", (m['usuario_id'],))
        mysql.connection.commit()
        flash(f'Miembro "{m["nombre_completo"]}" eliminado.', 'success')
    return redirect(url_for('miembros'))


@app.route('/miembros/aprobar/<int:mid>', methods=['POST'])
@login_requerido
@solo_admin
def miembro_aprobar(mid):
    cur = get_cursor()
    cur.execute("""
        SELECT m.nombre_completo, m.usuario_id, u.activo
        FROM miembros m
        JOIN usuarios u ON u.id = m.usuario_id
        WHERE m.id = %s
    """, (mid,))
    miembro = cur.fetchone()

    if not miembro:
        flash('Miembro no encontrado.', 'warning')
        return redirect(url_for('miembros'))

    if miembro['activo']:
        flash('Ese miembro ya esta aprobado.', 'info')
        return redirect(url_for('miembros'))

    cur.execute("""
        UPDATE usuarios
        SET activo = 1
        WHERE id = %s
    """, (miembro['usuario_id'],))
    cur.execute("""
        UPDATE miembros
        SET estado = 'activo'
        WHERE id = %s
    """, (mid,))
    mysql.connection.commit()

    flash(f'Cuenta de "{miembro["nombre_completo"]}" aprobada correctamente. Ya puede iniciar sesion.', 'success')
    if request.args.get('next_step') == 'membership':
        return redirect(url_for('membresia_nueva', miembro_id=mid))
    return redirect(url_for('miembros'))


# ============================================================
#  INSTRUCTORES
# ============================================================

@app.route('/instructores')
@login_requerido
@solo_admin
def instructores():
    cur = get_cursor()
    cur.execute("SELECT * FROM instructores ORDER BY nombre")
    lista = cur.fetchall()
    return render_template('instructores.html', instructores=lista)


@app.route('/instructores/nuevo', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def instructor_nuevo():
    if request.method == 'POST':
        nombre = request.form['nombre'].strip()
        especialidad = request.form['especialidad'].strip()
        telefono = request.form.get('telefono', '').strip()
        correo = request.form.get('correo', '').strip()
        experiencia = request.form.get('experiencia_anos', 0)
        estado = request.form.get('estado', 'activo')

        error_validacion = validar_datos_instructor(nombre, especialidad, telefono, correo, experiencia, estado)
        if error_validacion:
            flash(error_validacion, 'warning')
            return render_template('instructor_form.html', accion='nuevo')

        cur = get_cursor()
        cur.execute("""
            INSERT INTO instructores
              (nombre, especialidad, telefono, correo, experiencia_anos, estado, fecha_ingreso)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            nombre,
            especialidad,
            telefono,
            correo,
            experiencia,
            estado,
            date.today()
        ))
        mysql.connection.commit()
        flash('Instructor registrado.', 'success')
        return redirect(url_for('instructores'))
    return render_template('instructor_form.html', accion='nuevo')


@app.route('/instructores/editar/<int:iid>', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def instructor_editar(iid):
    cur = get_cursor()
    cur.execute("SELECT * FROM instructores WHERE id = %s", (iid,))
    instructor = cur.fetchone()
    if not instructor:
        flash('Instructor no encontrado.', 'warning')
        return redirect(url_for('instructores'))

    if request.method == 'POST':
        nombre = request.form['nombre'].strip()
        especialidad = request.form['especialidad'].strip()
        telefono = request.form.get('telefono', '').strip()
        correo = request.form.get('correo', '').strip()
        experiencia = request.form.get('experiencia_anos', 0)
        estado = request.form.get('estado', 'activo')

        error_validacion = validar_datos_instructor(nombre, especialidad, telefono, correo, experiencia, estado)
        if error_validacion:
            flash(error_validacion, 'warning')
            instructor.update({
                'nombre': nombre,
                'especialidad': especialidad,
                'telefono': telefono,
                'correo': correo,
                'experiencia_anos': experiencia,
                'estado': estado,
            })
            return render_template('instructor_form.html', accion='editar', instructor=instructor)

        cur.execute("""
            UPDATE instructores
            SET nombre=%s, especialidad=%s, telefono=%s,
                correo=%s, experiencia_anos=%s, estado=%s
            WHERE id=%s
        """, (
            nombre,
            especialidad,
            telefono,
            correo,
            experiencia,
            estado,
            iid
        ))
        mysql.connection.commit()
        flash('Instructor actualizado.', 'success')
        return redirect(url_for('instructores'))

    return render_template('instructor_form.html', accion='editar', instructor=instructor)


@app.route('/instructores/eliminar/<int:iid>', methods=['POST'])
@login_requerido
@solo_admin
def instructor_eliminar(iid):
    cur = get_cursor()
    cur.execute("SELECT nombre FROM instructores WHERE id = %s", (iid,))
    inst = cur.fetchone()
    if inst:
        cur.execute("SELECT COUNT(*) AS total FROM actividades WHERE instructor_id = %s", (iid,))
        actividades_asociadas = cur.fetchone()['total']
        if actividades_asociadas:
            flash('No puedes eliminar este instructor porque tiene actividades asignadas.', 'warning')
            return redirect(url_for('instructores'))

        cur.execute("DELETE FROM instructores WHERE id = %s", (iid,))
        mysql.connection.commit()
        flash(f'Instructor "{inst["nombre"]}" eliminado.', 'success')
    return redirect(url_for('instructores'))


# ============================================================
#  ACTIVIDADES
# ============================================================

@app.route('/actividades')
@login_requerido
@solo_admin
def actividades():
    cur = get_cursor()
    sincronizar_cupos_actividades()
    cur.execute("""
        SELECT a.*, i.nombre AS instructor_nombre
        FROM actividades a
        JOIN instructores i ON i.id = a.instructor_id
        ORDER BY a.dia_semana, a.hora_inicio
    """)
    lista = cur.fetchall()
    return render_template('actividades.html', actividades=lista)


@app.route('/actividades/nueva', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def actividad_nueva():
    cur = get_cursor()
    cur.execute("SELECT id, nombre FROM instructores WHERE estado = 'activo'")
    instructores_lista = cur.fetchall()

    if request.method == 'POST':
        hora_inicio = request.form['hora_inicio']
        hora_fin = request.form['hora_fin']
        cupo_maximo = int(request.form.get('cupo_maximo', 20) or 20)

        if hora_inicio >= hora_fin:
            flash('La hora de fin debe ser posterior a la hora de inicio.', 'warning')
            return render_template('actividad_form.html',
                                   accion='nueva', instructores=instructores_lista)

        if cupo_maximo <= 0:
            flash('El cupo maximo debe ser mayor a cero.', 'warning')
            return render_template('actividad_form.html',
                                   accion='nueva', instructores=instructores_lista)

        cur.execute("""
            INSERT INTO actividades
              (instructor_id, nombre, descripcion, dia_semana,
               hora_inicio, hora_fin, cupo_maximo, sala)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            request.form['instructor_id'],
            request.form['nombre'].strip(),
            request.form.get('descripcion', ''),
            request.form['dia_semana'],
            hora_inicio,
            hora_fin,
            cupo_maximo,
            request.form.get('sala', 'Sala principal')
        ))
        mysql.connection.commit()
        flash('Actividad creada.', 'success')
        return redirect(url_for('actividades'))

    return render_template('actividad_form.html',
                           accion='nueva', instructores=instructores_lista)


@app.route('/actividades/editar/<int:aid>', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def actividad_editar(aid):
    cur = get_cursor()
    sincronizar_cupos_actividades()
    cur.execute("SELECT * FROM actividades WHERE id = %s", (aid,))
    actividad = cur.fetchone()
    if not actividad:
        flash('Actividad no encontrada.', 'warning')
        return redirect(url_for('actividades'))

    cur.execute("SELECT id, nombre FROM instructores WHERE estado = 'activo'")
    instructores_lista = cur.fetchall()

    if request.method == 'POST':
        hora_inicio = request.form['hora_inicio']
        hora_fin = request.form['hora_fin']
        cupo_maximo = int(request.form.get('cupo_maximo', actividad['cupo_maximo']) or actividad['cupo_maximo'])

        if hora_inicio >= hora_fin:
            flash('La hora de fin debe ser posterior a la hora de inicio.', 'warning')
            return render_template('actividad_form.html',
                                   accion='editar', actividad=actividad,
                                   instructores=instructores_lista)

        if cupo_maximo < actividad['cupo_actual']:
            flash('El cupo maximo no puede ser menor al numero actual de inscritos.', 'warning')
            return render_template('actividad_form.html',
                                   accion='editar', actividad=actividad,
                                   instructores=instructores_lista)

        cur.execute("""
            UPDATE actividades
            SET instructor_id=%s, nombre=%s, descripcion=%s,
                dia_semana=%s, hora_inicio=%s, hora_fin=%s,
                cupo_maximo=%s, sala=%s, estado=%s
            WHERE id=%s
        """, (
            request.form['instructor_id'],
            request.form['nombre'].strip(),
            request.form.get('descripcion', ''),
            request.form['dia_semana'],
            hora_inicio,
            hora_fin,
            cupo_maximo,
            request.form.get('sala', 'Sala principal'),
            request.form.get('estado', 'activa'),
            aid
        ))
        mysql.connection.commit()
        flash('Actividad actualizada.', 'success')
        return redirect(url_for('actividades'))

    return render_template('actividad_form.html',
                           accion='editar', actividad=actividad,
                           instructores=instructores_lista)


@app.route('/actividades/eliminar/<int:aid>', methods=['POST'])
@login_requerido
@solo_admin
def actividad_eliminar(aid):
    cur = get_cursor()
    cur.execute("""
        SELECT COUNT(*) AS total
        FROM inscripciones
        WHERE actividad_id = %s AND estado = 'activa'
    """, (aid,))
    if cur.fetchone()['total']:
        flash('No puedes eliminar una actividad con inscripciones activas.', 'warning')
        return redirect(url_for('actividades'))

    cur.execute("DELETE FROM actividades WHERE id = %s", (aid,))
    mysql.connection.commit()
    flash('Actividad eliminada.', 'success')
    return redirect(url_for('actividades'))


# ============================================================
#  MAQUINAS
# ============================================================

@app.route('/maquinas')
@login_requerido
@solo_admin
def maquinas():
    cur = get_cursor()
    cur.execute("SELECT * FROM maquinas ORDER BY nombre")
    lista = cur.fetchall()

    cur.execute("SELECT * FROM mantenimientos ORDER BY fecha DESC LIMIT 10")
    historial = cur.fetchall()

    return render_template('maquinas.html', maquinas=lista, historial=historial)


@app.route('/maquinas/nueva', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def maquina_nueva():
    if request.method == 'POST':
        nombre = request.form['nombre'].strip()
        tipo = request.form['tipo'].strip()
        marca = request.form.get('marca', '').strip()
        fecha_compra = request.form.get('fecha_compra') or None
        estado = request.form.get('estado', 'activa')
        horas_uso = request.form.get('horas_uso', 0)
        ultimo_mantenimiento = request.form.get('ultimo_mantenimiento') or None
        ubicacion = request.form.get('ubicacion', 'Area principal').strip()
        observaciones = request.form.get('observaciones', '').strip()

        error_validacion = validar_datos_maquina(nombre, tipo, marca, estado, horas_uso, ubicacion)
        if error_validacion:
            flash(error_validacion, 'warning')
            return render_template('maquina_form.html', accion='nueva')

        cur = get_cursor()
        cur.execute("""
            INSERT INTO maquinas
              (nombre, tipo, marca, fecha_compra, estado, horas_uso,
               ultimo_mantenimiento, ubicacion, observaciones)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            nombre,
            tipo,
            marca,
            fecha_compra,
            estado,
            horas_uso,
            ultimo_mantenimiento,
            ubicacion,
            observaciones
        ))
        mysql.connection.commit()
        flash('Maquina registrada.', 'success')
        return redirect(url_for('maquinas'))

    return render_template('maquina_form.html', accion='nueva')


@app.route('/maquinas/editar/<int:mqid>', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def maquina_editar(mqid):
    cur = get_cursor()
    cur.execute("SELECT * FROM maquinas WHERE id = %s", (mqid,))
    maquina = cur.fetchone()
    if not maquina:
        flash('Maquina no encontrada.', 'warning')
        return redirect(url_for('maquinas'))

    if request.method == 'POST':
        nombre = request.form['nombre'].strip()
        tipo = request.form['tipo'].strip()
        marca = request.form.get('marca', '').strip()
        fecha_compra = request.form.get('fecha_compra') or None
        estado = request.form.get('estado', 'activa')
        horas_uso = request.form.get('horas_uso', 0)
        ultimo_mantenimiento = request.form.get('ultimo_mantenimiento') or None
        ubicacion = request.form.get('ubicacion', 'Area principal').strip()
        observaciones = request.form.get('observaciones', '').strip()

        error_validacion = validar_datos_maquina(nombre, tipo, marca, estado, horas_uso, ubicacion)
        if error_validacion:
            flash(error_validacion, 'warning')
            maquina.update({
                'nombre': nombre,
                'tipo': tipo,
                'marca': marca,
                'fecha_compra': fecha_compra,
                'estado': estado,
                'horas_uso': horas_uso,
                'ultimo_mantenimiento': ultimo_mantenimiento,
                'ubicacion': ubicacion,
                'observaciones': observaciones,
            })
            return render_template('maquina_form.html', accion='editar', maquina=maquina)

        cur.execute("""
            UPDATE maquinas
            SET nombre=%s, tipo=%s, marca=%s, fecha_compra=%s,
                estado=%s, horas_uso=%s, ultimo_mantenimiento=%s,
                ubicacion=%s, observaciones=%s
            WHERE id=%s
        """, (
            nombre,
            tipo,
            marca,
            fecha_compra,
            estado,
            horas_uso,
            ultimo_mantenimiento,
            ubicacion,
            observaciones,
            mqid
        ))
        mysql.connection.commit()
        flash('Maquina actualizada.', 'success')
        return redirect(url_for('maquinas'))


    return render_template('maquina_form.html', accion='editar', maquina=maquina)


@app.route('/maquinas/eliminar/<int:mqid>', methods=['POST'])
@login_requerido
@solo_admin
def maquina_eliminar(mqid):
    cur = get_cursor()
    cur.execute("DELETE FROM maquinas WHERE id = %s", (mqid,))
    mysql.connection.commit()
    flash('Maquina eliminada.', 'success')
    return redirect(url_for('maquinas'))


# ============================================================
#  MEMBRESIAS Y PAGOS
# ============================================================

@app.route('/membresias')
@login_requerido
@solo_admin
def membresias():
    actualizar_membresias_vencidas()
    cur = get_cursor()
    cur.execute("""
        SELECT mem.*, mi.nombre_completo,
               DATEDIFF(mem.fecha_fin, CURDATE()) AS dias_restantes
        FROM membresias mem
        JOIN miembros mi ON mi.id = mem.miembro_id
        WHERE mem.estado = 'activa'
          AND mem.fecha_fin >= CURDATE()
        ORDER BY mem.fecha_fin ASC
    """)
    lista = cur.fetchall()
    cur.execute("""
        SELECT mem.*, mi.nombre_completo,
               DATEDIFF(mem.fecha_fin, CURDATE()) AS dias_restantes
        FROM membresias mem
        JOIN miembros mi ON mi.id = mem.miembro_id
        WHERE mem.estado <> 'activa'
           OR mem.fecha_fin < CURDATE()
        ORDER BY mem.fecha_fin DESC
        LIMIT 20
    """)
    historial = cur.fetchall()
    cur.execute("""
        SELECT mi.id, mi.nombre_completo, u.correo, mi.objetivo_fitness, mi.fecha_registro
        FROM miembros mi
        JOIN usuarios u ON u.id = mi.usuario_id
        LEFT JOIN membresias mem
               ON mem.miembro_id = mi.id
              AND mem.estado = 'activa'
              AND mem.fecha_fin >= CURDATE()
        WHERE mi.estado = 'activo'
          AND u.activo = 1
          AND mem.id IS NULL
        ORDER BY mi.nombre_completo
    """)
    pendientes_pago = cur.fetchall()
    return render_template('membresias.html',
                           membresias=lista,
                           historial_membresias=historial,
                           pendientes_pago=pendientes_pago)


@app.route('/membresias/nueva', methods=['GET', 'POST'])
@login_requerido
@solo_admin
def membresia_nueva():
    actualizar_membresias_vencidas()
    cur = get_cursor()
    cur.execute("SELECT id, nombre_completo FROM miembros WHERE estado = 'activo'")
    miembros_lista = cur.fetchall()
    miembro_preseleccionado = request.args.get('miembro_id', type=int)
    fecha_inicio_default = date.today().isoformat()

    PRECIOS = {'mensual': 450.00, 'trimestral': 1100.00, 'anual': 3600.00}

    if request.method == 'POST':
        mid     = request.form.get('miembro_id', '').strip()
        tipo    = request.form.get('tipo', '').strip()
        inicio  = request.form.get('fecha_inicio', '').strip()
        monto   = PRECIOS.get(tipo, 450.00)
        miembro_preseleccionado = int(mid) if mid.isdigit() else None
        fecha_inicio_default = inicio

        if not mid.isdigit() or tipo not in PRECIOS:
            flash('Selecciona un miembro y un tipo de membresia validos.', 'warning')
            return render_template('membresia_form.html',
                                   miembros=miembros_lista, precios=PRECIOS,
                                   miembro_preseleccionado=miembro_preseleccionado,
                                   fecha_inicio_default=fecha_inicio_default)

        try:
            dt_inicio = datetime.strptime(inicio, '%Y-%m-%d').date()
            dt_fin = calcular_fecha_fin_membresia(dt_inicio, tipo)
        except ValueError:
            flash('La fecha o el tipo de membresia no son validos.', 'warning')
            return render_template('membresia_form.html',
                                   miembros=miembros_lista, precios=PRECIOS,
                                   miembro_preseleccionado=miembro_preseleccionado,
                                   fecha_inicio_default=fecha_inicio_default)

        cur.execute("""
            SELECT id FROM membresias
            WHERE miembro_id = %s
              AND estado = 'activa'
              AND fecha_fin >= %s
            LIMIT 1
        """, (mid, dt_inicio))
        if cur.fetchone():
            flash('Ese miembro ya tiene una membresia activa vigente.', 'warning')
            return render_template('membresia_form.html',
                                   miembros=miembros_lista, precios=PRECIOS,
                                   miembro_preseleccionado=miembro_preseleccionado,
                                   fecha_inicio_default=fecha_inicio_default)

        try:
            cur.execute("START TRANSACTION")
            cur.execute("""
                INSERT INTO membresias (miembro_id, tipo, fecha_inicio, fecha_fin, monto, estado)
                VALUES (%s, %s, %s, %s, %s, 'activa')
            """, (mid, tipo, dt_inicio, dt_fin, monto))
            mem_id = cur.lastrowid

            cur.execute("""
                INSERT INTO pagos (membresia_id, monto, metodo, estado)
                VALUES (%s, %s, %s, 'completado')
            """, (mem_id, monto, request.form.get('metodo', 'efectivo')))

            mysql.connection.commit()
        except pymysql.MySQLError:
            mysql.connection.rollback()
            flash('No se pudo registrar la membresia. Intenta nuevamente.', 'danger')
            return render_template('membresia_form.html',
                                   miembros=miembros_lista, precios=PRECIOS,
                                   miembro_preseleccionado=miembro_preseleccionado,
                                   fecha_inicio_default=fecha_inicio_default)

        flash('Membresia y pago registrados.', 'success')
        return redirect(url_for('membresias'))

    return render_template('membresia_form.html',
                           miembros=miembros_lista, precios=PRECIOS,
                           miembro_preseleccionado=miembro_preseleccionado,
                           fecha_inicio_default=fecha_inicio_default)


@app.route('/pagos')
@login_requerido
@solo_admin
def pagos():
    cur = get_cursor()
    cur.execute("""
        SELECT p.*, mi.nombre_completo, mem.tipo AS tipo_membresia
        FROM pagos p
        JOIN membresias mem ON mem.id = p.membresia_id
        JOIN miembros mi ON mi.id = mem.miembro_id
        ORDER BY p.fecha_pago DESC
    """)
    lista = cur.fetchall()
    return render_template('pagos.html', pagos=lista)


# ============================================================
#  ALERTAS
# ============================================================

@app.route('/alertas')
@login_requerido
@solo_admin
def alertas_lista():
    cur = get_cursor()
    actualizar_membresias_vencidas()
    sincronizar_cupos_actividades()
    cur.execute("SELECT * FROM maquinas")
    maquinas_all = cur.fetchall()
    generar_alertas_mantenimiento(maquinas_all, mysql)
    generar_todas_alertas(mysql)
    cur.execute("SELECT * FROM alertas ORDER BY leida ASC, prioridad DESC, creada_en DESC")
    lista = cur.fetchall()
    return render_template('alertas.html', alertas=lista)


@app.route('/alertas/marcar-leida/<int:aid>', methods=['POST'])
@login_requerido
@solo_admin
def alerta_leida(aid):
    cur = get_cursor()
    cur.execute("SELECT tipo, referencia_id, entidad FROM alertas WHERE id = %s", (aid,))
    alerta = cur.fetchone()

    if alerta:
        cur.execute("""
            UPDATE alertas
            SET leida = 1
            WHERE id = %s
               OR (
                    tipo = %s
                AND referencia_id <=> %s
                AND entidad = %s
               )
        """, (aid, alerta['tipo'], alerta['referencia_id'], alerta['entidad']))
    mysql.connection.commit()
    return redirect(url_for('alertas_lista'))


@app.route('/alertas/marcar-todas', methods=['POST'])
@login_requerido
@solo_admin
def alertas_todas_leidas():
    cur = get_cursor()
    cur.execute("UPDATE alertas SET leida = 1")
    mysql.connection.commit()
    flash('Todas las alertas marcadas como leidas.', 'success')
    return redirect(url_for('alertas_lista'))


# ============================================================
#  PANEL DE USUARIO
# ============================================================

@app.route('/mi-panel')
@login_requerido
def usuario_panel():
    uid = session['usuario_id']
    actualizar_membresias_vencidas()
    sincronizar_cupos_actividades()
    cur = get_cursor()

    # Datos del miembro
    cur.execute("""
        SELECT m.*, u.correo FROM miembros m
        JOIN usuarios u ON u.id = m.usuario_id
        WHERE u.id = %s
    """, (uid,))
    miembro = cur.fetchone()

    if not miembro:
        flash('No tienes perfil de miembro aun. Contacta al administrador.', 'warning')
        return render_template('usuario_panel.html', miembro=None)

    mid = miembro['id']

    # Membresia activa
    cur.execute("""
        SELECT *, DATEDIFF(fecha_fin, CURDATE()) AS dias_restantes
        FROM membresias
        WHERE miembro_id = %s
          AND estado = 'activa'
          AND fecha_fin >= CURDATE()
        ORDER BY fecha_fin DESC LIMIT 1
    """, (mid,))
    membresia = cur.fetchone()

    # Clases inscritas
    cur.execute("""
        SELECT a.*, i.nombre AS instructor_nombre, ins.fecha_inscripcion
        FROM inscripciones ins
        JOIN actividades a ON a.id = ins.actividad_id
        JOIN instructores i ON i.id = a.instructor_id
        WHERE ins.miembro_id = %s AND ins.estado = 'activa'
    """, (mid,))
    clases_inscritas = cur.fetchall()
    ids_inscritas = [c['id'] for c in clases_inscritas]

    # Todas las clases disponibles (con cupo)
    cur.execute("""
        SELECT a.*, i.nombre AS instructor_nombre,
               (a.cupo_maximo - a.cupo_actual) AS lugares_disponibles
        FROM actividades a
        JOIN instructores i ON i.id = a.instructor_id
        WHERE a.estado = 'activa'
        ORDER BY a.dia_semana, a.hora_inicio
    """)
    todas_clases = cur.fetchall()

    # Recomendaciones personalizadas
    objetivo = miembro['objetivo_fitness']
    recomendaciones = recomendar_actividades(objetivo, todas_clases)
    explicacion     = explicar_recomendacion(objetivo)

    return render_template('usuario_panel.html',
        miembro=miembro,
        membresia=membresia,
        clases_inscritas=clases_inscritas,
        ids_inscritas=ids_inscritas,
        todas_clases=todas_clases,
        recomendaciones=recomendaciones,
        explicacion=explicacion,
    )


@app.route('/inscribirse/<int:aid>', methods=['POST'])
@login_requerido
def inscribirse(aid):
    uid = session['usuario_id']
    cur = get_cursor()
    sincronizar_cupos_actividades()

    cur.execute("SELECT id FROM miembros WHERE usuario_id = %s", (uid,))
    m = cur.fetchone()
    if not m:
        flash('No tienes perfil de miembro.', 'danger')
        return redirect(url_for('usuario_panel'))
    mid = m['id']

    try:
        cur.execute("START TRANSACTION")
        cur.execute("""
            SELECT id, nombre, cupo_maximo, cupo_actual, estado
            FROM actividades
            WHERE id = %s
            FOR UPDATE
        """, (aid,))
        act = cur.fetchone()

        if not act or act['estado'] != 'activa':
            mysql.connection.rollback()
            flash('Clase no encontrada o no disponible.', 'danger')
            return redirect(url_for('usuario_panel'))

        cur.execute("""
            SELECT id, estado FROM inscripciones
            WHERE miembro_id = %s AND actividad_id = %s
            LIMIT 1
        """, (mid, aid))
        inscripcion = cur.fetchone()

        if inscripcion and inscripcion['estado'] == 'activa':
            mysql.connection.rollback()
            flash('Ya estas inscrito en esa clase.', 'info')
            return redirect(url_for('usuario_panel'))

        if act['cupo_actual'] >= act['cupo_maximo']:
            mysql.connection.rollback()
            flash(f'La clase "{act["nombre"]}" esta llena. Intenta mas tarde.', 'warning')
            return redirect(url_for('usuario_panel'))

        if inscripcion and inscripcion['estado'] == 'cancelada':
            cur.execute("""
                UPDATE inscripciones
                SET estado = 'activa', fecha_inscripcion = NOW()
                WHERE id = %s
            """, (inscripcion['id'],))
        else:
            cur.execute("""
                INSERT INTO inscripciones (miembro_id, actividad_id, estado)
                VALUES (%s, %s, 'activa')
            """, (mid, aid))

        cur.execute("""
            UPDATE actividades
            SET cupo_actual = cupo_actual + 1
            WHERE id = %s
        """, (aid,))
        mysql.connection.commit()
    except pymysql.MySQLError:
        mysql.connection.rollback()
        flash('No se pudo completar la inscripcion. Intenta nuevamente.', 'danger')
        return redirect(url_for('usuario_panel'))

    flash(f'Te inscribiste a "{act["nombre"]}" correctamente.', 'success')
    return redirect(url_for('usuario_panel'))


@app.route('/cancelar-inscripcion/<int:aid>', methods=['POST'])
@login_requerido
def cancelar_inscripcion(aid):
    uid = session['usuario_id']
    cur = get_cursor()
    sincronizar_cupos_actividades()

    cur.execute("SELECT id FROM miembros WHERE usuario_id = %s", (uid,))
    m = cur.fetchone()
    if not m:
        return redirect(url_for('usuario_panel'))
    mid = m['id']

    try:
        cur.execute("START TRANSACTION")
        cur.execute("""
            SELECT id, nombre
            FROM actividades
            WHERE id = %s
            FOR UPDATE
        """, (aid,))
        actividad = cur.fetchone()

        if not actividad:
            mysql.connection.rollback()
            flash('Clase no encontrada.', 'warning')
            return redirect(url_for('usuario_panel'))

        cur.execute("""
            SELECT id
            FROM inscripciones
            WHERE miembro_id = %s AND actividad_id = %s AND estado = 'activa'
            LIMIT 1
        """, (mid, aid))
        inscripcion = cur.fetchone()

        if not inscripcion:
            mysql.connection.rollback()
            flash('No tienes una inscripcion activa en esa clase.', 'info')
            return redirect(url_for('usuario_panel'))

        cur.execute("""
            UPDATE inscripciones
            SET estado = 'cancelada'
            WHERE id = %s
        """, (inscripcion['id'],))
        cur.execute("""
            UPDATE actividades
            SET cupo_actual = GREATEST(cupo_actual - 1, 0)
            WHERE id = %s
        """, (aid,))
        mysql.connection.commit()
    except pymysql.MySQLError:
        mysql.connection.rollback()
        flash('No se pudo cancelar la inscripcion. Intenta nuevamente.', 'danger')
        return redirect(url_for('usuario_panel'))

    flash('Inscripcion cancelada.', 'info')
    return redirect(url_for('usuario_panel'))


# ============================================================
#  API JSON - para Chart.js en el dashboard
# ============================================================

@app.route('/api/alertas')
@login_requerido
@solo_admin
def api_alertas():
    cur = get_cursor()
    cur.execute("SELECT COUNT(*) AS total FROM alertas WHERE leida = 0")
    return jsonify(cur.fetchone())


# ============================================================
#  MANEJO DE ERRORES
# ============================================================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('error.html', codigo=404,
                           mensaje='Pagina no encontrada'), 404

@app.errorhandler(403)
def forbidden(e):
    return render_template('error.html', codigo=403,
                           mensaje='Acceso no autorizado'), 403

@app.errorhandler(500)
def internal_error(e):
    return render_template('error.html', codigo=500,
                           mensaje='Error interno del servidor'), 500


# ============================================================
#  PUNTO DE ENTRADA
# ============================================================

if __name__ == '__main__':
    app.run(debug=Config.DEBUG)
