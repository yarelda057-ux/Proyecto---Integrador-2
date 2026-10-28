# Aplicación web para Smart Fit Mall del Sur

Esta carpeta inicia la versión funcional acordada para Integrador II. Mantiene intacta la aplicación Java y el prototipo HTML existentes. La primera entrega cubre el acceso real del personal, un panel conectado a datos, el listado de riesgo y el registro de acciones de retención.

## Requisitos

- Python 3.12
- PostgreSQL 16 para el entorno del equipo (se permite SQLite local para una ejecución inicial rápida)

## Preparar en Windows

Desde esta carpeta, en PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Para probar primero con SQLite, no se requiere configuración adicional. Crear las tablas y el usuario administrador:

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo_data
python manage.py runserver
```

Abrir `http://127.0.0.1:8000/`. El comando `createsuperuser` solicita el correo y la contraseña; la cuenta queda con el rol Administrador. Desde `/admin/` se pueden crear las cuentas internas con sus roles.

## PostgreSQL 16

Definir estas variables de entorno antes de ejecutar `migrate` y el servidor:

```powershell
$env:DB_ENGINE = "postgresql"
$env:DB_NAME = "smartfit"
$env:DB_USER = "smartfit"
$env:DB_PASSWORD = "tu-clave-local"
$env:DB_HOST = "127.0.0.1"
$env:DB_PORT = "5432"
```

El archivo `.env.example` enumera las variables previstas; Django las lee desde el entorno para no guardar credenciales en el repositorio.

## Alcance de esta primera iteración

- El inicio de sesión usa la autenticación de Django y correo institucional.
- Solo existen cuentas del personal. Los socios son registros y no pueden iniciar sesión.
- El rol Retención puede consultar evaluaciones y registrar acciones; Administrador también puede administrar cuentas desde Django Admin.
- El panel muestra las últimas evaluaciones guardadas. El código no calcula predicciones: el compañero encargado del modelo podrá escribir `RiskEvaluation` en la base de datos en la siguiente integración.
- `seed_demo_data` crea socios y evaluaciones ficticias para recorrer las pantallas. No crea cuentas ni contraseñas de demostración.

## Módulos

- `apps.accounts`: identidad y roles del personal.
- `apps.members`: perfiles internos de socios.
- `apps.analytics`: resultados de evaluación de riesgo y consulta de la evaluación más reciente.
- `apps.retention`: listado priorizado e historial de acciones.
- `apps.dashboard`: indicadores para el panel.
