# Guía del administrador

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · **Español** · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Esta guía es para el administrador de NS8 que gestiona el módulo e instala los agentes. La
persona que lee las alertas tiene su propia [guía del usuario](user-guide.md). El funcionamiento
interno del módulo se describe en [arquitectura](architecture.md).

Los ejemplos usan la instancia `wazuh1`.

## Instalación

Dé al módulo su propio nodo, fuera de los clústeres que vigila. El nodo necesita al menos 6 GB
de RAM, 50 GB de disco y acceso a Internet: Wazuh descarga sus reglas y su fuente de
vulnerabilidades.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `wazuh1`.

Durante la instalación, los volúmenes `wazuh-indexer-data`, `wazuh-snapshots` y `wazuh-logs` se
pueden colocar en un disco adicional. El volumen de instantáneas contiene una copia de los
índices antes de cada copia de seguridad, así que manténgalo junto a los datos del indexador.

Configure `vm.max_map_count=262144` en el nodo si puede. Con el valor predeterminado de Rocky
Linux (65530) el indexador sigue funcionando, un poco más lento.

Solo puede ejecutarse una instancia en un nodo: los puertos de los agentes 1514, 1515 y 1517
son fijos.

## Páginas del módulo

**Estado** muestra el estado del indexador, los agentes, el uso del disco y la caducidad del
certificado de los agentes. Avisa a partir del 80% del disco.

**Configuración** contiene el nombre de host, Let's Encrypt, la contraseña del administrador, el
dominio de usuarios, la retención, la exportación y las notificaciones por correo y Telegram.

**Agentes** crea tokens de inscripción, enumera los agentes con su cliente y su versión, y
proporciona el comando de actualización de cada uno.

**Clientes** define las zonas de inicio de sesión permitidas de cada cliente, y quién recibe sus
alertas.

## Configuración

Rellene la página Configuración, o ejecute `configure-module`:

```sh
api-cli run module/wazuh1/configure-module --data - <<EOF
{
  "host": "wazuh.example.org",
  "lets_encrypt": true,
  "ldap_domain": "example.org",
  "ldap_admin_group": "wazuh-admins",
  "ldap_readonly_group": "wazuh-readers",
  "admin_password": "Change.Me-2026",
  "index_unclassified_events": false,
  "export_url": "",
  "notify_enabled": true,
  "notify_recipients": ["soc@example.org"],
  "notify_sender": "",
  "notify_min_level": "medium",
  "retention_days": 365,
  "telegram_token": "123456789:AAH-example",
  "telegram_enabled": true,
  "telegram_admin_enabled": true,
  "telegram_chat_id": "-1001234567890"
}
EOF
```

Lea la configuración con `api-cli run module/wazuh1/get-configuration`.

`configure-module` escribe todos los ajustes en cada llamada. Un campo que omita vuelve a
quedar vacío o a false. Solo `admin_password`, `export_token`, `telegram_token` y
`retention_days` conservan su valor guardado cuando se omiten. Envíe el objeto completo, como
hace el ejemplo.

### Campos

- `host`: nombre de host público del panel, con al menos un punto. Los agentes se conectan a él.
  No debe estar usado por otra ruta de Traefik. No se puede cambiar mientras haya agentes
  inscritos.
- `lets_encrypt`: certificado Let's Encrypt para el panel (true/false). Necesita un nombre
  público que apunte al nodo.
- `admin_password`: contraseña de la cuenta local `admin`. La página Configuración la pide la
  primera vez. Omítala para conservar la actual. De 12 a 64 caracteres, con una letra
  mayúscula, una letra minúscula, un dígito y un símbolo. Solo se admiten letras, dígitos y
  `. , _ + : @ % ^ = ~ -`.
- `ldap_domain`: dominio de usuarios autorizado a iniciar sesión, OpenLDAP o Samba AD. Vacío
  para desactivarlo.
