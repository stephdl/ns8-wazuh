# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-wazuh por dentro. Para el uso diario del módulo, consulte la
[guía del administrador](admin-guide.md).

## Red

```mermaid
flowchart LR
    A["wazuh-agent<br/>on a watched server"]
    B[Browser]
    subgraph NS8["NS8 node"]
        T["Traefik :443"]
        FW["firewall<br/>1514, 1515, 1517"]
        L["LDAP proxy"]
        subgraph Pod["rootless pod wazuh"]
            M["wazuh-manager<br/>1514 events, 1515 enrollment,<br/>1517 TLS"]
            I["wazuh-indexer"]
            D["wazuh-dashboard<br/>127.0.0.1:TCP_PORT"]
        end
    end
    A -- "TCP, agent to server only" --> FW --> M
    B -- "https://host/" --> T --> D
    M --> I
    D --> I
    I -. "domain logins" .-> L
```

El pod publica el panel en `127.0.0.1` con el puerto que le asigna el núcleo, detrás de Traefik.
Publica 1514, 1515 y 1517 en todas las direcciones, y `create-module` los abre en el
cortafuegos. Estos puertos son fijos, así que la etiqueta de imagen
`org.nethserver.max-per-node=1` permite una instancia por nodo.

El agente siempre se conecta al servidor. El servidor nunca abre una conexión hacia un agente.

## Componentes

| Contenedor | Imagen | Función |
| --- | --- | --- |
| `wazuh-manager` | `docker.io/wazuh/wazuh-manager` | recibe a los agentes, guarda sus claves y su inventario, API de Wazuh |
| `wazuh-indexer` | `docker.io/wazuh/wazuh-indexer` | motor de Wazuh: decodifica las líneas, ejecuta las reglas, almacena eventos y hallazgos |
| `wazuh-dashboard` | `docker.io/wazuh/wazuh-dashboard` | interfaz web, paneles |

Las tres imágenes están fijadas en `5.0.0` en `build-images.sh`.

### Unidades de systemd

`wazuh.service` ejecuta `fix-perms`, crea el pod e inicia las tres unidades de contenedor. El
heap del indexador es de 2 GB. `fix-perms` desactiva el mapeo en memoria de los archivos de
índice cuando `vm.max_map_count` es inferior a 262144.

| Temporizador | Se ejecuta | Hace |
| --- | --- | --- |
| `send-findings-export.timer` | cada minuto | `send-findings --export` |
| `send-findings-email.timer` | cada 5 minutos | `send-findings --email`: correo, Telegram de administración y de clientes |
| `provision-retention.timer` | cada hora | `provision-retention` |
| `repair-detectors.timer` | cada 5 minutos | `repair-detectors` |

### Volúmenes

| Volumen | Contiene | Copia de seguridad |
| --- | --- | --- |
| `wazuh-indexer-data` | índices | mediante una instantánea |
| `wazuh-snapshots` | repositorio de instantáneas | sí |
| `wazuh-logs` | registros del manager | no |
| `wazuh-etc` | configuración del manager, claves de los agentes, grupos | sí |
| `wazuh-queue` | colas del manager | sí, sin la fuente de vulnerabilidades `vd` |
| `wazuh-api-configuration` | configuración de la API de Wazuh | sí |
| `wazuh-multigroups` | datos de grupos de agentes | sí |
| `wazuh-data`, `wazuh-dashboard-config`, `wazuh-dashboard-custom` | se regenera a partir de la imagen | no |

Los tres primeros se pueden colocar en un disco adicional durante la instalación.

## Contenido de detección

Wazuh descarga sus propios decodificadores y reglas del servicio Wazuh CTI. Cubren los
servicios comunes de Linux, no las aplicaciones de NS8. El módulo añade los suyos, en
`imageroot/content/`, y los carga en cada configuración y actualización con `provision-content`
y `provision-detector`.

