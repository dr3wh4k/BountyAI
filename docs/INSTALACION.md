# Instalación paso a paso — BountyAI 3.1

## 1. Preparar Kali Linux

Python 3.12 recomendado, Docker Engine/Compose v2, conexión a internet para construir la imagen y las API opcionales. Se recomienda una VM dedicada, 4 GB de RAM o más si activas Claude Code, y disco cifrado para conservar evidencia local.

```bash
sudo apt update
sudo apt install -y git curl python3 docker.io docker-compose
sudo systemctl enable --now docker
sudo docker compose version
```

Si `docker compose` no existe, instala Compose v2 siguiendo la guía oficial de Docker: https://docs.docker.com/compose/install/linux/. En Kali el paquete del motor es docker.io: https://www.kali.org/docs/containers/installing-docker-on-kali/. No añadas usuarios no confiables al grupo docker.

## 2. Descargar el proyecto

Para una instalación nueva:

```bash
cd ~
git clone https://github.com/dr3wh4k/BountyAI.git
cd BountyAI
bash setup.sh
```

Si ya tienes 2.0, lee [migración y backup](OPERACION.md) antes de actualizar. El script setup.sh no sobrescribe una .env existente.

## 3. Permisos para importación automática

El contenedor corre con UID/GID 10001, sin root, y monta inbox como solo lectura. El directorio es privado y solo debe recibir archivos de una fuente de confianza que ya haya recogido evidencia autorizada. En Linux:

```bash
mkdir -p inbox
sudo chgrp 10001 inbox
chmod 2750 inbox
```

El escritor local autorizado debe tener permiso de escritura; crea manifiestos con grupo 10001, permisos 0640, y publica mediante un rename atómico desde una extensión temporal. No hagas público el directorio, no configures una subida HTTP ni expongas una ruta compartida con escritores no confiables. No se recogen evidencias directamente desde redes de terceros.

## 4. DeepSeek (opcional)

En https://platform.deepseek.com/ crea una cuenta/API key, revisa los precios y las condiciones del programa. Edita el archivo local:

```bash
nano .env
```

Conserva BOUNTY_PASSWORD. Configura:

```dotenv
DEEPSEEK_API_KEY=TU_CLAVE_PRIVADA
DEEPSEEK_MODEL=deepseek-flash
MAX_DEEPSEEK_CALLS_DAY=10
```