- `ldap_admin_group`: grupo de ese dominio con el rol de administrador.
- `ldap_readonly_group`: grupo opcional con acceso de solo lectura.
- `index_unclassified_events`: conservar también los registros que ningún decodificador conoce
  (true/false). Es sobre todo ruido. Déjelo desactivado.
- `retention_days`: días durante los que se conservan los eventos y los hallazgos, de 30 a 3650,
  365 de forma predeterminada.
- `notify_enabled`: enviar por correo los nuevos hallazgos cada 5 minutos (true/false).
  Necesita al menos un destinatario y el smarthost del clúster.
- `notify_recipients`: direcciones que reciben el correo.
- `notify_sender`: dirección del remitente. Vacío significa `wazuh@<host>`. Algunos smarthosts
  la rechazan. En ese caso, indique una dirección real.
- `notify_min_level`: nivel más bajo que se envía por correo: `low`, `medium` (predeterminado),
  `high` o `critical`.
- `telegram_token`: token del bot de Telegram, de BotFather. Omítalo para conservar el
  guardado. Envíe `""` para eliminarlo.
- `telegram_enabled`: activar el bot (true/false). Si está desactivado, ningún chat recibe nada,
  ni el de administración ni los de los clientes.
- `telegram_admin_enabled`: enviar el resumen de hallazgos al chat de administración
  (true/false). Necesita `telegram_chat_id`.
- `telegram_chat_id`: chat de administración. Un ID de grupo como `-1001234567890`, un ID de
  usuario o un canal público como `@name`.
- `export_url`: dirección HTTPS que recibe los nuevos hallazgos como JSON, cada minuto. Vacío
  para desactivarlo.
- `export_token`: token bearer opcional para la exportación. Omítalo para conservar el guardado.
  Envíe `""` para eliminarlo.

Guardar la configuración no reinicia nada, salvo que haya cambiado el certificado de los
agentes, por ejemplo tras un cambio de nombre de host, o que un servicio esté detenido.

### Iniciar sesión con un dominio de usuarios

Con un dominio de usuarios, el panel comprueba los inicios de sesión a través del proxy LDAP de
NS8:

| Grupo | Indexador | API de Wazuh |
| --- | --- | --- |
| `ldap_admin_group` | `all_access` | `administrator` |
| `ldap_readonly_group` | `readall`, `kibana_user` | `readonly` |

La cuenta local `admin` siempre funciona, incluso cuando el dominio está caído. Cuando cambia la
contraseña de enlace (bind) del dominio, el módulo actualiza sus ajustes LDAP por sí mismo.

## Agentes

### Tokens de inscripción

Cree un token en la página Agentes, o con:

```sh
api-cli run module/wazuh1/get-enrollment-token --data '{"max_uses": 1, "group": "acme", "description": "web server"}'
```

- `group` (obligatorio): el cliente de los servidores inscritos con este token. Letras, dígitos,
  puntos, guiones y guiones bajos, hasta 128. No puede ser `default`. Se crea si no existe.
- `max_uses`: cuántos agentes pueden inscribirse con él, de 1 a 100, 1 de forma predeterminada.
- `description`: texto libre para reconocer el token.

Un token sirve durante un día. Contiene la dirección del servidor y la autoridad de
certificación. Los agentes inscritos siguen conectados después de que caduque.

### Instalación en Linux

