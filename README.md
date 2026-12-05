# AeroDK AI

Aplicación web educativa para explorar el entrenamiento de una red neuronal y estimar cambios en el semieje mayor de una órbita. Incluye un observatorio de entrenamiento, selección de datasets y modelos, telemetría orbital simulada y una visualización de trayectoria.

> **Alcance:** la demo de aula genera datos sintéticos con una aproximación de arrastre y usa relaciones orbitales simplificadas. La red predice Δa; la trayectoria y sus valores derivados son educativos, no efemérides ni predicciones operacionales.

## Recorrido por la aplicación

1. Inicia el proyecto y entra con tu cuenta local.
2. En **Entrenamiento**, elige un dataset y comienza una corrida, o usa el dataset sintético incluido en la demo.
3. Revisa las épocas, pérdida, gradientes, arquitectura, tiempos, particiones temporales y la comparación frente a una referencia de cambio cero.
4. En **Predicción**, selecciona el dataset y la versión del modelo, define las variables orbitales y ejecuta el cálculo.
5. Examina el cambio estimado, la trayectoria, la telemetría y las tablas de valores derivados.

## Capturas de pantalla

### Inicio

![Inicio de AeroDK AI con accesos a entrenamiento y predicción](docs/images/inicio.png)

### Selección de datos y estado del entrenamiento

![Pantalla de entrenamiento con selector de dataset y estado de la corrida](docs/images/entrenamiento.png)

### Observatorio de entrenamiento

![Red neuronal y curvas de aprendizaje y validación](docs/images/observatorio-entrenamiento.png)

### Trayectoria y telemetría orbital

![Visualización orbital con la posición simulada y la telemetría del satélite](docs/images/trayectoria-orbital.png)

## Requisitos

- Docker Desktop con Docker Compose v2.
- Git.
- Puertos locales `3000` y `8000` disponibles.

El proyecto está preparado para ejecutarse localmente. No necesitas configurar claves de servicios externos ni cargar un dataset para probar la demo. No uses los valores locales de Compose como configuración de producción.

## Instalación paso a paso

### 1. Clona el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd aerodk-ai
```

### 2. Inicia los servicios

No hace falta crear un archivo `.env` para la instalación de aula: Compose usa valores locales predeterminados.

```bash
docker compose up --build -d --wait
```

Esto inicia la aplicación web, la API de Django, PostgreSQL, Redis y el worker que ejecuta los entrenamientos.

### 3. Comprueba que estén disponibles

```bash
docker compose ps
curl http://127.0.0.1:8000/health/
```

La API responde `{"status":"ok","database":"ok"}` cuando Django puede consultar la base de datos. La interfaz está en [http://localhost:3000](http://localhost:3000).

### 4. Crea una cuenta administradora local

Si aún no tienes un superusuario local, crea uno para iniciar corridas de entrenamiento y preparar la demo:

```bash
docker compose exec backend python manage.py createsuperuser
```

Sigue las preguntas de la terminal y luego inicia sesión en la aplicación con esa cuenta. Así, los modelos que entrenes y las predicciones quedarán asociados al mismo usuario. Las credenciales se crean localmente y nunca se guardan en el repositorio.

## Preparar y usar la demostración

### 1. Genera el dataset y encola el entrenamiento de aula

Reemplaza `TU_USUARIO` por el usuario superadministrador creado en el paso anterior:

```bash
./scripts/classroom-demo.sh --username TU_USUARIO
```

El comando crea una muestra sintética determinista con 24 perfiles de satélite y 4.320 registros, y encola el entrenamiento. Tiene hasta 120 épocas y puede detenerse antes si la validación deja de mejorar. También puedes ejecutar el comando directamente si los servicios ya están activos:

```bash
docker compose exec backend python manage.py start_classroom_demo --username TU_USUARIO
```

### 2. Sigue el entrenamiento

Abre [http://localhost:3000/model-lab](http://localhost:3000/model-lab). La pantalla se actualiza mientras el worker entrena. Cuando la corrida termina, muestra el observatorio completo: arquitectura, época seleccionada, pérdida, gradiente, tiempos y métricas.

El perfil de aula usa una red densa `10 → 64 → 64 → 32 → 16 → 1`, Adam, regularización L2, recorte del gradiente y parada temprana. Las particiones respetan el orden temporal y purgan observaciones cuyo horizonte cruza el límite entre particiones. Las métricas de prueba se comparan con una referencia que predice Δa = 0; un skill negativo indica que la red no superó esa referencia.

También puedes elegir un dataset validado en **Entrenamiento** y presionar **Entrenar con este dataset** para comenzar otra corrida desde la interfaz.

### 3. Calcula una predicción

Abre [http://localhost:3000/predictions](http://localhost:3000/predictions):

1. Selecciona el dataset y la versión del modelo que quieras usar.
2. Abre **Ver o cambiar los valores de ejemplo** y revisa las variables de entrada.
3. Presiona **Calcular predicción**.
4. Consulta Δa, la trayectoria simulada, la altitud, la velocidad, las coordenadas, el período orbital y las tablas de referencia.

La trayectoria aparece después de ejecutar el cálculo. Los elementos que no predice la RNA se derivan de las entradas mediante una aproximación de dos cuerpos; no son salidas independientes del modelo.

## Comandos útiles

```bash
# Ver el estado de los servicios
docker compose ps