| Origen | Líneas decodificadas |
| --- | --- |
| SSH, Dovecot, servidor de API de NS8 | inicios de sesión y fallos, con usuario e IP de origen |
| Postfix, Rspamd | inicios de sesión SMTP, correo rechazado, entregas, spam |
| Traefik | líneas de acceso del proxy de NS8 y de los sitios nginx y apache situados detrás: IP, método, ruta, estado, agente de usuario |
| CrowdSec | alertas y bloqueos |
| Samba AD | inicios de sesión del dominio, cambios de grupos, contraseñas, cuentas y políticas |
| SOGo, Roundcube, Nextcloud, WebTop, Matrix, Ejabberd, Mattermost | inicios de sesión o fallos |
| NethVoice | inicios de sesión fallidos de SIP, CTI e informes |
| Proxmox VE | inicios de sesión, fallos y tareas |
| ns8-uptime | tiempo de actividad y hora de arranque de cada servidor |

Se conservan todas las líneas del diario del sistema, incluso sin un decodificador detallado.
Lo mismo ocurre con todas las líneas de un archivo de registro que lee el agente, con la ruta
del archivo como programa. Con `index_unclassified_events`, también se conservan las demás
líneas que ningún decodificador conoce.

Trece reglas, doce activadas:

| Regla | Nivel |
| --- | --- |
| NS8 authentication failure | bajo |
| NS8 mail authentication failure | informativo: sobre todo ataques de password spraying desde Internet |
| NS8 CrowdSec scenario triggered | informativo: la dirección ya está bloqueada |
| NS8 mail virus found | bajo |
| NS8 mail relay denied | bajo |
| NS8 domain account locked | medio |
| NS8 domain admin group changed | alto |
| NS8 domain password reset | bajo |
| NS8 domain password policy changed | medio |
| NS8 web scan | desactivada: un hallazgo por petición. NS8 - Web muestra los escaneos |
| NS8 Proxmox guest destroyed | alto |
| NS8 Proxmox backup failed | medio |
| NS8 login from outside the allowed zones | medio |

### Zonas de inicio de sesión

`provision-zones` escribe las zonas permitidas de cada cliente en una base de datos clave-valor
del motor. El decodificador `99-login-zone` se ejecuta después de los decodificadores de inicio
de sesión de los servicios de la tabla de la guía del administrador. En un inicio de sesión
correcto desde una dirección pública, lee el cliente a partir del grupo del agente y compara el
país y el continente de GeoIP con las zonas. Fuera de ellas, la regla `70-login-outside-zones`
genera un hallazgo. Un cliente sin zonas no se escribe, y un agente en `default` no tiene
cliente.

### Paneles

`provision-dashboards` carga los diez paneles de `imageroot/content/dashboards/` en cada
configuración y actualización, y los sobrescribe. También fija `discover:sampleSize` en 10000.

## Salida de los hallazgos: send-findings

```mermaid
flowchart LR
    I[("findings<br/>in the indexer")] --> S["send-findings"]
    S -- "every minute,<br/>batches of 100" --> X["HTTPS export"]
    S -- "every 5 minutes,<br/>noise removed" --> E["admin email"]
    S --> TA["admin Telegram chat"]
    S -- "zone logins only" --> C["customer email<br/>and Telegram"]
```

Cada canal mantiene su propio cursor en el estado del módulo: la hora del último hallazgo que
envió. Una ejecución lee los hallazgos posteriores al cursor, los envía y luego mueve el cursor.
Un envío fallido deja el cursor donde está, así que la siguiente ejecución vuelve a enviar. Un
hallazgo puede salir dos veces, nunca cero veces. Un cursor nuevo empieza en la hora actual.

El correo y Telegram leen como máximo un día hacia atrás (`MAX_CATCH_UP`). Los hallazgos más
antiguos solo se cuentan en el mensaje. La exportación no tiene límite.

`wazuh_noise.py` contiene los hallazgos rutinarios que se excluyen del correo y de Telegram, y
el filtro `Routine findings hidden` de NS8 - Fleet. Los hallazgos de zonas de inicio de sesión
ignoran el nivel mínimo y se deduplican durante un día por cliente, usuario, dirección y
servicio, en cada canal.

Un cambio de archivo detectado hasta 13 horas después de un evento de paquetes en el mismo
agente, y al menos un minuto después de él, se agrupa como un cambio de archivo tras
actualizaciones de paquetes.

## Retención