En Debian, Ubuntu, Rocky Linux, AlmaLinux o RHEL (x86_64 o aarch64), ejecute como root:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/main/scripts/install-agent.sh | sudo WAZUH_ENROLLMENT_TOKEN='<token>' bash
```

La página Agentes proporciona el comando completo. El script instala el paquete del agente,
inscribe el agente y lo inicia. El servidor debe responder en TCP 1514, 1515 y 1517, y su
nombre de host debe resolverse desde el agente. El script solo comprueba el puerto 1517, y avisa
cuando no responde.

El servidor necesita `curl`. También necesita `python3` para leer el diario del sistema y para
definir las exclusiones de análisis descritas más abajo. Sin él, esos pasos se omiten con un
aviso.

Las opciones van después de `bash -s --`:

- `--token VALUE`, `--token-file FILE`: indicar el token como opción, o leerlo de un archivo.
- `--name NAME`: nombre del agente. Predeterminado: el FQDN o, si no lo hay, el nombre de host. Solo
  letras, dígitos, puntos, guiones y guiones bajos.
- `--group GROUP`: cliente del servidor. El token ya indica uno.
- `--version VERSION`, `--package-url URL`: instalar otro paquete del agente.
- `--sha256 HASH`: suma de verificación esperada del paquete. La firma de Wazuh se comprueba
  siempre, salvo en un deb indicado con `--package-url`: use esta opción para él.
- `--no-start`: configurar el agente sin iniciarlo.
- `--force`: volver a inscribir un agente que ya tiene una clave, por ejemplo tras una
  revocación.
- `--update`: actualizar un agente inscrito, sin necesidad de token. No se puede combinar con `--force`.
- `--help`: enumerar las opciones.

Un nodo NS8 es un host Linux como cualquier otro. El agente no es un módulo de NS8, porque
necesita root en el host.

### Lo que el script configura en el agente

En un nodo NS8, el agente lee el diario del sistema a través de `/var/ossec/bin/ns8-journal`.
Las líneas simples de journald no indican qué módulo las escribió: mail1 registra como dovecot,
postfix y rspamd. ns8-journal añade el nombre del módulo, así los paneles tienen un selector
Application. Se ejecuta cada 10 segundos y envía hasta 5000 líneas por ejecución. Guarda su
posición en `/var/ossec/var/ns8-journal.cursor`, así que no se pierde ninguna línea. Las líneas
del sistema anfitrión reciben la aplicación `system`.

En todos los hosts Linux, el agente ejecuta `/var/ossec/bin/ns8-uptime` al arrancar y después
cada hora. El inventario de Wazuh no incluye el tiempo de actividad. NS8 - Fleet muestra el
tiempo de actividad y el último arranque de cada servidor.

El script también recorta el ruido rutinario:

- Rootcheck omite las imágenes de contenedor en un nodo NS8: sus capas contienen a propósito
  archivos en los que cualquiera puede escribir. En un contenedor LXC no analiza `/dev`, donde
  LXC guarda sus propios archivos.
- La integridad de archivos omite `/etc/pki/ca-trust/extracted/pem/directory-hash` en todos los
  hosts. Una actualización de ca-certificates reescribe todos los archivos de esa ruta. Los
  archivos de certificados de CA (CA bundles) siguen vigilados.
- El registro de auditoría omite los arranques y paradas rutinarios de un nodo NS8: los
  temporizadores de copia de seguridad y de métricas, dnf-makecache, logrotate, las sesiones de
  root y algunos más. Generaban unos 730 hallazgos al día por nodo. Solo se omite un éxito de
  systemd: una unidad fallida, sshd, firewalld o cualquier otra unidad se mantiene. También
  omite el bouncer de CrowdSec cuando añade o quita una dirección bloqueada, unos 80 hallazgos
  al día por nodo. Un cambio en una regla o en una tabla se mantiene. Esto requiere un registro
  de auditoría en `/var/log/audit/audit.log`. Debian no tiene ninguno de forma predeterminada.

### Protección del agente

El servidor no debe cambiar lo que ejecuta un agente. Si alguien toma el control del servidor,
no debe obtener root en los agentes. El script desactiva tres funciones de Wazuh en todos los
agentes:

- Configuración remota: `agent.remote_conf=0` en `/var/ossec/etc/local_internal_options.conf`.
  Un `agent.conf` compartido desde el servidor podría hacer que el agente leyera cualquier
  archivo como root y lo enviara.
- Respuesta activa: `<active-response><disabled>yes</disabled>`. El módulo no la usa, porque
  CrowdSec ya bloquea.
- Actualización remota: `<agent-upgrade><enabled>no</enabled>`. El agente solo se actualiza con
  el script.

`--update` aplica todos los ajustes de esta sección y de la anterior a los agentes instalados
antes.

### Windows y macOS

El script solo cubre Linux. Instale el agente con la
[documentación de Wazuh](https://documentation.wazuh.com/current/installation-guide/wazuh-agent/index.html),
y luego inscríbalo con el mismo token. La protección anterior no se aplica: configúrela a mano.
Estos agentes nunca muestran Configuración obsoleta.

### Actualizar los agentes

El script no añade el repositorio de Wazuh, así que las actualizaciones del sistema no tocan el
agente. Es intencionado: un agente no debe ser más reciente que su servidor.

La página Agentes muestra dos etiquetas:

- Desactualizado: el agente ejecuta una versión de Wazuh más antigua que la del servidor.
- Configuración obsoleta: el agente ejecuta la versión correcta, pero lo configuró un script más
  antiguo. Una nueva versión del módulo puede cambiar lo que el script configura en el agente,
  como la protección anterior.

El Comando de actualización de un agente proporciona el comando que se debe ejecutar en él como
root. Descarga el script de la versión del módulo, o de `main` en una compilación de desarrollo:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/<module version>/scripts/install-agent.sh | sudo bash -s -- --update --version 5.0.0
```

