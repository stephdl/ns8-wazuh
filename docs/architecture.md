# Architecture

**English** · [Français](fr/architecture.md) · [Español](es/architecture.md) · [Italiano](it/architecture.md) · [Deutsch](de/architecture.md)

How ns8-wazuh works inside. For the daily use of the module, see the
[admin guide](admin-guide.md).

## Network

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

The pod publishes the dashboard on `127.0.0.1` with the port given by the core, behind Traefik.
It publishes 1514, 1515 and 1517 on every address, and `create-module` opens them in the
firewall. These ports are fixed, so the image label `org.nethserver.max-per-node=1` allows one
instance per node.

The agent always connects to the server. The server never opens a connection to an agent.

## Components

| Container | Image | Role |
| --- | --- | --- |
| `wazuh-manager` | `docker.io/wazuh/wazuh-manager` | receives the agents, keeps their keys and inventory, Wazuh API |
| `wazuh-indexer` | `docker.io/wazuh/wazuh-indexer` | Wazuh engine: decodes the lines, runs the rules, stores events and findings |
| `wazuh-dashboard` | `docker.io/wazuh/wazuh-dashboard` | web interface, dashboards |

The three images are pinned to `5.0.0` in `build-images.sh`.

### Systemd units

`wazuh.service` runs `fix-perms`, creates the pod and starts the three container units. The
indexer heap is 2 GB. `fix-perms` turns off memory mapping of the index files when
`vm.max_map_count` is below 262144.

| Timer | Runs | Does |
| --- | --- | --- |
| `send-findings-export.timer` | every minute | `send-findings --export` |
| `send-findings-email.timer` | every 5 minutes | `send-findings --email`: email, admin and customer Telegram |
| `provision-retention.timer` | every hour | `provision-retention` |
| `repair-detectors.timer` | every 5 minutes | `repair-detectors` |

### Volumes

| Volume | Holds | Backup |
| --- | --- | --- |
| `wazuh-indexer-data` | indices | through a snapshot |
| `wazuh-snapshots` | snapshot repository | yes |
| `wazuh-logs` | manager logs | no |
| `wazuh-etc` | manager configuration, agent keys, groups | yes |
| `wazuh-queue` | manager queues | yes, without the vulnerability feed `vd` |
| `wazuh-api-configuration` | Wazuh API settings | yes |
| `wazuh-multigroups` | agent group data | yes |
| `wazuh-data`, `wazuh-dashboard-config`, `wazuh-dashboard-custom` | rebuilt from the image | no |

The first three can go on an additional disk at install.

## Detection content

Wazuh downloads its own decoders and rules from the Wazuh CTI service. They cover common Linux
services, not NS8 applications. The module adds its own, in `imageroot/content/`, and loads them
at each configuration and update with `provision-content` and `provision-detector`.

| Source | Decoded lines |
| --- | --- |
| SSH, Dovecot, NS8 API server | logins and failures, with user and source IP |
| Postfix, Rspamd | SMTP logins, rejected mail, deliveries, spam |
| Traefik | access lines of the NS8 proxy and of the nginx and apache sites behind it: IP, method, path, status, user agent |
| CrowdSec | alerts and bans |
| Samba AD | domain logins, group, password, account and policy changes |
| SOGo, Roundcube, Nextcloud, WebTop, Matrix, Ejabberd, Mattermost | logins or failures |
| NethVoice | failed SIP, CTI and reports logins |
| Proxmox VE | logins, failures and tasks |
| ns8-uptime | uptime and boot time of each server |

Every journal line is kept, even with no detailed decoder. So is every line of a log file the
agent reads, with the file path as program. With `index_unclassified_events`, the other lines no
decoder knows are kept too.

Thirteen rules, twelve on:

| Rule | Level |
| --- | --- |
| NS8 authentication failure | low |
| NS8 mail authentication failure | informational: mostly password spraying from the Internet |
| NS8 CrowdSec scenario triggered | informational: the address is already banned |
| NS8 mail virus found | low |
| NS8 mail relay denied | low |
| NS8 domain account locked | medium |
| NS8 domain admin group changed | high |
| NS8 domain password reset | low |
| NS8 domain password policy changed | medium |
| NS8 web scan | off: one finding per request. NS8 - Web shows the scans |
| NS8 Proxmox guest destroyed | high |
| NS8 Proxmox backup failed | medium |
| NS8 login from outside the allowed zones | medium |

### Login zones

`provision-zones` writes the allowed zones of each customer into a key-value database of the
engine. The decoder `99-login-zone` runs after the login decoders of the services in the admin
guide table. For a successful login from a public address, it reads the customer from the agent
group and compares the GeoIP country and continent with the zones. Outside them, the rule
`70-login-outside-zones` raises a finding. A customer without zones is not written, and an agent
in `default` has no customer.

### Dashboards

