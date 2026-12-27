# BountyAI 2.0
Asistente local de Bug Bounty para Kali Linux. Versión autónoma como proyecto, no como atacante: procesa evidencias aportadas por el investigador, gestiona autorización declarada, prepara borradores y exige revisión humana. No incluye escáneres, explotación, navegación de objetivos, descubrimiento de activos ni envío automático a HackerOne/Bugcrowd.

## 1. Instalación rápida en Kali

Requisitos: Kali Linux actualizado, Python 3.12 recomendado, Docker Engine y Compose v2, internet para descargar la imagen y opcionalmente las API. El modo sin Docker solo depende de Python (biblioteca estándar). Proyecto nuevo independiente de BountyAI 0.1: no migra su BD.

```bash
sudo apt update
sudo apt install -y docker.io docker-compose unzip python3
sudo systemctl enable --now docker
sudo docker compose version
```

Si tu repositorio no incluye Compose v2 con ese nombre, sigue https://docs.docker.com/compose/install/linux/ y las instrucciones específicas de Docker para Kali: https://www.kali.org/docs/containers/installing-docker-on-kali/. No confundas el paquete docker con docker.io. No es necesario añadir tu usuario al grupo docker (tiene privilegios equivalentes a root).

Descarga el ZIP, abre una terminal:

```bash
cd ~/Downloads  # Ajusta esta ruta si tu carpeta se llama Descargas.
unzip BountyAI-2.0.zip
cd BountyAI-2.0
bash setup.sh
sudo docker compose up -d --build
sudo docker compose ps
```

Abre **http://127.0.0.1:8080**. Usuario: **admin**. Consulta tu contraseña generada localmente:

```bash
grep '^BOUNTY_PASSWORD=' .env
```

No compartas la contraseña ni el archivo .env. El panel usa HTTP Basic y se publica exclusivamente en loopback. No expongas el puerto a internet; para uso remoto necesitarías TLS, autenticación reforzada y revisión de seguridad. No uses una copia del sistema con múltiples procesos contra la misma BD.

## 2. Uso inicial (sin coste de IA)

1. Entra en **Lab** y pulsa Queue sample evidence.
2. En **Queue**, refresca hasta ver done. El worker procesa aproximadamente cada 5 segundos cuando está ocioso.
3. En **Reports**, selecciona Review. Se genera un borrador en inglés, que no afirma vulnerabilidad confirmada.
4. Lee la evidencia original, edita el texto, identifica impacto real si lo has observado y escribe el nombre del revisor y la justificación. Selecciona Approve for manual export.
5. Descarga el Markdown aprobado. Decide tú si procede enviarlo por el canal oficial del programa. La aprobación no implica que exista una vulnerabilidad válida.

El laboratorio ofrece una muestra de texto ficticia, no un hallazgo real. Para practicar con una respuesta HTTP real en tu propio equipo, activa el servicio opcional aislado:

```bash
sudo docker compose --profile lab up -d --build
curl -i http://127.0.0.1:8081/
```

Solo este comando manual apunta al laboratorio local. Copia la respuesta en Evidence, selecciona Local training lab y usa la etiqueta `lab.local`. La etiqueta identifica el laboratorio en la base de datos; no necesita resolver DNS. Compara los encabezados de la respuesta con la lista de revisión. La mera ausencia de un encabezado no demuestra un impacto. El laboratorio tiene datos ficticios, no acceso a la BD ni credenciales de API.

## 3. DeepSeek (opcional)

Crea una clave en https://platform.deepseek.com/. Revisa precios y normas de tratamiento de datos del proveedor y del programa antes de utilizar servicios externos. Edita .env con nano:

```dotenv
DEEPSEEK_API_KEY=TU_CLAVE
DEEPSEEK_MODEL=deepseek-flash
```

Para razonamiento editorial más avanzado puedes seleccionar `deepseek-v4-pro`. Los nombres de modelo pueden cambiar; consulta https://api-docs.deepseek.com/. Recrea el contenedor tras cambiar configuración:

```bash
sudo docker compose up -d --force-recreate
```