`--update` instala `--version`, aplica los ajustes del script y reinicia el agente. Conserva la
clave y la inscripción. El paquete se sustituye cuando su contenido es distinto, porque una
versión candidata y la versión final pueden tener el mismo número de versión. Tras una
actualización, la etiqueta Configuración obsoleta puede permanecer hasta una hora.

#### Muchos agentes: Ansible

El módulo nunca ejecuta la actualización por sí mismo. Con muchos agentes, ejecute el mismo
comando desde Ansible, o desde cualquier herramienta que ya utilice. El playbook
[scripts/ansible/update-agents.yml](../../scripts/ansible/update-agents.yml) actualiza el 20% de
los agentes cada vez y se detiene en el primer fallo. Se conecta como un usuario que puede
convertirse en root.

```ini
[wazuh_agents]
web1.example.com
mail.example.com
```

```sh
ansible-playbook -i inventory.ini scripts/ansible/update-agents.yml \
    -e module_tag=1.2.0 -e wazuh_version=5.0.0
```

`module_tag` es la versión del módulo que figura en la página Acerca de. `wazuh_version` es la
`--version` del Comando de actualización. Ambas son obligatorias. Cuando los clientes ejecutan
servidores distintos, defina las dos por grupo en el inventario.

### Revocar un agente

En la página Agentes, Revocar elimina el agente del servidor. Sus eventos pasados permanecen. El
servicio sigue ejecutándose en el host hasta que lo elimine allí. Para recuperarlo, vuelva a
ejecutar el script con un token nuevo y `--force`. El servidor rechaza dos agentes con el mismo
nombre, así que revoque primero el antiguo.

```sh
api-cli run module/wazuh1/list-agents
api-cli run module/wazuh1/remove-agent --data '{"id": "001"}'
```

## Clientes

A menudo un solo servidor vigila a varios clientes. Un cliente es un grupo de agentes de Wazuh.
Un agente pertenece a un solo cliente. El token lo indica en la inscripción. Un agente instalado
a mano sin `--group` queda en `default`, que no es ningún cliente.

Un nombre de cliente contiene letras, dígitos, puntos, guiones y guiones bajos, hasta 128. Se
distinguen mayúsculas y minúsculas: `acme` y `Acme` son dos clientes.

Para mover un servidor, use Cambiar el cliente en el menú del agente. El agente conserva su id.
Los eventos pasados conservan el cliente anterior. El cliente de destino se crea si no existe.

Un cliente se puede eliminar cuando ya no tiene agentes. Sus zonas, sus destinatarios y su chat
de Telegram se eliminan con él.

```sh
api-cli run module/wazuh1/list-customers --data '{}'
api-cli run module/wazuh1/set-agent-customer --data '{"id": "001", "customer": "acme"}'
api-cli run module/wazuh1/remove-customer --data '{"name": "acme"}'
```

### Zonas de inicio de sesión