`provision-dashboards` loads the ten dashboards of `imageroot/content/dashboards/` at each
configuration and update, and overwrites them. It also sets `discover:sampleSize` to 10000.

## Findings out: send-findings

```mermaid
flowchart LR
    I[("findings<br/>in the indexer")] --> S["send-findings"]
    S -- "every minute,<br/>batches of 100" --> X["HTTPS export"]
    S -- "every 5 minutes,<br/>noise removed" --> E["admin email"]
    S --> TA["admin Telegram chat"]
    S -- "zone logins only" --> C["customer email<br/>and Telegram"]
```

Each channel keeps its own cursor in the module state: the time of the last finding it sent. A
run reads the findings after the cursor, sends them, then moves the cursor. A failed send leaves
the cursor, so the next run sends again. A finding may go out twice, never zero times. A new
cursor starts at the current time.

Email and Telegram read one day back at most (`MAX_CATCH_UP`). The older findings are only
counted in the message. The export has no limit.

`wazuh_noise.py` holds the routine findings left out of the email and Telegram, and the
`Routine findings hidden` filter of NS8 - Fleet. Login zone findings skip the minimum level and
are deduplicated for one day per customer, user, address and service, on each channel.

A file change found up to 13 hours after a package event on the same agent, and at least one
minute after it, is grouped as a file change after package updates.

## Retention

`provision-retention` rewrites the Wazuh index policies of the event and finding streams. Wazuh
has 16 streams. One index per day would give thousands of indices a year, over the shard limit of
a single node. So each stream rolls over every 30 days, or every twelfth of the retention beyond
one year, and still at the 20 GB of the Wazuh policy. An index is deleted once its newest line is
older than the retention. A line stays at least the retention, and about one rollover more.

The indexer writes back the Wazuh policies at each start, so the timer runs the script every
hour. A policy changed by hand is overwritten.

## Certificates

`create-module` creates an internal certificate authority, valid 10 years. It signs the indexer,
dashboard, admin, connector and `remoted` certificates, valid 10 years too. `remoted` serves the
agent ports and holds the host name, which the agents check.

`renew-certs` issues a certificate again when it is missing, or not signed by the current
authority, and `remoted` when the host changes. `configure-module` then restarts the pod. The
action `renew-certificates` issues them all again and restarts the pod.

## LDAP

`setup-ldap` points the indexer and the Wazuh API to the LDAP proxy of the node, and maps the two
groups to their roles. It waits up to about two minutes for the Wazuh API. The event
`user-domain-changed` runs it again when the bind password of the domain changes.

## Backup and restore

Before the backup, `module-dump-state` takes a snapshot of the events, findings, states, agents
and dashboards into the `wazuh-snapshots` volume. `module-cleanup-state` runs after. The backup
holds `state/secrets`, `state/ca`, `state/certs`, `state/customers.json` and the volumes listed
above. `etc/state-exclude.conf` leaves out the vulnerability feed, about 7 GB.

`restore-module` copies the settings back and runs `configure-module`, which issues the
certificates that need it and starts the pod. Then `restore-snapshot` loads the snapshot, and the
detector, the retention and the dashboards are loaded again. Agents keep their keys and reconnect
to the same host name.

`clone-module` copies every setting, including retention, notifications and Telegram.

## Update

`update-module.d` runs in order:

| Step | Does |
| --- | --- |
| `10migrate_rc2` | moves the volumes of a `5.0.0-rc1` module to the `5.0.0-rc2` layout, adds the dashboard certificate |
| `15migrate_indices` | moves the indices of `5.0.0-rc2` to the layout of `5.0.0`, keeping their documents |
| `20restart` | restarts the pod on the new images |
| `30wait_setup` | waits for the indexer setup, and migrates the indices again when it is blocked |
| `40remove_alerting_outputs` | removes the Alerting monitors of earlier versions, replaced by `send-findings` |
| `50provision_content` | reloads decoders, rules, retention and dashboards |

`15migrate_indices` does nothing once the indices have the `5.0.0` layout. The setup plugin of the
indexer then updates their mapping by itself. While the setup is not `ready`, the server records no
event. To repair it by hand:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
runagent -m wazuh1 wait-setup
```

## Actions

| Action | Does |
| --- | --- |
| `configure-module` | settings, Traefik route, certificates, LDAP, admin password, content |
| `get-configuration` | reads the settings, never the secrets |
| `get-health` | indexer state and disk, stopped detectors, agents, certificate expiry |
| `get-enrollment-token` | token for one day and up to 100 agents |
| `list-agents`, `remove-agent` | agents with customer, version and setup, revoke |
| `list-customers`, `set-customer`, `remove-customer` | customers and their zones |
| `set-agent-customer` | moves an agent to another customer |
| `list-telegram-chats`, `test-telegram` | finds the chats of the bot, sends a test |
| `renew-certificates` | issues the certificates again |
| `clone-module`, `restore-module` | copy and restore |