Al importar, escribe un resumen manualmente anonimizado (máximo 3000 caracteres) y marca la autorización específica de envío. **Solo ese resumen** se envía al endpoint de chat de DeepSeek, nunca la evidencia original, políticas, base de conocimiento ni otros datos de la BD. No incluyas dominios confidenciales, PII, tokens, cookies, claves o datos internos. El resultado se añade como sugerencia sin verificar, no controla herramientas. Sin esa casilla el análisis permanece local, incluso si hay clave configurada. Sin clave, un trabajo marcado para nube falla y puede reintentarse tras corregir configuración. Una llamada por trabajo, sin reintentos automáticos; configura límites de gasto en la plataforma. Los costes reales dependen del proveedor y la entrada.

## 4. Claude Code CLI (opcional, revisión editorial manual)

Instala desde la guía oficial https://code.claude.com/docs/en/setup y verifica `claude --version`. Usa un usuario dedicado sin credenciales de otros servicios. El script utiliza la interfaz Anthropic compatible de DeepSeek: https://api-docs.deepseek.com/quick_start/agent_integrations/claude_code/.

```bash
read -rsp 'DeepSeek API key: ' DEEPSEEK_API_KEY; echo
export DEEPSEEK_API_KEY
export DEEPSEEK_MODEL=deepseek-v4-pro
# Crea tú un archivo solamente con un resumen autorizado y anonimizado.
nano resumen.txt
bash claude/review.sh resumen.txt
unset DEEPSEEK_API_KEY
```

El script solicita confirmación explícita, usa un directorio temporal con instrucciones CLAUDE.md, deshabilita herramientas integradas y MCP, evita persistencia de sesión, y entrega texto para que lo revises y copies. No se ejecuta en el worker, no se conecta a objetivos y no recibe la BD. Las opciones se ajustan a la documentación CLI; si tu versión no las admite, actualiza Claude Code o usa la integración directa. No elimines sus restricciones. No es una sandbox del sistema operativo; políticas administradas o configuración de CLI pueden afectar su comportamiento. Ejecútalo en un usuario/VM dedicado y sin plugins, hooks ni configuraciones administradas adicionales. No uses evidencia sin autorización expresa de envío.

## 5. Telegram (opcional)

Crea un bot con @BotFather, inicia una conversación con él y obtén tu chat ID mediante la API getUpdates, siguiendo https://core.telegram.org/bots/api#getupdates. No publiques tu token. Configura .env:

```dotenv
TELEGRAM_BOT_TOKEN=TU_TOKEN
TELEGRAM_CHAT_ID=TU_CHAT_ID
```

Recrea el contenedor. Al terminar un borrador, Telegram recibe únicamente una notificación genérica; no se envían títulos de hallazgos, activos ni evidencia. Un fallo de Telegram se registra en Audit pero no elimina el borrador. No hay comandos entrantes ni aprobación por Telegram.

## 6. Programas reales: registro de alcance

En Programs, copia manualmente el nombre, las reglas de hostname autorizadas, las políticas completas (incluidas exclusiones, límites, tratamiento de datos y prohibiciones) y la fecha UTC de caducidad de la autorización que deseas registrar. Son datos declarados por ti; el sistema no comprueba HackerOne/Bugcrowd ni verifica que la autorización sea válida. Revisa la política vigente cada vez. Si el programa cambia, desactiva el registro y registra uno actualizado.

Se aceptan hosts exactos (example.org) y comodines de subdominio (*.example.org, que no incluye el raíz). No se aceptan URL, puertos, rutas ni CIDR. No hay motor para interpretar excepciones o restricciones de ruta: si existen, verifica manualmente y usa reglas más específicas. La coincidencia de hostname no sustituye la autorización. No marques confirmación si no puedes verificar todos los requisitos. Las importaciones y exportaciones se bloquean al caducar o desactivar el programa. Los trabajos pendientes bloqueados se mantienen para auditoría. Una petición a la IA ya iniciada no puede deshacerse.

En Evidence, selecciona programa, activo, título y pega evidencia textual. El hash SHA-256 sirve para identificar el contenido y evitar duplicados por activo/programa. No es una firma digital ni prueba de veracidad. No se permiten archivos binarios, HAR automatizado, ejecución de scripts o importación directa desde una URL.