En la página Clientes, asigne a un cliente sus países o continentes permitidos. Un inicio de
sesión correcto desde una dirección pública fuera de ellos genera un hallazgo. Los destinatarios
del cliente reciben un correo, y su chat de Telegram un mensaje si tiene uno. Los destinatarios
de administración y el chat de administración también lo reciben, sea cual sea el nivel mínimo.
Cada usuario, dirección y servicio se notifica una vez al día.

```sh
api-cli run module/wazuh1/set-customer --data '{"name": "acme", "zones": ["@EU", "CA"], "recipients": ["soc@acme.example"], "telegram_enabled": true, "telegram_chat_id": "-1001234567890"}'
```

- `name`: el cliente. Ya debe existir: lo crea un token o Cambiar el cliente.
- `zones` (obligatorio): códigos de país ISO como `FR`, o continentes con `@`: `@AF`, `@AN`,
  `@AS`, `@EU`, `@NA`, `@OC`, `@SA`. `NA` sin arroba es Namibia; `@NA` es América del Norte. Vacío
  para dejar de vigilar.
- `recipients` (obligatorio): direcciones del cliente, además de las de administración. Puede
  estar vacío.
- `telegram_enabled`, `telegram_chat_id`: el chat de Telegram del cliente. Solo recibe mensajes
  mientras el bot del módulo está activado.

Un cliente sin zonas no se vigila, y tampoco un agente en `default`. Los inicios de sesión desde
una LAN o una VPN no tienen país y no se comprueban.

| Servicio | Usuario en la alerta | Requiere |
| --- | --- | --- |
| Dovecot, SMTP, SSH, administración de NS8, Proxmox, SOGo | nombre de usuario | nada |
| Roundcube | correo | su opción `log_logins`, activada desde NethServer/ns8-roundcubemail#143 |
| Nextcloud | correo | un nivel de registro de 1 (info) o inferior |
| WebTop | nombre de usuario | WebTop 5.27.5 o posterior, que escribe una línea de registro `webtop-auth` |

## Notificaciones

Un temporizador envía los nuevos hallazgos: cada minuto a la dirección de exportación, cada 5
minutos por correo y Telegram. Mantiene un cursor por canal, así que no se pierde nada cuando el
pod se detiene o el destino está caído. Un hallazgo puede enviarse dos veces, nunca cero veces.

El correo y Telegram recuperan como máximo un día. Tras una interrupción más larga, los
hallazgos más antiguos se cuentan pero no se envían. La exportación no tiene límite. Un canal
nuevo empieza en el momento en que se activa: los hallazgos pasados no se envían.

### Correo

El correo pasa por el smarthost del clúster. La guía del usuario muestra lo que contiene. Los
eventos rutinarios de NS8 no aparecen en él, pero sí en la exportación:

- los servicios que se detienen o desaparecen sin error, y los arranques correctos,
- los bloqueos de CrowdSec y sus cambios de reglas del cortafuegos,
- las vulnerabilidades,
- los cambios de Proxmox en `/etc/pve`, la línea sudo de anacron y las firmas de spam de ClamAV.

Un servicio que no consigue arrancar se envía por correo cuando `notify_min_level` es `low` o
`medium`. También se envía por correo la parada de firewalld, ssh, auditd, chrony, wazuh-agent o
del servicio de CrowdSec.

### Telegram

Un solo bot envía todos los mensajes de Telegram de la instancia. El chat de administración
recibe el mismo resumen que el correo, con el mismo nivel mínimo. Cada chat de cliente recibe
solo sus inicios de sesión desde fuera de las zonas permitidas.

Para configurarlo:

