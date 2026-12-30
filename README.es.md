# ns8-wazuh

[English](README.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Deutsch](README.de.md)

Un servidor [Wazuh](https://wazuh.com) 5 central para [NethServer 8](https://github.com/NethServer/ns8-core).
Los agentes de Wazuh de sus servidores le envían sus registros. El servidor los decodifica,
genera alertas y lo conserva todo, con búsqueda disponible, durante un año de forma
predeterminada. Las nuevas alertas salen por correo, Telegram o hacia una dirección HTTPS.

Ejecútelo en su propio nodo, fuera de los clústeres que vigila. El módulo ejecuta Wazuh `5.0.0`.
El plan y los puntos pendientes están en [docs/PLAN.md](docs/PLAN.md) (en inglés).

```mermaid
flowchart LR
    subgraph W["Watched servers"]
        A["wazuh-agent<br/>journal, files, packages"]
    end
    subgraph NS8["NS8 node running this module"]
        M["manager<br/>receives the lines"]
        I["indexer<br/>decodes, raises alerts, stores"]
        D["dashboard"]
        T["Traefik :443"]
        S["send-findings<br/>timers"]
        M --> I
        D --> I
        T --> D
        S --> I
    end
    A -- "TCP 1514, 1515, 1517<br/>TLS, agent to server" --> M
    B[Browser] -- "https://host/<br/>local admin or LDAP" --> T
    S -- "email, Telegram,<br/>HTTPS export" --> O[Your team]
```

El agente se ejecuta en cada servidor vigilado. Lee el diario del sistema, vigila los cambios en
los archivos, enumera los paquetes y comprueba la configuración. Siempre es él quien se conecta
al servidor, nunca al revés. Por eso solo el nodo de Wazuh necesita puertos de entrada abiertos.

El indexador convierte cada línea en campos, como usuario, IP de origen o URL, y la almacena
como un evento. Cuando una regla coincide con un evento, almacena un hallazgo: esa es la alerta.
El panel muestra los eventos, los hallazgos y los agentes. El módulo añade decodificadores,
reglas y diez paneles para las aplicaciones de NS8: correo, inicios de sesión, web, CrowdSec,
Samba AD, NethVoice, Proxmox VE y más.

Un solo servidor puede vigilar a varios clientes. Cada agente pertenece a un cliente, y cada
panel tiene un selector Customer (cliente). Un cliente puede recibir una alerta cuando uno de
sus usuarios inicia sesión desde un país fuera de sus zonas permitidas.

## Documentación

- [Guía del administrador](docs/es/admin-guide.md): para el administrador de NS8. Instalación,
  configuración, agentes, clientes, notificaciones, retención, copia de seguridad, exportación
  de eventos, resolución de problemas.
- [Guía del usuario](docs/es/user-guide.md): para la persona que lee las alertas. Inicio de sesión,
  los paneles, los hallazgos, los mensajes de correo y de Telegram.
- [Arquitectura](docs/es/architecture.md): contenedores, puertos, contenido de detección,
  temporizadores, retención, certificados, copia de seguridad y acciones.

## Inicio rápido

El nodo necesita al menos 6 GB de RAM, 50 GB de disco y acceso a Internet.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `wazuh1`. Después, rellene
la página Configuración, o bien:

```sh
api-cli run module/wazuh1/configure-module --data '{"host": "wazuh.example.org", "lets_encrypt": false, "admin_password": "Change.Me-2026"}'
```

Let's Encrypt necesita que `host` sea un nombre de dominio público válido que apunte al nodo.
Ponga `lets_encrypt` a `true` solo en ese caso. Elija el nombre de host una sola vez: los
agentes lo comprueban, y no se puede cambiar mientras haya agentes inscritos.

Abra `https://wazuh.example.org/` e inicie sesión como `admin`. Después, cree un token de
inscripción en la página Agentes y ejecute como root en cada servidor Linux el comando que le
proporciona.

## Limitaciones conocidas

- Una instancia por nodo: los puertos de los agentes 1514, 1515 y 1517 son fijos.
- El script de instalación solo cubre Linux. Los agentes de Windows y macOS se instalan a mano.
- Wazuh descarga sus reglas de Internet. El nodo necesita acceso a Internet.
- El módulo nunca actualiza los agentes. Un administrador ejecuta el comando de actualización
  en cada uno, o con Ansible.
- Un panel modificado en la interfaz se sobrescribe en la siguiente configuración o
  actualización. Clónelo antes de editarlo.
- Al 95% del disco el indexador deja de escribir y se pierden los nuevos registros. La página
  Estado avisa al 80%.

## Pruebas

Las pruebas unitarias de la biblioteca de Python se ejecutan en contenedores, con Python 3.11 y
3.13, las versiones del núcleo de NS8. Solo necesitan podman, y la CI ejecuta el mismo comando
antes de construir la imagen.

```sh
tests/unit/run.sh
```

Las pruebas de Robot Framework de [tests/](tests/) se ejecutan en un nodo NS8, en uno de estos
dos escenarios:

- `install` instala la imagen que se prueba en un nodo limpio.
- `update` instala la versión 1.3.4 con Wazuh `5.0.0-rc2` e inscribe un agente, y luego la
  actualiza a la imagen que se prueba con `update-module`. Docker Hub eliminó las etiquetas rc2, así que
  [tests/rc2-mirror.sh](tests/rc2-mirror.sh) sirve estas imágenes en el nodo de pruebas.

Después, ambos inscriben un agente en el mismo nodo y comprueban las funciones principales. El
nodo necesita acceso a Internet. La CI ejecuta los dos escenarios en una máquina virtual QEMU
después de cada construcción de la imagen. Para ejecutar un escenario a mano, pase
`-v SCENARIO:update` a Robot.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/wazuh:latest
```

El líder ejecuta los comandos. Para instalar el módulo y el agente en otro nodo del clúster:

```sh
ROBOT_ARGS="-v INSTALL_NODE:2 -v INSTALL_ADDR:<node address>" ./test-module.sh <leader address> <image>
```

## Traducciones

La interfaz está traducida al inglés, francés, italiano, alemán, español, portugués, portugués
de Brasil y euskera, en `ui/public/i18n/<lang>/translation.json`. Este README y las páginas de
`docs/` están traducidos al francés, español, italiano y alemán, en `README.<lang>.md` y
`docs/<lang>/`. `docs/PLAN.md` se mantiene en inglés.