## 7. Arquitectura y operación 24/7

- Python estándar: servidor web autenticado y worker en segundo plano dentro del mismo contenedor, SQLite WAL, interfaz responsive, HTML escapado y formularios con token CSRF.
- SQLite: programas, evidencia, trabajos, informes, conocimiento y auditoría; datos en volumen `bounty_data`.
- Trabajo local: reglas conservadoras de encabezados y recuperación léxica de documentos. No utiliza modelos locales ni embeddings; no confirma vulnerabilidades.
- Trabajo con IA: resumen autorizado por importación, endpoint de proveedor fijo, sin función de herramientas, sin ejecución de respuestas.
- Estados: queued, running, done, failed, blocked. Los errores se registran sin credenciales; los trabajos interrumpidos no se reintentan automáticamente.
- Reportes: draft, approved, rejected. La edición con decisión draft revoca la aprobación. Exportación únicamente manual y aprobada.
- Seguridad Docker: usuario sin root, sistema de archivos raíz de solo lectura, capacidades retiradas, límite de procesos y publicación loopback. El contenedor principal utiliza conectividad normal de Docker para las API opcionales; no es un cortafuegos de egreso. El software solo contiene clientes HTTP para DeepSeek y Telegram, no URLs de objetivos.
- Auditoría: registros locales orientativos, no inmutables ni firmados.

El restart unless-stopped reinicia el contenedor tras caídas y normalmente tras reinicios del daemon si no lo detuviste expresamente. Mantén Kali encendido, sin suspensión, y Docker habilitado.

```bash
sudo docker compose ps
sudo docker compose logs -f --tail=100
sudo docker compose restart
sudo docker compose stop
sudo docker compose up -d
```

No escales a más réplicas. No se realizan escaneos autónomos, envío de reportes ni búsquedas continuas de programas; el servicio trabaja continuamente sobre la cola de importaciones autorizadas.

### Copia de seguridad
Detén el servicio antes de copiar la BD para evitar inconsistencias WAL. Protege la copia con permisos restrictivos y guarda también .env por separado de forma segura.

```bash
umask 077
sudo docker compose stop bountyai
sudo docker compose cp bountyai:/data/bounty.sqlite3 ./bounty-backup.sqlite3
sudo chmod 600 bounty-backup.sqlite3
sudo docker compose up -d
```

Nunca uses `docker compose down -v` salvo que quieras eliminar los datos. No hay migración automática desde 0.1. La evidencia se almacena en texto local, no cifrada por la aplicación: usa disco cifrado y una máquina privada.

## 8. Ejecución sin Docker y testes

```bash
bash setup.sh
set -a
source .env
set +a
python3 -m bountyai.web
```

La carpeta data se crea localmente. No ejecutes como root. La persistencia 24/7 sin Docker requiere un gestor de servicios propio; el camino recomendado es Compose. Para el laboratorio directo, en otra terminal: `python3 -m bountyai.lab`.

```bash
python3 -m unittest discover -s tests -v
bash -n claude/review.sh
python3 -m compileall -q bountyai
```

## 9. Referencias y límites

- BadYasser, artículo de inspiración: https://medium.com/@yasser.tako/how-i-use-ai-as-a-bug-bounty-hunter-part-1-my-real-setup-4cf9039eb4bb
- DeepSeek API: https://api-docs.deepseek.com/
- Claude Code CLI: https://code.claude.com/docs/en/cli-reference
- Docker en Kali: https://www.kali.org/docs/containers/installing-docker-on-kali/
- Telegram Bot API: https://core.telegram.org/bots/api

Verificación de documentación: 27 de diciembre de 2026. Pruebas ejecutadas en Python 3.12.16; las llamadas externas se simularon y Claude Code se comprobó sintácticamente. El entorno de desarrollo no incluía Docker ni claves externas; por tanto, build de Docker, API reales y ejecución de Claude Code deben verificarse en Kali. Proyecto de operador único; no es un producto multiusuario ni una plataforma auditada. El sistema no garantiza hallar vulnerabilidades o recompensas y las sugerencias de IA pueden ser incorrectas.