1. Cree un bot con [@BotFather](https://t.me/BotFather) y copie su token.
2. Añada el bot al grupo o canal de administración. En un canal, hágalo administrador. Para un
   chat privado, envíele un mensaje.
3. En Configuración, pegue el token y active el bot.
4. Haga clic en Buscar chats. Enumera los chats a los que se unió el bot o desde los que recibió
   un mensaje durante el último día. Elija uno, o escriba su ID a mano.
5. Envíe un mensaje de prueba y después guarde.

Para un cliente, añada el bot a su chat, luego elija el chat en la página Clientes y active sus
alertas de Telegram.

Cada chat mantiene su propio cursor: un chat caído reintenta por separado, y nunca hace que otro
envíe dos veces. Un chat de cliente que rechaza el bot de forma definitiva se omite.

Buscar chats solo lee las actualizaciones del bot. No las confirma, así que un bot compartido
con otra aplicación sigue funcionando. Falla si un webhook ya las lee. En ese caso, escriba el
ID del chat a mano.

Eliminar el token desactiva el bot y borra todos los ID de chat.

```sh
api-cli run module/wazuh1/list-telegram-chats --data '{}'
api-cli run module/wazuh1/test-telegram --data '{"chat_id": "-1001234567890"}'
```

### Exportación HTTPS

La exportación envía mediante POST lotes de hasta 100 hallazgos a `export_url`, con
`export_token` como token bearer:

```json
{"source": "ns8-wazuh", "host": "wazuh.example.org", "findings": [{"_id": "...", "_index": "...", "_source": {}}]}
```

## Auditoría de Samba

El módulo samba no registra los inicios de sesión de forma predeterminada. Para rellenar
NS8 - Directory, active la auditoría una vez en el nodo de samba. Sustituya `samba1` por su
instancia:

```sh
runagent -m samba1 podman exec samba-dc sh -c 'echo "log level = 0 auth_json_audit:3 dsdb_json_audit:5 dsdb_password_json_audit:5 dsdb_group_json_audit:5" >> /etc/samba/include.conf'
runagent -m samba1 systemctl --user restart samba-dc
```

`include.conf` sobrevive a las actualizaciones de samba. El nodo necesita un agente de Wazuh.

Para desactivarla:

```sh
runagent -m samba1 podman exec samba-dc sed -i '/auth_json_audit/d' /etc/samba/include.conf
runagent -m samba1 systemctl --user restart samba-dc
```

## Añadir su propia detección

El módulo carga sus decodificadores, reglas y paneles desde `imageroot/content/` en cada
configuración y actualización. La lista está en
[arquitectura](architecture.md#contenido-de-detección).

- Para un registro que llega al servidor: añada un decodificador y después una regla, en
  `imageroot/content/`.
- Para un registro que el agente no lee: añada un bloque `<localfile>` en
  `/var/ossec/etc/ossec.conf` en el agente, y reinícielo.
- Para un archivo que se deba vigilar: añádalo al bloque `<syscheck>` del agente.

## Retención y disco

Los eventos y los hallazgos se conservan 365 días de forma predeterminada. Cámbielo en
Configuración > Almacenamiento de registros, de 30 a 3650 días. Un registro puede permanecer
hasta aproximadamente un mes más, o una doceava parte de la retención cuando supera un año. Los
detalles están en [arquitectura](architecture.md#retención).

Planifique primero el disco. Cuente unos 20 MB al día por nodo NS8, más en un servidor de correo
o web con mucha actividad. Para 365 días, prevea unos 8 GB por nodo, más un 20% libre.
Compruebe el ritmo real al cabo de unos días, a partir del tamaño de los índices
`wazuh-events-v5-*`.

La página Estado avisa al 80% del disco. Al 95% el indexador deja de escribir y se pierden los
nuevos registros.

## Exportar eventos

Una tabla de un panel muestra como máximo 10000 líneas, así que no puede mostrar una semana con
mucha actividad. `export-events` recorre todas las líneas que coinciden. Ejecútelo en el nodo
del módulo:

```sh
runagent -m wazuh1 export-events --from now-7d --module mail1 --gzip > mail1.tsv.gz
```

- `--from` (obligatorio), `--to` (predeterminado `now`): una fecha ISO como
  `2026-12-01T00:00:00Z`, o `now-1h`, `now-7d`.
- `--agent`, `--module`, `--program`: nombre del agente, módulo de NS8 como `mail1`, programa
  como `postfix/smtp`. Repita uno para coincidir con cualquiera de sus valores.
- `--contains`: palabras que la línea de registro debe contener, en este orden, sin distinguir
  mayúsculas y minúsculas.
- `--all-events`: todos los eventos, no solo el diario de NS8.
- `--format`: `tsv` (predeterminado) o `ndjson`. TSV contiene la hora, el agente, el módulo, el
  programa y la línea de registro. Las tabulaciones, los saltos de línea y las barras invertidas
  dentro de un campo se escriben `\t`, `\n`, `\r` y `\\`. NDJSON contiene todos los campos.
- `--gzip`: comprimir la salida.
- `--count`: mostrar solo el número de líneas. Ejecútelo primero: un servidor con mucha
  actividad genera millones de líneas a la semana.

Ejemplos:

```sh
# How many lines yesterday on one server
runagent -m wazuh1 export-events --from now-1d --agent web.acme.example --count

# Mail sent and rejected for one address over a week
runagent -m wazuh1 export-events --from now-7d --module mail1 --program postfix/smtp --contains john@acme.example > john.tsv

# Failed SSH logins on every server during one day
runagent -m wazuh1 export-events --from 2026-12-01T00:00:00Z --to 2026-12-02T00:00:00Z --program sshd-session --contains "invalid user" > ssh.tsv

# One month of Nextcloud logs, compressed
runagent -m wazuh1 export-events --from now-30d --module nextcloud1 --gzip > nextcloud1.tsv.gz

# Every field, to read with jq
runagent -m wazuh1 export-events --from now-1h --module traefik1 --format ndjson | jq -r '.message'
```

La exportación solo lee. El progreso se escribe en stderr. Cada exportación deja en el diario
del sistema una línea con sus filtros y el número de líneas, con la etiqueta `export-events`.
Las líneas contienen nombres de usuario, direcciones y direcciones de correo: mantenga el
archivo en privado.

## Nombre de host y certificados

Elija el nombre de host una sola vez. Los agentes lo comprueban en el certificado del servidor.
`configure-module` rechaza un nombre nuevo mientras haya agentes inscritos.

El módulo crea una autoridad de certificación interna. Esta firma los certificados del indexador
y de los puertos de los agentes. Todos duran 10 años. Los agentes fijan la autoridad en la
inscripción: una nueva implica que todos los agentes deben inscribirse de nuevo. Conserve la
copia de seguridad: contiene la clave.

El módulo vuelve a emitir un certificado por sí mismo cuando cambia el host, después de una
restauración, o cuando falta alguno. Para volver a emitirlos todos a mano, la autoridad se
mantiene y el pod se reinicia:

```sh
api-cli run module/wazuh1/renew-certificates --data '{}'
```

Let's Encrypt solo cubre el panel.

## Actualizar desde 5.0.0-rc2

La versión 1.3.4 y las inmediatamente anteriores ejecutan Wazuh `5.0.0-rc2`. La siguiente
versión ejecuta la `5.0.0` final. La actualización traslada los datos del servidor a la nueva
estructura. No está probada desde `5.0.0-rc1`: en ese caso, instale un servidor nuevo.

1. Haga una instantánea de la máquina virtual, o ejecute una copia de seguridad. No hay vuelta
   atrás después de la actualización.
2. Actualice el módulo desde el Centro de Software. Tarda unos 5 minutos. Se pierden los
   registros recibidos mientras el servidor se reinicia y carga sus reglas, de 2 a 4 minutos.
   Los eventos antiguos, los hallazgos y el inventario permanecen.
3. Al cabo de unos 10 minutos, abra la página Estado. No debe mostrar ningún mensaje sobre el
   indexador. Si lo muestra, siga [Resolución de problemas](#resolución-de-problemas).
4. Actualice cada agente que muestre Configuración obsoleta, con su
   [Comando de actualización](#actualizar-los-agentes). Un agente que aún ejecuta rc2 sigue enviando
   sus registros, así que esto puede esperar.
5. Instale el paquete `5.0.0` sobre el antiguo en los agentes de Windows y macOS. La página
   Agentes nunca los marca.
6. Ejecute una nueva copia de seguridad. Una copia de seguridad hecha con `5.0.0-rc2` necesita
   las imágenes de esa versión, y Docker Hub ya no las ofrece.

La actualización de un módulo detenido no traslada los datos. Inicie el módulo y después ejecute
los comandos de [Resolución de problemas](#resolución-de-problemas).

## Copia de seguridad, restauración y clonación

La copia de seguridad de NS8 cubre el módulo: una instantánea de los eventos, hallazgos y
paneles, además de la configuración, los clientes, los secretos, la autoridad de certificación y
las claves de los agentes. La fuente de vulnerabilidades, de unos 7 GB, se descarga de nuevo.

Una restauración en otro nodo devuelve el mismo servidor, con su configuración. Apunte el nombre
DNS al nuevo nodo: los agentes se reconectan sin un token nuevo. Una clonación también copia la
configuración.

Una restauración, una clonación y un traslado desactivan Let's Encrypt, porque el DNS puede
seguir apuntando al nodo antiguo. Actívelo de nuevo en Configuración cuando el nombre de host
apunte al nuevo.

## Desinstalación

```sh
remove-module --no-preserve wazuh1
```

Los agentes siguen ejecutándose en los servidores. Elimínelos allí.

## Resolución de problemas

`get-health` devuelve lo que muestra la página Estado: el estado del indexador, su preparación y
el uso del disco, los detectores detenidos, el número de agentes, activos y desconectados, y la
caducidad del certificado de los agentes.

```sh
api-cli run module/wazuh1/get-health
```

La página Estado indica que el indexador no está listo: el servidor no registra eventos nuevos.
`setup` es `failed`, o `content_error` explica por qué se rechazan las reglas de detección.
`running` es normal durante unos minutos después de un arranque. Pasados 15 minutos, o cuando
sea `failed`, repare el indexador. Se reinicia, y sus documentos permanecen:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
```

La página Estado indica que un detector está detenido: no genera ninguna alerta. Wazuh perdió el
alias del índice que contiene sus consultas, lo que ocurre durante una actualización desde
`5.0.0-rc2`. El módulo lo busca cada 5 minutos y lo repara. Si el aviso permanece más de 15
minutos, averigüe el motivo:

```sh
journalctl -t repair-detectors
```

También puede repararlo a mano. Busque el índice, con el nombre del detector en lugar de
`wazuh-ioc`:

```sh
q() { runagent -m wazuh1 podman exec wazuh-indexer curl -sk --cert /usr/share/wazuh-indexer/config/certs/admin.pem --key /usr/share/wazuh-indexer/config/certs/admin-key.pem -X "$1" "https://localhost:9200/$2"; }
q GET '_cat/aliases/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=alias,index'
q GET '_cat/indices/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=index&expand_wildcards=all'
```

El primer comando no debe mostrar nada. Después, borre cada índice del segundo, por su nombre
exacto. Contienen las consultas del detector, no los registros ni las alertas:

```sh
q DELETE '.opensearch-sap-wazuh-ioc-detectors-queries-optimized-<id>-000001'
```

Wazuh los vuelve a crear con el alias en uno o dos minutos, y el aviso desaparece.

Un agente permanece desconectado: compruebe desde el agente que el nombre de host se resuelve y
que TCP 1514, 1515 y 1517 responden. Después, lea `/var/ossec/logs/ossec.log` en el agente.

No llega ningún correo: compruebe el smarthost del clúster y después pruebe con un
`notify_sender` real. Algunos smarthosts rechazan `wazuh@<host>`.

Buscar chats falla: un webhook lee las actualizaciones del bot. Escriba el ID del chat a mano.

Los paneles están vacíos después de una instalación: el indexador necesita unos minutos para
arrancar, y Wazuh descarga sus reglas de Internet. Compruebe `get-health`.
