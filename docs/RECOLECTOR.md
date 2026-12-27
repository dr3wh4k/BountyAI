# BountyAI 3.1 — Recolectores automáticos

La actualización ofrece dos fuentes bien delimitadas. **No realiza búsqueda ni explotación autónoma de vulnerabilidades en activos de terceros.**

1. Archivo local automático de informes ya presentados por tu propia cuenta de HackerOne para programas explícitamente configurados.
2. Captura automática de una observación HTTP del laboratorio propio en loopback, cada 60 segundos mientras esté activado.

Los informes archivados son **informes existentes**, no hallazgos nuevos. No se crean borradores duplicados, no se envían a IA, no se siguen URLs, no se descargan adjuntos ni comentarios, no se envía nada a HackerOne.

## Actualización

Si ya tienes 3.0, utiliza la copia de seguridad descrita en OPERACION.md antes de actualizar la rama main.

```bash
cd ~/BountyAI
git status
git pull --ff-only
nano .env
```

Conserva las claves existentes y añade las nuevas variables. setup.sh no sobrescribe .env. Si aún no tienes BountyAI, sigue INSTALACION.md.

## 1. Archivo de informes propios de HackerOne

Antes de activar, verifica autorización para conservar una copia local de los informes y la política de tratamiento/retención de datos del programa. La información puede ser confidencial. El archivo no está cifrado por la aplicación: usa una VM y un disco cifrados. No subas la base de datos a GitHub.

En tu cuenta de HackerOne, ve a Settings / API Token y crea un token personal. Usa **tu nombre de usuario de HackerOne** como identificador de autenticación; no hay un identificador separado para los tokens personales actuales. Generar un token nuevo revoca el anterior. Consulta https://docs.hackerone.com/en/articles/8410331-api-tokens-for-researchers.

Primero registra tus programas en Programs, verifica el alcance y restricciones, configura el monitor de políticas H1_WATCH siguiendo AGENTES.md y revisa sus resultados. El primer resultado y los cambios de política deshabilitan el programa hasta revisión humana. Solo tras verificar la autorización re-habilita el programa en el panel.

Después configura .env:

```dotenv
H1_API_USERNAME=TU_USUARIO_DE_HACKERONE
H1_API_TOKEN=TU_TOKEN_PERSONAL
H1_WATCH=2:programa-ejemplo
H1_INTERVAL_SECONDS=3600
H1_REPORT_SYNC=1
```

El handle y el ID del ejemplo son ficticios: usa los correspondientes a un programa registrado por ti. La opción de sincronización está desactivada por defecto. El cron interno revisa aproximadamente cada hora, en función de la disponibilidad de los otros monitores. Solo realiza GET a la API oficial /v1/hackers/me/reports (filtrada por handle) y /v1/hackers/reports/{id} para los informes propios identificados en la lista. Verifica coincidir tanto propietario como programa antes y después de recuperar el detalle. Consulta hasta dos páginas de 25 entradas recientes y hasta tres detalles nuevos/cambiados por programa por ciclo. Es una ventana reciente y acotada, no un backup completo de toda la cuenta. No sigue enlaces de paginación devueltos; construye sus propias rutas fijas. Errores dejan registro genérico en Audit.

El archive guarda el texto original del reporte de tu cuenta (máximo 50.000 caracteres), título, estado, programa, ID, SHA-256 y fecha de sincronización. No interpreta ni ejecuta contenido. Conserva una versión por ID y reemplaza el registro al observar cambios de versión. Las restricciones del programa se revisan de nuevo antes de almacenar. Si el monitor se deshabilita, queda obsoleto o falla, se detiene el acceso de ese programa. Los datos ya archivados permanecen locales; gestiona su retención y elimina el backup/BD cuando la política aplicable lo exija. No se envían resúmenes ni datos a Claude o DeepSeek. Los informes nunca se añaden a la cola de nuevos hallazgos.

Recrea el servicio:

```bash
sudo docker compose up -d --build --force-recreate
```

Entra en http://127.0.0.1:8080, sección **Own reports**, para ver la sincronización. Si el programa todavía está desactivado o no hay informes propios en la ventana revisada, el archivo quedará vacío. No hay un modo de buscar vulnerabilidades nuevas a través de la API de informes.

## 2. Captura automatizada del laboratorio local

Añade en .env:

```dotenv
LAB_COLLECT_ENABLED=1
```

Activa el perfil de laboratorio y reconstruye:

```bash
sudo docker compose --profile lab up -d --build --force-recreate
sudo docker compose ps
```

El healthcheck del contenedor lab consulta exclusivamente http://127.0.0.1:8081/ dentro del propio contenedor, comprueba la marca X-Lab-Synthetic y produce un manifiesto con un subconjunto de encabezados. Su ruta/host son fijos y no configurables. La red lab es interna y el contenedor no recibe tokens ni acceso a la base de datos. El volumen lab_observations se monta de solo lectura en el servicio principal, que solo acepta manifiestos de lab.local, programa ID 1 y ambas autorizaciones de IA desactivadas.

Cada minuto se comprueba la respuesta del laboratorio. El contenido idéntico no crea trabajos repetidos. Ve a Agents, Evidence, Queue y Reports para ver el procesamiento de la primera observación. Los encabezados ausentes no prueban una vulnerabilidad por sí solos. No hace falta copiar la respuesta manualmente. El resultado se genera localmente; no requiere saldo de IA.

Si el lab aparece unhealthy, comprueba:

```bash
sudo docker compose logs --tail=100 lab
sudo docker compose exec lab python -m bountyai.lab_collect
```

El volumen debe permitir escritura al UID/GID 10001, como lo prepara la imagen. Si el contenedor se inició durante un fallo de permisos, revisa la propiedad del volumen antes de cambiar nada. Nunca concedas permisos globales a evidencia privada.

## 3. Pruebas y estado

```bash
python3 -m unittest discover -s tests -v
sudo docker compose config --quiet
```

La integración HackerOne se ha probado con respuestas simuladas, no con tu cuenta real. El lab se prueba con respuestas simuladas y su herramienta local fija. No se ha construido Docker en el entorno de desarrollo.

Referencias: https://api.hackerone.com/hacker-resources/ (Get Reports / Get Report); https://docs.hackerone.com/en/articles/8410331-api-tokens-for-researchers.
