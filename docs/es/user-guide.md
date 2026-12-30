# Guía del usuario

[English](../user-guide.md) · [Français](../fr/user-guide.md) · **Español** · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Esta guía es para la persona que lee las alertas: un equipo de seguridad, o un administrador que
vigila los servidores. Su administrador le da la dirección, como `https://wazuh.example.org/`, y
una cuenta. También está dirigida a los clientes que solo reciben las alertas de inicio de sesión
por correo o Telegram.

## Iniciar sesión

Abra la dirección e inicie sesión con su cuenta del dominio, o con la cuenta local `admin`. Un
miembro del grupo de administradores puede cambiarlo todo. Un miembro del grupo de solo lectura
ve los eventos, los hallazgos y los agentes, pero no cambia nada.

## Eventos y hallazgos

```mermaid
flowchart LR
    L["Log line<br/>from a server"] --> E["Event<br/>stored, searchable"]
    E -- "a rule matches" --> F["Finding<br/>the alert"]
    F --> N["Email, Telegram,<br/>HTTPS export"]
```

Cada línea de registro que envían los servidores se convierte en un evento, con campos como
usuario, IP de origen o URL. Cuando una regla coincide con un evento, Wazuh almacena un
hallazgo. Esa es la alerta. Cada hallazgo tiene un nivel: informativo, bajo, medio, alto o
crítico.

## Paneles

Abra Explore > Dashboards (Explorar > Paneles). El módulo ofrece diez:

| Panel | Contenido |
| --- | --- |
| NS8 - Journal | todas las líneas de registro, como `journalctl` |
| NS8 - Logins | inicios de sesión y fallos en todos los servicios, con un mapa de cada uno |
| NS8 - Web | códigos de estado, errores, escaneos, con mapas de los visitantes y de los escáneres |
| NS8 - CrowdSec | ataques y bloqueos: contadores, dos mapas y, bajo cada mapa, una tabla por dirección |
| NS8 - Fleet | alertas por nivel, regla y táctica MITRE, último informe y tiempo de actividad por servidor |
| NS8 - System changes | cambios en cuentas, grupos, servicios y cortafuegos |
| NS8 - Mail | correo enviado y rechazado, spam, virus, con mapas de los países de origen |
| NS8 - Directory | inicios de sesión y cambios del dominio Samba |
| NS8 - Telephony | inicios de sesión fallidos en NethVoice, con un mapa |
| NS8 - Proxmox | inicios de sesión de Proxmox VE, tareas, copias de seguridad, máquinas eliminadas, con un mapa |

Cada panel tiene un selector Customer (cliente) y otro Agent (agente). Journal, Logins y
Telephony tienen además un selector Application (aplicación), para elegir un módulo de NS8 como
`mail1`. Web tiene un selector Site (sitio). Logins, Web, CrowdSec y Telephony tienen un
selector Country (país). Para ocultar un país, elíjalo, haga clic en su filtro y elija
Exclude results (Excluir resultados).

Los países y las ciudades proceden de GeoIP, solo para las direcciones públicas. Los mapas
necesitan acceso a Internet en su navegador. El mapa Successful logins muestra un círculo por
ciudad, con su nombre y su país al pasar el ratón. Un clic en un círculo filtra por esa ciudad.

Las tablas de registros cargan las 10000 líneas más recientes, 50 por página. Reduzca el
intervalo de tiempo para ver líneas más antiguas. Si necesita más líneas, pida una exportación a
su administrador.

NS8 - Fleet oculta los hallazgos rutinarios con el filtro `Routine findings hidden`: servicios
que arrancan o se detienen sin error, bloqueos de CrowdSec y similares. Quite el filtro para
verlos.

NS8 - Directory permanece vacío hasta que su administrador active la auditoría de Samba.

Su administrador puede volver a cargar los paneles en cualquier momento, y entonces se pierde
un cambio hecho en la interfaz. Clone un panel antes de editarlo.

## Correo

Cuando su administrador lo ha activado, usted recibe un correo cada 5 minutos con los nuevos
hallazgos, a partir de un nivel mínimo. Si no hay nada nuevo, no hay correo. El asunto nombra el
servidor, como `Wazuh: 12 new findings on wazuh.example.org`.

Los hallazgos se agrupan por cliente y después por servidor, con un recuento por regla:

```text
12 new findings.

Customer acme

r1-node1
  2 x User account kuma13 deleted
  1 x Group deleted - kuma13

Open the dashboard: https://wazuh.example.org/
```

Algunos hallazgos tienen su propio bloque:

- Los inicios de sesión desde fuera de las zonas permitidas de un cliente aparecen los primeros
  en su bloque, completos, sea cual sea el nivel mínimo.
- Los archivos modificados hasta 13 horas después de la instalación, actualización o eliminación
  de un paquete en el mismo servidor se cuentan como cambios de archivos tras actualizaciones de
  paquetes, aparte de los nuevos hallazgos. Lo más frecuente es que se deban a la propia
  actualización. El análisis de archivos se ejecuta cada 12 horas, así que un cambio de una
  actualización nocturna aparece en el siguiente análisis. Una actualización del núcleo de NS8
  no es una actualización de paquetes: sus archivos siguen entre los nuevos hallazgos.

Los eventos rutinarios de NS8 no aparecen en el correo: servicios que se detienen sin error,
bloqueos de CrowdSec, vulnerabilidades. Búsquelos en los paneles.

Tras una interrupción de más de un día, los hallazgos más antiguos se cuentan en el correo pero
no se enumeran. Búsquelos en NS8 - Fleet.

## Telegram

El chat de administración recibe el mismo resumen que el correo, al mismo tiempo. Cada mensaje
empieza por el nombre del servidor, ya que un chat puede recibir las alertas de varios
servidores.

## Alertas de inicio de sesión para un cliente

Su administrador puede indicar los países o continentes desde los que inician sesión los
usuarios de su empresa. Cuando uno de sus usuarios inicia sesión desde una dirección pública de
otro lugar, usted recibe un correo, o un mensaje de Telegram en su chat:

```text
Logins of acme from outside its allowed zones (Europe (continent), Canada (CA)):

2026-10-16 07:35 UTC  root on ssh from 86.201.48.4 (Paris, France), server mail1

Each user, address and service is reported once a day.
```

La línea indica la hora, el usuario, el servicio, la dirección y su ubicación, y el servidor. Si
no reconoce este inicio de sesión, cambie la contraseña de ese usuario e informe a su
administrador.

Los inicios de sesión desde su LAN o una VPN nunca se notifican: no tienen país.