# Seguir los registros del worker de entrenamiento
docker compose logs -f worker

# Seguir los registros de la API
docker compose logs -f backend

# Detener los servicios y conservar la base de datos
docker compose down

# Detener los servicios y borrar también la base de datos y archivos cargados
docker compose down -v
```

`docker compose down -v` elimina los datos locales de PostgreSQL, los datasets cargados y los archivos de modelos guardados en volúmenes. Úsalo solo si quieres reiniciar el entorno desde cero.

## Componentes del proyecto

| Ruta | Función |
| --- | --- |
| `frontend/` | Interfaz Next.js: inicio, entrenamiento y predicción. |
| `backend/` | API Django REST, autenticación, datasets, trabajos y modelos registrados. |
| `ml/` | Preparación de datos, red neuronal NumPy y evaluación. |
| `scripts/classroom-demo.sh` | Inicia Compose y prepara la demostración local. |
| `postman/specs/aerodk-ai.openapi.yaml` | Contrato versionado de la API. |
| `docs/` | Guías técnicas, científicas, de seguridad y arquitectura. |

## Datos y límites científicos

El dataset incluido es sintético. Deriva el movimiento medio de la altitud con la ley de Kepler y usa una aproximación de primer orden para el arrastre atmosférico. Sus métricas sirven para estudiar el flujo de aprendizaje y la evaluación temporal; no prueban el desempeño con órbitas observadas.

La visualización representa una órbita simplificada, no integra perturbaciones de alta fidelidad ni sustituye un propagador orbital. El resultado del modelo es el cambio estimado del semieje mayor para el horizonte del dataset.

Para preparar cohortes con registros orbitales y clima espacial observados, consulta [preparación de datos](docs/machine-learning/data-preparation.md), [flujo de cohortes públicas](docs/machine-learning/public-data-cohort.md), la guía de [datos orbitales](docs/api/orbital-data.md) y la de [clima espacial](docs/api/space-weather.md). El contrato HTTP está en [OpenAPI](postman/specs/aerodk-ai.openapi.yaml), y las decisiones de arquitectura en [ADR](docs/architecture/decisions/README.md).

## Solución de problemas

- **Compose no inicia:** verifica que Docker Desktop esté abierto, ejecuta `docker compose ps` y confirma que los puertos `3000` y `8000` estén libres.
- **No puedes iniciar entrenamiento:** confirma que entraste con el superusuario o una cuenta con rol de investigador/administrador y que el worker está saludable (`docker compose ps`).
- **La corrida queda en cola:** revisa `docker compose logs -f worker` y `docker compose logs -f backend`.
- **No aparece un modelo en Predicción:** espera a que el entrenamiento termine correctamente y actualiza la página.
- **La predicción no muestra la trayectoria:** completa las variables y presiona **Calcular predicción**.

## Desarrollo y pruebas

Las guías específicas están en [`frontend/README.md`](frontend/README.md), [`docs/machine-learning/`](docs/machine-learning/) y [`docs/api/`](docs/api/). Para ejecutar la suite de backend desde Compose:

```bash
docker compose exec backend python manage.py test
```

Para revisar el contrato de Compose:

```bash
docker compose config --quiet
```
