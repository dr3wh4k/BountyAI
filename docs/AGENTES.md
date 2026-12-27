# Agentes y fuentes

| Componente | Ejecución | Alcance |
|---|---|---|
| Inbox | Cada ciclo de la cola | Archivos JSON locales del escritor autorizado |
| Local triage | Cada trabajo | Observaciones conservadoras y recuperación léxica de documentos |
| DeepSeek | Trabajo con cloud=true | Resumen anonimizado, sin herramientas |
| Claude Code | Trabajo con claude_authorized=true y CLAUDE_AUTO=1 | Una revisión editorial, herramientas deshabilitadas |
| Policy monitor | Cada hora por defecto | API oficial HackerOne, exclusivamente metadatos de programas configurados |
| Research | Cada 6 horas si activo | CISA KEV público, catálogos defensivos generales |
| Reporter | Tras procesamiento | Borrador, alerta Telegram opcional, aprobación humana |
| Lab | Healthcheck cada minuto si perfil lab activo | Servicio propio en loopback |

## Importación sin pegar evidencias

Un proceso autorizado de exportación existente puede escribir un manifiesto de texto en inbox. El formato es examples/lab-manifest.json. Cada manifiesto se valida, deduplica por hash, comprueba el programa y el hostname declarado y registra su procedencia. No acepta comandos, URLs para obtener datos, binarios ni enlaces simbólicos. El origen declarado y el consentimiento no son pruebas criptográficas de autorización; protege los permisos de los escritores.

Campos:
- schema: 1.
- program_id: identificador numérico local mostrado en Programs; 1 es el laboratorio.
- asset: hostname sin URL, puerto ni ruta.
- title: título de observación.
- body: evidencia textual autorizada (máximo 50.000 caracteres).
- source: descripción del origen confiable, máximo 200 caracteres.
- authorized: true solo cuando el operador/fuente confirma las condiciones aplicables.
- cloud: true solo con permiso de enviar el resumen a DeepSeek.
- claude_authorized: consentimiento separado para enviar el resumen mediante Claude Code (backend DeepSeek).
- summary: texto anonimizado, máximo 3.000 caracteres si se consiente nube.

Las banderas son booleanos JSON. La carpeta se escanea en lotes; no se borran los archivos, limpia los ya registrados periódicamente. Si un manifiesto falla validación, se registra como rechazado y no se reintenta idéntico. Revisa y corrige su contenido solo si la autorización está vigente. Tras un crash se evita repetir una evidencia por el hash de su cuerpo/programa/activo. Los manifiestos se importan de forma continua; no se suministra un recolector de evidencias de terceros.

## Seguimiento de HackerOne

1. Comprueba en tu cuenta de HackerOne que dispones de acceso a la API de hacker y a cada programa que quieres seguir.
2. En el panel Programs registra cada programa manualmente: nombre, hostnames exactos o comodines de subdominio, política completa, restricciones, fecha de caducidad. Solo coincide el hostname, no se interpretan todas las exclusiones ni se verifica la autorización por ti.
3. Copia el ID local de la fila. Configura el token oficial y una correspondencia de ese ID con el handle del programa. Ejemplo ilustrativo con un handle ficticio:

```dotenv
H1_API_USERNAME=IDENTIFICADOR_DE_TU_TOKEN
H1_API_TOKEN=VALOR_DE_TU_TOKEN
H1_WATCH=2:programa-ejemplo
H1_INTERVAL_SECONDS=3600
```

Hasta 10 correspondencias separadas por comas. No se permite monitorizar el registro sintético ID 1. La aplicación únicamente realiza GET a policy_versions, structured_scopes y scope_exclusions del handle configurado en api.hackerone.com. No visita activos, no enumera programas para buscar objetivos y no llama ningún endpoint de reporte. La política/alcance se compara mediante digest; el primer resultado y cualquier cambio deshabilitan el programa. Un error o monitor desactualizado también bloquea el procesamiento, la aprobación y la exportación. Si el recurso excede cinco páginas por colección se trata como no disponible, sin ampliar automáticamente la consulta.

4. Reinicia el servicio. Revisa Agents y Audit. En tu cuenta de HackerOne, verifica manualmente la política y exclusiones actuales. Si es necesario actualizar scope o política, desactiva el registro anterior, registra uno actualizado y ajusta H1_WATCH. Solo re-habilita el programa tras revisión de las condiciones. La API puede no ofrecer todos los detalles o permisos; el monitor no certifica autorización.

Un cambio no actualiza la autorización ni habilita automáticamente los trabajos; no puede deshacer llamadas iniciadas anteriormente. No retires la configuración del monitor para eludir un bloqueo.

## Cuotas y errores

Las reservas de intentos se escriben en SQLite antes de contactar con los proveedores y se conservan tras reinicio. El contador diario UTC puede incluir fallos; no es una factura, ni garantiza un máximo monetario o de tokens (la CLI puede realizar más de una petición interna). Los valores son 0 a 100 por proveedor; 0 deshabilita llamadas. DeepSeek usa max_tokens de 1600; Claude tiene límite de una vuelta y timeout, no un presupuesto exacto. Los fallos no se reintentan automáticamente. La revisión Claude fallida se refleja en el borrador local y el historial de agente. Un fallo de DeepSeek deja el trabajo en failed. Un operador puede reintentar un trabajo fallido cuando tenga sentido; puede consumir otra reserva. Ajusta también límites y alertas en la cuenta DeepSeek.

## Publicación y seguridad

Toda sugerencia IA es texto no verificado; no se pasa a un intérprete ni genera comandos automáticos. El sistema no correlaciona el catálogo CISA con los programas, no ejecuta pruebas activas en terceros y no confirma vulnerabilidades. El operador revisa manualmente cada informe, acepta o rechaza y exporta. La evidencia original se queda en SQLite y solo sale el resumen autorizado.

## Actualización 3.1

Consulta [Recolectores automáticos](RECOLECTOR.md) para el archivo de informes propios de HackerOne y la captura automática del laboratorio fijo. No busca vulnerabilidades nuevas en terceros.
