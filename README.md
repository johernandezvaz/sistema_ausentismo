# Dashboard de Asistencia

Ausentismo de planta por persona, departamento y tipo, en días y en porcentaje. Django 5.2 + PostgreSQL; funciona sin internet.

## Instalación (Windows)

Requiere Python 3.12 o superior y PostgreSQL.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Edita `.env` con la conexión y una `SECRET_KEY` propia. Si el valor lleva comillas, no dejes espacios después de la comilla de cierre. Después:

```powershell
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py createsuperuser
```

## Datos demo (opcional)

```powershell
.venv\Scripts\python manage.py seed_demo
```

Crea 6 departamentos, 3 turnos, 120 empleados, 6 meses de incidencias y los usuarios `demo_admin`, `demo_supervisor` y `demo_consulta`. La contraseña es `demo-asistencia`, o la que indiques con `--password`. Úsalo solo en una base de pruebas: no lo corras en la base real.

## Correr

Desarrollo (`DEBUG=True`):

```powershell
.venv\Scripts\python manage.py runserver
```

Producción (`DEBUG=False` y el nombre o IP del servidor en `ALLOWED_HOSTS`):

```powershell
.venv\Scripts\python manage.py collectstatic --noinput
.venv\Scripts\python serve.py
```

La aplicación corre en el puerto 4565: `runserver` lo usa si no indicas otro (http://127.0.0.1:4565/) y `serve.py` usa waitress en ese puerto; se cambia con las variables `HOST` y `PORT`.

## Pruebas

```powershell
.venv\Scripts\python manage.py test
```

El usuario de PostgreSQL necesita permiso `CREATEDB`.

## Puesta en marcha

1. Carga los turnos y las áreas que definió RH (se puede repetir; no modifica lo que ya existe):
   ```
   .venv\Scripts\python manage.py cargar_catalogos_rh
   ```
2. En **Catálogos**: configuración (límites del semáforo, si los periodos se cortan a hoy) y días inhábiles, incluidos los festivos.
3. En **Importar** (solo super admin), sube la lista maestra de RH tal como viene. Indica la fecha de inicio para quienes no traen fecha de ingreso: su ausentismo se mide desde ese día.

Los tipos de ausentismo usan la numeración de RH. Retardo, permiso por horas (PH) y día festivo se registran, pero no cuentan como ausentismo. Los departamentos de RH se agrupan en áreas según `AREAS_RH` en `asistencia/services/importacion.py`; el texto original queda como puesto.

## Usuarios y roles

| Rol | Puede |
|---|---|
| Super admin | Todo; es el único que crea usuarios e importa datos |
| Admin (RH) | Ver y capturar todo, reportes y catálogos |
| Supervisor | Ver y capturar solo sus departamentos |
| Consulta | Ver todo y descargar reportes |

El super admin es la cuenta creada con `createsuperuser`. Los demás usuarios se crean en **Usuarios**: el sistema genera una contraseña temporal que se muestra una sola vez y que la persona debe cambiar al entrar. Desde ahí también se restablece una contraseña olvidada.

## Cómo se calcula

- **Días programados:** los días del turno vigente en cada fecha, menos los inhábiles, entre el ingreso y la baja (inclusive). Sin turno se usan los días de la configuración.
- **% de ausentismo:** días de ausencia / días programados × 100. Solo suman los tipos marcados como ausentismo, o el tipo filtrado.
- **Cambio de departamento o turno:** se guarda un historial con la fecha del cambio. Cada ausencia cuenta en el departamento donde ocurrió.
- Si cambia un día inhábil, un turno o una baja, los días de las incidencias afectadas se recalculan. Si un horario cambia a partir de cierta fecha, crea otro turno y reasigna a los empleados en lugar de editar el existente.

## Estructura

- `asistencia/services/`: lógica de negocio (cálculo, calendario, captura, importación y reporte).
- `asistencia/views/`, `forms/`, `templatetags/`: capa web.
- `templates/`, `static/`, `public/`: interfaz, según `design/DESIGN.md`.

Para adaptar la importación a otro formato, como Namex, agrega los alias de columna en `COLUMNAS`, dentro de `services/importacion.py`.
