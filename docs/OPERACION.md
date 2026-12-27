# Operación, migración y seguridad

## Actualizar desde BountyAI 2.0

Haz copia de seguridad antes de actualizar. Desde el repositorio y con el servicio parado:

```bash
umask 077
sudo docker compose stop bountyai
sudo docker compose cp bountyai:/data/bounty.sqlite3 ./bounty-backup.sqlite3
sudo chmod 600 bounty-backup.sqlite3
cp .env .env.backup
chmod 600 .env.backup
git status
```

Mantén ambos backups fuera del repositorio y protegidos; no uses git add -A con los backups presentes. Sustituye la copia local si hay cambios propios solo tras revisarlos. Después:

```bash
git pull --ff-only
bash setup.sh
nano .env
```

El script no reemplaza credenciales. Incorpora manualmente los nuevos ajustes de .env.example (no copies ni publiques las claves). Configura los permisos de inbox indicados en INSTALACION.md. SQLite incorpora columnas y tablas nuevas al inicio, conserva programas, evidencias, trabajos, conocimiento e informes. Los registros antiguos no tienen consentimiento para Claude por defecto. No hay migración para la versión 0.1. Después reconstruye el contenedor:

```bash
sudo docker compose up -d --build
sudo docker compose ps
```

## Gestión de servicio

```bash
sudo docker compose ps
sudo docker compose logs -f --tail=100
sudo docker compose restart
sudo docker compose stop
sudo docker compose up -d
```

Mantén una sola instancia de BountyAI. No compartas la base de datos en varios procesos/hosts. El estado de Queue, Agents y Audit permite estudiar importaciones, fallos y bloqueos. El monitor funciona en un hilo independiente; si una API tarda, su siguiente actualización se retrasa. Si la comprobación de política está obsoleta, el procesamiento bloquea el registro correspondiente. Nunca uses down -v salvo que quieras borrar los datos.

## Pruebas

```bash
python3 -m unittest discover -s tests -v
bash -n setup.sh claude/review.sh
python3 -m compileall -q bountyai
sudo docker compose config --quiet
```

33 pruebas locales ejecutadas con Python 3.12.16; API externas simuladas y subprocess Claude simulado. Docker y API reales no estaban disponibles durante el desarrollo. El build opt-in de Claude descarga el instalador oficial actual, no una versión fija; verifica y prueba su CLI y proveedor en Kali. No se han ejecutado solicitudes a programas ni pruebas externas.

## Límites y decisiones de seguridad

- El panel autenticado escucha solo en loopback mediante Compose; HTTP Basic no protege tráfico si lo expones fuera de la máquina. No publiques los puertos.
- Root filesystem de solo lectura y contenedor no root, sin capacidades adicionales. El contenedor principal tiene red normal para proveedores/metadata; no es un cortafuegos de egreso ni un aislamiento OS separado para el CLI. El laboratorio usa una red interna propia, no tiene credenciales ni datos.
- Claude ejecuta solo una revisión sin herramientas, con configuración temporal y entorno reducido, no un agente operativo. No se utiliza bypassPermissions. Una política administrada de Claude podría modificar el comportamiento; revisa la imagen/entorno y no añadas plugins/hooks.
- Base de datos local sin cifrado de aplicación; usa disco cifrado, permisos privados y retención limitada. La auditoría no es inmutable ni firmada.
- Las políticas de programas son declaraciones del operador. El monitor de metadatos no certifica autorización. No interpreta todas las excepciones, rutas, puertos ni reglas específicas; el operador controla el alcance y las fuentes de evidencia.
- No se incluyen recolectores remotos, scraping de objetivos, escáneres, explotación, ejecución de salida generada por IA ni envío automático de reportes. La investigación CISA es general y no se correlaciona con targets.
- No se envían credenciales ni evidencias privadas a GitHub. Solo resúmenes autorizados se envían a proveedores de IA. La aplicación no verifica automáticamente que un resumen esté anonimizado.
- Los cupos limitan intentos locales por día, no dinero. Aplica límites reales de gasto en el proveedor.
- Los cambios de política requieren revisión, el resultado de IA es orientativo y el informe necesita validación humana. No garantiza vulnerabilidades o recompensas.

## Actualización 3.1

Consulta [Recolectores automáticos](RECOLECTOR.md) para el archivo de informes propios de HackerOne y la captura automática del laboratorio fijo. No busca vulnerabilidades nuevas en terceros.
