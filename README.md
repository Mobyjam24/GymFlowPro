# GymFlow Pro

Sistema web para administracion de gimnasio desarrollado con Python, Flask, MySQL, HTML, CSS, JavaScript, Bootstrap y Chart.js.

## Objetivo

GymFlow Pro permite administrar miembros, instructores, actividades, clases, maquinas, membresias, pagos y alertas operativas desde una plataforma tipo dashboard. El sistema maneja dos accesos principales:

- Administrador: gestiona la operacion completa del gimnasio.
- Usuario/miembro: consulta clases, membresia, inscripciones y recomendaciones.

## Funciones principales

- Login con sesiones y roles.
- Registro publico de miembros con aprobacion administrativa.
- Dashboard con indicadores, graficas y resumen de alertas.
- CRUD de miembros, instructores, actividades, maquinas, membresias y pagos.
- Control automatico de cupo en clases, con sincronizacion del cupo actual contra inscripciones activas.
- Alertas de mantenimiento, pagos, membresias, clases llenas y alta demanda.
- Recomendaciones de actividades segun objetivo fitness.
- Panel de usuario con clases disponibles e inscripciones.

## Estructura del proyecto

```text
GymFlowPro/
|-- app.py
|-- config.py
|-- crear_zip.ps1
|-- requirements.txt
|-- schema.sql
|-- README.md
|-- CREDENCIALES_DE_PRUEBA.txt
|-- DOCUMENTACION_PROYECTO.txt
|-- services/
|-- static/
`-- templates/
```

## Instalacion

1. Crear y activar entorno virtual.

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

2. Instalar dependencias.

```powershell
pip install -r requirements.txt
```

3. Crear la base de datos en MySQL ejecutando `schema.sql`.

4. Configurar conexion a MySQL con variables de entorno.

```powershell
$env:MYSQL_USER="root"
$env:MYSQL_PASSWORD="tu_password"
$env:MYSQL_DB="gymflow_pro"
```

No guardes tu contrasena personal de MySQL dentro de `config.py`.

5. Ejecutar la aplicacion.

```powershell
python app.py
```

6. Abrir en navegador.

```text
http://127.0.0.1:5000
```

## Credenciales Demo

Estas cuentas son datos de prueba creados por `schema.sql`.

```text
Administrador: admin@gymflow.com / admin123
Usuario:       carlos@mail.com / user123
```

## Flujo Principal

1. Un cliente se registra desde `/registro`.
2. La cuenta queda pendiente de aprobacion.
3. El administrador entra a `Miembros`.
4. El administrador aprueba al miembro.
5. El miembro queda pendiente de pago.
6. El administrador registra membresia y pago.
7. El usuario entra a su panel y puede inscribirse a clases.

## Logica Inteligente

- Mantenimiento: evalua maquinas por estado, horas de uso y tiempo sin mantenimiento.
- Recomendaciones: sugiere actividades segun el objetivo fitness del usuario.
- Alertas: genera avisos de mantenimiento, pagos pendientes, membresias por vencer, clases llenas, alta demanda y usuarios inactivos.
- Cupos: valida inscripciones para no superar el cupo maximo de cada clase y corrige cupos desfasados al cargar paneles.

## Pruebas Manuales Recomendadas

- Iniciar sesion como administrador.
- Revisar dashboard, graficas y alertas.
- Registrar un nuevo miembro desde el login.
- Aprobar el miembro desde el panel administrador.
- Registrar membresia y pago.
- Iniciar sesion como usuario.
- Inscribirse y cancelar inscripcion a una clase.
- Crear, editar y eliminar actividades, instructores y maquinas.

## Paquete Para Entrega

Para generar un zip limpio:

```powershell
Compress-Archive -Path app.py,config.py,requirements.txt,schema.sql,README.md,CREDENCIALES_DE_PRUEBA.txt,DOCUMENTACION_PROYECTO.txt,services,static,templates -DestinationPath GymFlowPro_V1.zip -Force
```

No incluir `.venv`, `__pycache__`, archivos `.pyc` ni datos personales.