Puedes seleccionar `deepseek-v4-pro`. Los nombres de modelo pueden cambiar (https://api-docs.deepseek.com/). Los límites locales son **intentos por día UTC**, no un límite monetario. Configura además límites de saldo y gasto en el proveedor. Sin consentimiento en cada evidencia no habrá envío de datos a IA.

## 5. Claude Code automático (opcional)

En .env activa la instalación de la CLI en la imagen y el agente:

```dotenv
INSTALL_CLAUDE=1
CLAUDE_AUTO=1
CLAUDE_MODEL=deepseek-v4-pro
MAX_CLAUDE_CALLS_DAY=5
```

Se reutiliza DEEPSEEK_API_KEY y el endpoint Anthropic compatible de DeepSeek. El Dockerfile descarga el instalador oficial de Claude Code al construir la imagen; no se instala automáticamente en tu host. La versión descargada depende del canal del proveedor, por lo que comprueba el build y la CLI antes de confiar en ella. Si prefieres auditar la instalación, revisa el Dockerfile y el instalador oficial antes de construir.

El agente inicia una sesión de una vuelta por evidencia consentida, con herramientas integradas y MCP deshabilitadas, sin persistencia de sesión, timeout de 120 segundos, un directorio temporal y entorno que excluye credenciales de Telegram, HackerOne y BountyAI. Usa solo el resumen anonimizado. No realiza comandos ni tráfico contra activos de programas. No se ejecuta en bucle vacío, sino cuando hay un trabajo nuevo. El proceso de Claude se ejecuta en el mismo contenedor, no es una sandbox del sistema independiente. No habilites plugins/hooks/configuración administrada externa.

## 6. Configurar los servicios opcionales

En .env:

```dotenv
INBOX_ENABLED=1
RESEARCH_ENABLED=1
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
H1_API_USERNAME=
H1_API_TOKEN=
H1_WATCH=
H1_INTERVAL_SECONDS=3600
```

- Research descarga hasta 100 entradas recientes del catálogo defensivo público CISA KEV cada seis horas. No las enlaza con activos ni inicia tareas contra ellos.
- Telegram: crea un bot en @BotFather, inicia un chat y consulta el chat ID mediante la API getUpdates (https://core.telegram.org/bots/api#getupdates). Configura el token y chat. Solo envía un aviso genérico cuando hay un borrador.
- HackerOne: crea un token de la API oficial de hacker si tienes acceso; no uses cookies ni tokens de terceros. Deja H1_WATCH vacío hasta haber registrado programas en el panel. Véase [agentes y monitor](AGENTES.md).

Guarda el archivo y ejecuta `chmod 600 .env`. Nunca publiques .env, la BD ni manifiestos privados.

## 7. Construir y arrancar

```bash
sudo docker compose up -d --build
sudo docker compose ps
sudo docker compose logs --tail=100
```

Panel: **http://127.0.0.1:8080**. Usuario: **admin**. Consulta localmente la contraseña:

```bash
grep '^BOUNTY_PASSWORD=' .env
```

No compartas la salida. El puerto está publicado solo en loopback. No expongas el panel sin TLS, autenticación reforzada y revisión de seguridad. Para comprobar Claude si lo has instalado:

```bash
sudo docker compose exec bountyai claude --version
```

Si cambias las claves o configuración sin cambiar la opción INSTALL_CLAUDE, recrea el contenedor. Si cambias la opción de instalación de Claude, reconstruye:

```bash
sudo docker compose up -d --build --force-recreate
```

## 8. Primera prueba automática

Activa el lab HTTP local e inspecciona el estado:

```bash
sudo docker compose --profile lab up -d --build
sudo docker compose ps
curl -i http://127.0.0.1:8081/
```

El servicio tiene un healthcheck interno cada minuto. El laboratorio tiene datos ficticios. El panel principal puede procesar automáticamente el manifiesto sintético incluido:

```bash
cp examples/lab-manifest.json inbox/demo.tmp
chmod 640 inbox/demo.tmp
mv inbox/demo.tmp inbox/demo.json
```

Con el directorio setgid del paso 3 el archivo hereda el grupo 10001. En el panel Agents observa la importación; en Queue espera a done; en Reports aparece el borrador sin IA. Para probar ambos agentes con el lab, crea un segundo manifiesto con un cuerpo sintético distinto y cambia únicamente las dos banderas de consentimiento a true después de confirmar el envío de ese resumen de entrenamiento a DeepSeek. No incluyas datos confidenciales.

En Reports revisa manualmente el resultado, aporta nombre y justificación y aprueba solo el texto que hayas validado. Exporta Markdown; no se envía automáticamente a ninguna plataforma.

## 9. Funcionamiento 24/7

```bash
sudo systemctl enable --now docker
sudo docker compose up -d
sudo docker compose ps
sudo docker compose logs -f --tail=100
```

Mantén Kali encendido, sin suspensión, y la VM/host conectados. La política restart: unless-stopped reinicia el contenedor tras caídas y normalmente tras reinicios del daemon si no está detenido voluntariamente. El worker procesa la cola cada pocos segundos, la importación es continua, y el monitor de políticas y avisos utiliza intervalos independientes. No se generan ataques ni llamadas a IA cuando la cola está vacía.

Para detenerlo: `sudo docker compose stop`. Para reanudar: `sudo docker compose up -d`. No uses down -v salvo que quieras eliminar datos. Lee [operación y seguridad](OPERACION.md).

## Referencias oficiales (consultadas 27/12/2026)

- Docker Kali: https://www.kali.org/docs/containers/installing-docker-on-kali/
- Claude Code: https://code.claude.com/docs/en/setup y https://code.claude.com/docs/en/cli-reference
- DeepSeek con Claude: https://api-docs.deepseek.com/quick_start/agent_integrations/claude_code/
- API HackerOne: https://api.hackerone.com/getting-started-hacker-api/ y https://api.hackerone.com/hacker-resources/
- CISA KEV: https://github.com/cisagov/kev-data
- Telegram: https://core.telegram.org/bots/api

## Actualización 3.1

Consulta [Recolectores automáticos](RECOLECTOR.md) para el archivo de informes propios de HackerOne y la captura automática del laboratorio fijo. No busca vulnerabilidades nuevas en terceros.