`provision-retention` reescribe las políticas de índices de Wazuh de los flujos de eventos y de
hallazgos. Wazuh tiene 16 flujos. Un índice por día daría miles de índices al año, por encima
del límite de fragmentos (shards) de un solo nodo. Por eso cada flujo rota cada 30 días, o cada
doceava parte de la retención cuando supera un año, y además al llegar a los 20 GB de la
política de Wazuh. Un índice se elimina cuando su línea más reciente es más antigua que la
retención. Una línea permanece al menos el tiempo de retención, y aproximadamente una rotación
más.

El indexador vuelve a escribir las políticas de Wazuh en cada arranque, así que el temporizador
ejecuta el script cada hora. Una política cambiada a mano se sobrescribe.

## Certificados

`create-module` crea una autoridad de certificación interna, válida 10 años. Esta firma los
certificados del indexador, del panel, del administrador, del conector y de `remoted`, válidos
también 10 años. `remoted` atiende los puertos de los agentes y contiene el nombre de host, que
los agentes comprueban.

`renew-certs` vuelve a emitir un certificado cuando falta, o cuando no está firmado por la
autoridad actual, y el de `remoted` cuando cambia el host. `configure-module` reinicia entonces
el pod. La acción `renew-certificates` los vuelve a emitir todos y reinicia el pod.

## LDAP

`setup-ldap` apunta el indexador y la API de Wazuh al proxy LDAP del nodo, y asocia los dos
grupos con sus roles. Espera hasta unos dos minutos a la API de Wazuh. El evento
`user-domain-changed` lo ejecuta de nuevo cuando cambia la contraseña de enlace (bind) del
dominio.

## Copia de seguridad y restauración

Antes de la copia de seguridad, `module-dump-state` hace una instantánea de los eventos,
hallazgos, estados, agentes y paneles en el volumen `wazuh-snapshots`. `module-cleanup-state` se
ejecuta después. La copia de seguridad contiene `state/secrets`, `state/ca`, `state/certs`,
`state/customers.json` y los volúmenes indicados arriba. `etc/state-exclude.conf` excluye la
fuente de vulnerabilidades, de unos 7 GB.

`restore-module` copia de vuelta la configuración y ejecuta `configure-module`, que emite los
certificados que lo necesiten e inicia el pod. Después, `restore-snapshot` carga la
instantánea, y se vuelven a cargar el detector, la retención y los paneles. Los agentes
conservan sus claves y se reconectan al mismo nombre de host.

`clone-module` copia todos los ajustes, incluidas la retención, las notificaciones y Telegram.

## Actualización

`update-module.d` ejecuta en orden:

| Paso | Hace |
| --- | --- |
| `10migrate_rc2` | traslada los volúmenes de un módulo `5.0.0-rc1` a la estructura de `5.0.0-rc2`, añade el certificado del panel |
| `15migrate_indices` | traslada los índices de `5.0.0-rc2` a la estructura de `5.0.0`, conservando sus documentos |
| `20restart` | reinicia el pod con las nuevas imágenes |
| `30wait_setup` | espera a la preparación del indexador, y vuelve a migrar los índices cuando está bloqueada |
| `40remove_alerting_outputs` | elimina los monitores de Alerting de versiones anteriores, sustituidos por `send-findings` |
| `50provision_content` | vuelve a cargar decodificadores, reglas, retención y paneles |

`15migrate_indices` no hace nada una vez que los índices tienen la estructura de `5.0.0`. El
plugin de preparación del indexador actualiza entonces su mapeo por sí mismo. Mientras la
preparación no esté en `ready`, el servidor no registra ningún evento. Para repararlo a mano:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
runagent -m wazuh1 wait-setup
```

## Acciones

| Acción | Hace |
| --- | --- |
| `configure-module` | configuración, ruta de Traefik, certificados, LDAP, contraseña del administrador, contenido |
| `get-configuration` | lee la configuración, nunca los secretos |
| `get-health` | estado y disco del indexador, detectores detenidos, agentes, caducidad del certificado |
| `get-enrollment-token` | token para un día y hasta 100 agentes |
| `list-agents`, `remove-agent` | agentes con cliente, versión y preparación, revocación |
| `list-customers`, `set-customer`, `remove-customer` | clientes y sus zonas |
| `set-agent-customer` | mueve un agente a otro cliente |
| `list-telegram-chats`, `test-telegram` | busca los chats del bot, envía una prueba |
| `renew-certificates` | vuelve a emitir los certificados |
| `clone-module`, `restore-module` | copia y restauración |
