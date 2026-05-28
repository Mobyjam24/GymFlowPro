-- ============================================================
--  GymFlow Pro — Base de datos MySQL
--  Archivo: schema.sql
--  Descripción: Esquema completo + datos de prueba
-- ============================================================

CREATE DATABASE IF NOT EXISTS gymflow_pro
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE gymflow_pro;

-- ============================================================
-- TABLA: usuarios
-- Almacena credenciales y rol de acceso al sistema
-- ============================================================
CREATE TABLE usuarios (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    nombre          VARCHAR(100) NOT NULL,
    correo          VARCHAR(120) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    rol             ENUM('admin', 'usuario') NOT NULL DEFAULT 'usuario',
    activo          TINYINT(1) NOT NULL DEFAULT 1,
    fecha_registro  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: miembros
-- Perfil extendido del usuario cliente del gimnasio
-- ============================================================
CREATE TABLE miembros (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id       INT NOT NULL,
    nombre_completo  VARCHAR(150) NOT NULL,
    edad             TINYINT UNSIGNED NOT NULL,
    sexo             ENUM('masculino', 'femenino', 'otro') NOT NULL,
    telefono         VARCHAR(20),
    objetivo_fitness ENUM('bajar_peso', 'ganar_musculo', 'resistencia', 'salud_general') NOT NULL,
    estado           ENUM('activo', 'inactivo', 'suspendido') NOT NULL DEFAULT 'activo',
    fecha_registro   DATE NOT NULL,
    foto_url         VARCHAR(255) DEFAULT NULL,
    CONSTRAINT fk_miembro_usuario FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: instructores
-- Personal que imparte clases en el gimnasio
-- ============================================================
CREATE TABLE instructores (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    nombre           VARCHAR(150) NOT NULL,
    especialidad     VARCHAR(100) NOT NULL,
    telefono         VARCHAR(20),
    correo           VARCHAR(120) UNIQUE,
    experiencia_anos TINYINT UNSIGNED NOT NULL DEFAULT 0,
    estado           ENUM('activo', 'inactivo', 'vacaciones') NOT NULL DEFAULT 'activo',
    fecha_ingreso    DATE NOT NULL
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: actividades
-- Clases disponibles en el gimnasio
-- ============================================================
CREATE TABLE actividades (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    instructor_id  INT NOT NULL,
    nombre         VARCHAR(100) NOT NULL,
    descripcion    TEXT,
    dia_semana     ENUM('lunes','martes','miercoles','jueves','viernes','sabado','domingo') NOT NULL,
    hora_inicio    TIME NOT NULL,
    hora_fin       TIME NOT NULL,
    cupo_maximo    TINYINT UNSIGNED NOT NULL DEFAULT 20,
    cupo_actual    TINYINT UNSIGNED NOT NULL DEFAULT 0,
    estado         ENUM('activa', 'cancelada', 'suspendida') NOT NULL DEFAULT 'activa',
    sala           VARCHAR(50) DEFAULT 'Sala principal',
    CONSTRAINT fk_actividad_instructor FOREIGN KEY (instructor_id)
        REFERENCES instructores(id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: inscripciones
-- Relación miembro ↔ actividad
-- ============================================================
CREATE TABLE inscripciones (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    miembro_id        INT NOT NULL,
    actividad_id      INT NOT NULL,
    fecha_inscripcion DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado            ENUM('activa', 'cancelada') NOT NULL DEFAULT 'activa',
    CONSTRAINT fk_inscripcion_miembro   FOREIGN KEY (miembro_id)
        REFERENCES miembros(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_inscripcion_actividad FOREIGN KEY (actividad_id)
        REFERENCES actividades(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT uq_miembro_actividad UNIQUE (miembro_id, actividad_id)
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: maquinas
-- Inventario de equipos del gimnasio
-- ============================================================
CREATE TABLE maquinas (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    nombre              VARCHAR(120) NOT NULL,
    tipo                VARCHAR(80) NOT NULL,
    marca               VARCHAR(80),
    fecha_compra        DATE,
    estado              ENUM('activa', 'mantenimiento', 'fuera_de_servicio') NOT NULL DEFAULT 'activa',
    horas_uso           INT UNSIGNED NOT NULL DEFAULT 0,
    ultimo_mantenimiento DATE,
    ubicacion           VARCHAR(100) DEFAULT 'Área principal',
    observaciones       TEXT
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: mantenimientos
-- Historial de mantenimiento por máquina
-- ============================================================
CREATE TABLE mantenimientos (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    maquina_id   INT NOT NULL,
    fecha        DATE NOT NULL,
    tipo         ENUM('preventivo', 'correctivo', 'revision') NOT NULL,
    descripcion  TEXT,
    tecnico      VARCHAR(120),
    costo        DECIMAL(10,2) DEFAULT 0.00,
    resuelto     TINYINT(1) NOT NULL DEFAULT 1,
    CONSTRAINT fk_mantenimiento_maquina FOREIGN KEY (maquina_id)
        REFERENCES maquinas(id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: membresias
-- Suscripciones activas o históricas de cada miembro
-- ============================================================
CREATE TABLE membresias (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    miembro_id   INT NOT NULL,
    tipo         ENUM('mensual', 'trimestral', 'anual') NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin    DATE NOT NULL,
    monto        DECIMAL(10,2) NOT NULL,
    estado       ENUM('activa', 'vencida', 'cancelada') NOT NULL DEFAULT 'activa',
    CONSTRAINT fk_membresia_miembro FOREIGN KEY (miembro_id)
        REFERENCES miembros(id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: pagos
-- Registro de pagos asociados a membresías
-- ============================================================
CREATE TABLE pagos (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    membresia_id INT NOT NULL,
    fecha_pago   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    monto        DECIMAL(10,2) NOT NULL,
    metodo       ENUM('efectivo', 'tarjeta', 'transferencia') NOT NULL DEFAULT 'efectivo',
    estado       ENUM('completado', 'pendiente', 'rechazado') NOT NULL DEFAULT 'completado',
    referencia   VARCHAR(100),
    CONSTRAINT fk_pago_membresia FOREIGN KEY (membresia_id)
        REFERENCES membresias(id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- TABLA: alertas
-- Notificaciones generadas por los servicios inteligentes
-- ============================================================
CREATE TABLE alertas (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    tipo          ENUM(
                    'mantenimiento',
                    'membresia_vencimiento',
                    'clase_llena',
                    'pago_pendiente',
                    'maquina_fuera_servicio',
                    'alta_demanda',
                    'usuario_inactivo'
                  ) NOT NULL,
    mensaje       VARCHAR(255) NOT NULL,
    referencia_id INT DEFAULT NULL,
    entidad       ENUM('maquina', 'miembro', 'actividad', 'membresia', 'general') DEFAULT 'general',
    prioridad     ENUM('alta', 'media', 'baja') NOT NULL DEFAULT 'media',
    leida         TINYINT(1) NOT NULL DEFAULT 0,
    creada_en     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;


-- ============================================================
--  DATOS DE PRUEBA
-- ============================================================

-- ---- Usuarios -----------------------------------------------
-- Contraseñas hasheadas con werkzeug (generate_password_hash)
-- admin123  → hash de ejemplo (se regenera al arrancar el seed)
-- user123   → hash de ejemplo
INSERT INTO usuarios (nombre, correo, password_hash, rol) VALUES
('Administrador GymFlow', 'admin@gymflow.com',
 'scrypt:32768:8:1$DscFzRzbgsfiVBhs$2fdc47446e973bd3a7ae291d2f6ab636e2e949203f1df00fd8a10121820513717a7ec13ba60546322fe15a7b808e2d633ac0e68cddf4b24faa5f7be2a50ecc75',
 'admin'),
('Carlos Mendoza',  'carlos@mail.com',
 'scrypt:32768:8:1$54IkbYAlZmB7J53M$f9c6f0ac7881184bd7aeac0409b28970a57c1c09fc80baa0e8666d7ffab4a09d372328a79b06110ad13ea6b6f36b25058ada2dff1f840d4d1bc8243c2f6921b6',
 'usuario'),
('Sofía Ramírez',   'sofia@mail.com',
 'scrypt:32768:8:1$54IkbYAlZmB7J53M$f9c6f0ac7881184bd7aeac0409b28970a57c1c09fc80baa0e8666d7ffab4a09d372328a79b06110ad13ea6b6f36b25058ada2dff1f840d4d1bc8243c2f6921b6',
 'usuario'),
('Diego Herrera',   'diego@mail.com',
 'scrypt:32768:8:1$54IkbYAlZmB7J53M$f9c6f0ac7881184bd7aeac0409b28970a57c1c09fc80baa0e8666d7ffab4a09d372328a79b06110ad13ea6b6f36b25058ada2dff1f840d4d1bc8243c2f6921b6',
 'usuario'),
('Valentina Cruz',  'vale@mail.com',
 'scrypt:32768:8:1$54IkbYAlZmB7J53M$f9c6f0ac7881184bd7aeac0409b28970a57c1c09fc80baa0e8666d7ffab4a09d372328a79b06110ad13ea6b6f36b25058ada2dff1f840d4d1bc8243c2f6921b6',
 'usuario'),
('Andrés Jiménez',  'andres@mail.com',
 'scrypt:32768:8:1$54IkbYAlZmB7J53M$f9c6f0ac7881184bd7aeac0409b28970a57c1c09fc80baa0e8666d7ffab4a09d372328a79b06110ad13ea6b6f36b25058ada2dff1f840d4d1bc8243c2f6921b6',
 'usuario');

-- ---- Instructores -------------------------------------------
INSERT INTO instructores (nombre, especialidad, telefono, correo, experiencia_anos, estado, fecha_ingreso) VALUES
('Laura Vega',        'Yoga y Pilates',          '5501010001', 'laura@gymflow.com',   5, 'activo',    '2020-03-15'),
('Ricardo Torres',    'Crossfit y Funcional',    '5501010002', 'ricardo@gymflow.com', 8, 'activo',    '2019-06-01'),
('Mariana López',     'Spinning y Cardio',       '5501010003', 'mariana@gymflow.com', 4, 'activo',    '2021-01-10'),
('Fernanda Castillo', 'Zumba y Aerobics',        '5501010004', 'fernanda@gymflow.com',6, 'activo',    '2020-08-20'),
('Javier Morales',    'Pesas y Musculación',     '5501010005', 'javier@gymflow.com',  10,'activo',    '2018-02-05'),
('Gabriela Ruiz',     'Funcional y HIIT',        '5501010006', 'gabriela@gymflow.com', 3, 'vacaciones','2022-04-12');

-- ---- Miembros -----------------------------------------------
INSERT INTO miembros (usuario_id, nombre_completo, edad, sexo, telefono, objetivo_fitness, estado, fecha_registro) VALUES
(2, 'Carlos Mendoza',  28, 'masculino', '5510010001', 'ganar_musculo',  'activo',   '2026-01-10'),
(3, 'Sofía Ramírez',   24, 'femenino',  '5510010002', 'bajar_peso',     'activo',   '2026-02-14'),
(4, 'Diego Herrera',   32, 'masculino', '5510010003', 'resistencia',    'activo',   '2026-03-01'),
(5, 'Valentina Cruz',  27, 'femenino',  '5510010004', 'salud_general',  'activo',   '2026-04-22'),
(6, 'Andrés Jiménez',  35, 'masculino', '5510010005', 'bajar_peso',     'inactivo', '2023-11-05');

-- ---- Actividades --------------------------------------------
INSERT INTO actividades (instructor_id, nombre, descripcion, dia_semana, hora_inicio, hora_fin, cupo_maximo, cupo_actual, estado, sala) VALUES
-- cupo_actual está sincronizado con las inscripciones activas insertadas más abajo.
(5, 'Pesas',     'Entrenamiento con pesas libres y máquinas',       'lunes',     '07:00', '08:00', 15, 1, 'activa', 'Sala de pesas'),
(3, 'Spinning',  'Ciclismo de interior de alta intensidad',          'martes',    '08:00', '09:00',  2, 2, 'activa', 'Sala spinning'),
(2, 'Crossfit',  'Entrenamiento funcional de alta intensidad',       'miercoles', '07:00', '08:30',  1, 1, 'activa', 'Área crossfit'),
(1, 'Yoga',      'Yoga para todos los niveles, enfoque en mente',    'jueves',    '09:00', '10:00', 18, 1, 'activa', 'Sala tranquila'),
(4, 'Zumba',     'Baile fitness con ritmos latinos',                 'viernes',   '18:00', '19:00', 25, 1, 'activa', 'Sala principal'),
(6, 'Funcional', 'Circuito funcional completo con peso corporal',    'sabado',    '08:00', '09:00', 16, 0, 'activa', 'Área funcional'),
(3, 'Cardio',    'Sesión de cardio mixto en cinta y elíptica',       'lunes',     '18:00', '19:00', 20, 1, 'activa', 'Sala cardio'),
(2, 'Crossfit',  'Crossfit avanzado viernes',                        'viernes',   '07:00', '08:30', 10, 1, 'activa', 'Área crossfit'),
(1, 'Pilates',   'Pilates mat para core y flexibilidad',             'miercoles', '10:00', '11:00', 15, 1, 'activa', 'Sala tranquila'),
(5, 'Pesas',     'Pesas noche, enfoque en tren superior',            'jueves',    '19:00', '20:00', 15, 0, 'activa', 'Sala de pesas');

-- ---- Inscripciones ------------------------------------------
INSERT INTO inscripciones (miembro_id, actividad_id, fecha_inscripcion, estado) VALUES
(1, 1, '2026-05-20 09:00:00', 'activa'),
(1, 3, '2026-05-20 09:05:00', 'activa'),
(2, 2, '2026-05-21 10:00:00', 'activa'),
(2, 5, '2026-05-21 10:05:00', 'activa'),
(2, 7, '2026-05-22 11:00:00', 'activa'),
(3, 2, '2026-05-22 08:00:00', 'activa'),
(3, 8, '2026-05-23 08:10:00', 'activa'),
(4, 4, '2026-05-23 07:30:00', 'activa'),
(4, 9, '2026-05-24 07:35:00', 'activa');

-- ---- Máquinas -----------------------------------------------
INSERT INTO maquinas (nombre, tipo, marca, fecha_compra, estado, horas_uso, ultimo_mantenimiento, ubicacion, observaciones) VALUES
('Cinta de Correr 1',    'Cardio',      'LifeFitness', '2021-03-10', 'activa',           980, '2026-03-01', 'Sala cardio',     NULL),
('Cinta de Correr 2',    'Cardio',      'LifeFitness', '2021-03-10', 'mantenimiento',    540, '2026-02-15', 'Sala cardio',     'Banda desgastada'),
('Elíptica 1',           'Cardio',      'Technogym',   '2020-06-01', 'activa',           620, '2026-04-10', 'Sala cardio',     NULL),
('Elíptica 2',           'Cardio',      'Technogym',   '2020-06-01', 'fuera_de_servicio',900, '2024-11-20', 'Sala cardio',     'Motor quemado, en espera de refacción'),
('Bicicleta Spinning 1', 'Spinning',    'Keiser',       '2022-01-15', 'activa',           310, '2026-04-01', 'Sala spinning',   NULL),
('Bicicleta Spinning 2', 'Spinning',    'Keiser',       '2022-01-15', 'activa',           290, '2026-04-01', 'Sala spinning',   NULL),
('Multiestación',        'Fuerza',      'Hammer',       '2019-09-20', 'activa',           1200,'2026-02-05', 'Sala de pesas',   'Requiere lubricación en poleas'),
('Rack de Sentadillas',  'Fuerza',      'Rogue',        '2020-02-28', 'activa',           870, '2026-04-20', 'Sala de pesas',   NULL),
('Press de Banca',       'Fuerza',      'Rogue',        '2020-02-28', 'activa',           760, '2026-04-20', 'Sala de pesas',   NULL),
('Remo Indoor',          'Cardio',      'Concept2',     '2021-11-10', 'activa',           430, '2026-03-28', 'Área crossfit',   NULL),
('TRX Funcional',        'Funcional',   'TRX',          '2023-04-05', 'activa',           210, '2026-04-15', 'Área funcional',  NULL),
('Battle Ropes',         'Funcional',   'Generic',      '2022-07-12', 'fuera_de_servicio',500, '2024-10-10', 'Área funcional',  'Cuerdas rotas, reposición en trámite');

-- ---- Mantenimientos -----------------------------------------
INSERT INTO mantenimientos (maquina_id, fecha, tipo, descripcion, tecnico, costo, resuelto) VALUES
(1, '2026-03-01', 'preventivo', 'Lubricación de banda y revisión motor',     'Técnico Solano',  350.00, 1),
(2, '2026-02-15', 'correctivo', 'Reemplazo parcial de banda desgastada',     'Técnico Solano',  800.00, 0),
(4, '2024-11-20', 'correctivo', 'Diagnóstico motor, pendiente refacción',    'TechGym SA',     1200.00, 0),
(7, '2026-02-05', 'preventivo', 'Revisión de poleas y ajuste de pesos',      'Técnico Solano',  200.00, 1),
(3, '2026-04-10', 'revision',   'Revisión general sin anomalías',            'Técnico Solano',   80.00, 1),
(12,'2024-10-10', 'correctivo', 'Cuerdas rotas, se ordenaron repuestos',     'Proveedor TRX',   450.00, 0);

-- ---- Membresías ---------------------------------------------
INSERT INTO membresias (miembro_id, tipo, fecha_inicio, fecha_fin, monto, estado) VALUES
(1, 'mensual',     '2026-05-01', '2026-05-31',  450.00, 'activa'),
(2, 'trimestral',  '2026-04-01', '2026-06-30', 1100.00, 'activa'),
(3, 'anual',       '2026-01-01', '2026-12-31', 3600.00, 'activa'),
(4, 'mensual',     '2026-05-20', '2026-06-19',  450.00, 'activa'),
(5, 'mensual',     '2024-11-01', '2024-11-30',  450.00, 'vencida');

-- ---- Pagos --------------------------------------------------
INSERT INTO pagos (membresia_id, fecha_pago, monto, metodo, estado, referencia) VALUES
(1, '2026-05-01 10:00:00',  450.00, 'tarjeta',      'completado', 'TXN-2026-001'),
(2, '2026-04-01 11:30:00', 1100.00, 'transferencia', 'completado', 'TXN-2026-002'),
(3, '2026-01-02 09:15:00', 3600.00, 'tarjeta',       'completado', 'TXN-2026-003'),
(4, '2026-05-20 16:00:00',  450.00, 'efectivo',      'completado', 'TXN-2026-004'),
(5, '2024-11-01 10:00:00',  450.00, 'efectivo',      'completado', 'TXN-2024-045');

-- ---- Alertas iniciales de ejemplo ---------------------------
INSERT INTO alertas (tipo, mensaje, referencia_id, entidad, prioridad, leida) VALUES
('maquina_fuera_servicio', 'Elíptica 2 está fuera de servicio. Motor dañado.',          4,  'maquina',  'alta',  0),
('mantenimiento',          'Cinta de Correr 2 lleva más de 90 días sin mantenimiento.', 2,  'maquina',  'alta',  0),
('mantenimiento',          'Multiestación supera 1000 horas de uso. Revisar.',          7,  'maquina',  'media', 0),
('membresia_vencimiento',  'La membresía de Andrés Jiménez venció en noviembre.',       5,  'miembro',  'media', 0),
('clase_llena',            'Crossfit del miércoles ha alcanzado su cupo máximo.',       3,  'actividad','media', 0),
('clase_llena',            'Spinning del martes ha alcanzado su cupo máximo.',          2,  'actividad','media', 0);

