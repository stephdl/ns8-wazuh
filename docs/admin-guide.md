# Admin guide

**English** · [Français](fr/admin-guide.md) · [Español](es/admin-guide.md) · [Italiano](it/admin-guide.md) · [Deutsch](de/admin-guide.md)

This guide is for the NS8 administrator who runs the module and installs the agents. The person
who reads the alerts has their own [user guide](user-guide.md). How the module works inside is in
[architecture](architecture.md).

The examples use the instance `wazuh1`.

## Install

Give the module its own node, outside the clusters it watches. The node needs at least 6 GB of
RAM, 50 GB of disk and Internet access: Wazuh downloads its rules and its vulnerability feed.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

The output of the command returns the instance name, for example `wazuh1`.

At install, the volumes `wazuh-indexer-data`, `wazuh-snapshots` and `wazuh-logs` can go on an
additional disk. The snapshots volume holds a copy of the indices before each backup, so keep it
next to the indexer data.

Set `vm.max_map_count=262144` on the node if you can. With the Rocky Linux default (65530) the
indexer still works, a bit slower.

Only one instance can run on a node: the agent ports 1514, 1515 and 1517 are fixed.

## Pages of the module

**Status** shows the indexer state, the agents, the disk use and the expiry of the agent
certificate. It warns from 80% of disk.

**Settings** holds the host name, Let's Encrypt, the admin password, the user domain, the
retention, the export and the email and Telegram notifications.

**Agents** creates enrollment tokens, lists the agents with their customer and version, and gives
the update command of each one.

**Customers** sets the allowed login zones of each customer, and who gets its alerts.

## Settings

Fill in the Settings page, or run `configure-module`:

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

Read the settings with `api-cli run module/wazuh1/get-configuration`.

`configure-module` writes every setting at each call. A field you leave out goes back to empty or
false. Only `admin_password`, `export_token`, `telegram_token` and `retention_days` keep their
saved value when left out. Send the whole object, as the example does.

### Fields

- `host`: public host name of the dashboard, with at least one dot. Agents connect to it. It must
  not be used by another route of Traefik. It cannot change while agents are enrolled.
- `lets_encrypt`: Let's Encrypt certificate for the dashboard (true/false). Needs a public name
  pointing to the node.
- `admin_password`: password of the local `admin` account. The Settings page asks it the first
  time. Leave it out to keep the current one. 12 to 64 characters, with an uppercase letter, a
  lowercase letter, a digit and a symbol. Only letters, digits and `. , _ + : @ % ^ = ~ -` are
  allowed.
- `ldap_domain`: user domain allowed to log in, OpenLDAP or Samba AD. Empty to disable.
- `ldap_admin_group`: group of that domain with the admin role.
- `ldap_readonly_group`: optional group with read-only access.
- `index_unclassified_events`: also keep the logs no decoder knows (true/false). Mostly noise,
  leave it off.
- `retention_days`: days to keep events and findings, 30 to 3650, 365 by default.
- `notify_enabled`: email the new findings every 5 minutes (true/false). Needs at least one
  recipient and the cluster smarthost.
- `notify_recipients`: addresses that receive the email.
- `notify_sender`: sender address. Empty means `wazuh@<host>`. Some smarthosts refuse it, set a
  real address then.
- `notify_min_level`: lowest level mailed: `low`, `medium` (default), `high` or `critical`.
- `telegram_token`: token of the Telegram bot, from BotFather. Leave it out to keep the saved
  one, send `""` to remove it.
- `telegram_enabled`: turn the bot on (true/false). Off, no chat gets anything, neither the admin
  one nor those of the customers.
- `telegram_admin_enabled`: send the findings summary to the admin chat (true/false). Needs
  `telegram_chat_id`.
- `telegram_chat_id`: admin chat. A group ID like `-1001234567890`, a user ID or a public channel
  like `@name`.
- `export_url`: HTTPS address that receives the new findings as JSON, every minute. Empty to
  disable.
- `export_token`: optional bearer token for the export. Leave it out to keep the saved one, send
  `""` to remove it.

Saving the settings restarts nothing, unless the agent certificate changed, for example after a
change of host name, or a service is down.

### Log in with a user domain

With a user domain, the dashboard checks logins through the NS8 LDAP proxy:

| Group | Indexer | Wazuh API |
| --- | --- | --- |
| `ldap_admin_group` | `all_access` | `administrator` |
| `ldap_readonly_group` | `readall`, `kibana_user` | `readonly` |

The local `admin` account always works, even when the domain is down. When the bind password of
the domain changes, the module updates its LDAP settings by itself.

## Agents

### Enrollment tokens

Create a token on the Agents page, or with:

```sh
api-cli run module/wazuh1/get-enrollment-token --data '{"max_uses": 1, "group": "acme", "description": "web server"}'
```

- `group` (required): the customer of the servers enrolled with this token. Letters, digits,
  dots, dashes and underscores, up to 128. Not `default`. It is created when missing.
- `max_uses`: how many agents can enroll with it, 1 to 100, 1 by default.
- `description`: free text to recognize the token.

A token works for one day. It holds the server address and the certificate authority. Enrolled
agents stay connected after it expires.

### Install on Linux

On Debian, Ubuntu, Rocky Linux, AlmaLinux or RHEL (x86_64 or aarch64), run as root:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/main/scripts/install-agent.sh | sudo WAZUH_ENROLLMENT_TOKEN='<token>' bash
```

The Agents page gives the full command. The script installs the agent package, enrolls the agent
and starts it. The server must answer on TCP 1514, 1515 and 1517, and its host name must resolve
from the agent. The script checks port 1517 only, and warns when it does not answer.

The server needs `curl`. It also needs `python3` to read the journal and to set the scan
exclusions below. Without it, those steps are skipped with a warning.

Options go after `bash -s --`:

- `--token VALUE`, `--token-file FILE`: give the token as an option, or read it from a file.
- `--name NAME`: agent name. Default: the FQDN, else the host name. Letters, digits, dots, dashes
  and underscores only.
- `--group GROUP`: customer of the server. The token already gives one.
- `--version VERSION`, `--package-url URL`: install another agent package.
- `--sha256 HASH`: expected package checksum. The signature of Wazuh is always checked, except for a
  deb given with `--package-url`: use this option for it.
- `--no-start`: configure the agent without starting it.
- `--force`: enroll again an agent that has a key, for example after a revoke.
- `--update`: update an enrolled agent, no token needed. Not with `--force`.
- `--help`: list the options.

An NS8 node is a Linux host like any other. The agent is not an NS8 module, because it needs root
on the host.

### What the script sets on the agent

On an NS8 node, the agent reads the journal through `/var/ossec/bin/ns8-journal`. Plain journald
lines do not say which module wrote them: mail1 logs as dovecot, postfix and rspamd. ns8-journal
adds the module name, so the dashboards have an Application picker. It runs every 10 seconds and
sends up to 5000 lines per run. It keeps its place in `/var/ossec/var/ns8-journal.cursor`, so no
line is lost. Lines from the host system get the application `system`.

On every Linux host, the agent runs `/var/ossec/bin/ns8-uptime` at start and then every hour. The
Wazuh inventory has no uptime. NS8 - Fleet shows the uptime and the last boot of each server.

The script also cuts the routine noise:

- Rootcheck skips the container images on an NS8 node: their layers hold world-writable files on
  purpose. In an LXC container it does not scan `/dev`, where LXC keeps its own files.
- File integrity skips `/etc/pki/ca-trust/extracted/pem/directory-hash` on every host. A
  ca-certificates update rewrites every file there. The CA bundles stay watched.
- The audit log skips the routine starts and stops of an NS8 node: the backup and metrics timers,
  dnf-makecache, logrotate, the root sessions and a few more. They made about 730 findings a day
  per node. Only a success by systemd is skipped: a failed unit, sshd, firewalld or any other unit
  stays in. It also skips the CrowdSec bouncer when it adds or removes a banned address, about 80
  findings a day per node. A change to a rule or a table stays in. This needs an audit log in
  `/var/log/audit/audit.log`. Debian has none by default.

### Agent hardening

The server must not change what an agent runs. If someone takes over the server, they must not
get root on the agents. The script turns off three Wazuh features on every agent:

- Remote configuration: `agent.remote_conf=0` in `/var/ossec/etc/local_internal_options.conf`. A
  shared `agent.conf` from the server could make the agent read any file as root and send it.
- Active response: `<active-response><disabled>yes</disabled>`. The module does not use it,
  CrowdSec already bans.
- Remote upgrade: `<agent-upgrade><enabled>no</enabled>`. The agent is updated by the script only.

`--update` applies all the settings of this section and the one above to agents installed before.

### Windows and macOS

The script covers Linux only. Install the agent with the
[Wazuh documentation](https://documentation.wazuh.com/current/installation-guide/wazuh-agent/index.html),
then enroll it with the same token. The hardening above is not applied: set it by hand. These
agents never show Setup outdated.

### Update the agents

The script does not add the Wazuh repository, so system updates leave the agent alone. This is
on purpose: an agent must not be newer than its server.

The Agents page shows two tags:

- Outdated: the agent runs an older Wazuh version than the server.
- Setup outdated: the agent runs the right version, but an older script set it up. A new module
  release can change what the script sets on the agent, like the hardening above.

The Update command of an agent gives the command to run as root on it. It downloads the script of
the module version, or of `main` on a development build:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/<module version>/scripts/install-agent.sh | sudo bash -s -- --update --version 5.0.0
```

`--update` installs `--version`, applies the settings of the script and restarts the agent. It
keeps the key and the enrollment. The package is replaced when its content differs, because a release
candidate and the final release can have the same version number. After an update, the Setup outdated tag can stay up to an hour.

#### Many agents: Ansible

The module never runs the update itself. With many agents, run the same command from Ansible, or
any tool you already use. The playbook
[scripts/ansible/update-agents.yml](../scripts/ansible/update-agents.yml) updates 20% of the
agents at a time and stops at the first failure. It connects as a user that can become root.

```ini
[wazuh_agents]
web1.example.com
mail.example.com
```

```sh
ansible-playbook -i inventory.ini scripts/ansible/update-agents.yml \
    -e module_tag=1.2.0 -e wazuh_version=5.0.0
```

`module_tag` is the module version on the About page. `wazuh_version` is the `--version` of the
Update command. Both are required. When customers run different servers, set both per group in
the inventory.

### Revoke an agent

On the Agents page, Revoke deletes the agent from the server. Its past events stay. The service
keeps running on the host until you remove it there. To bring it back, run the script again with
a new token and `--force`. The server refuses two agents with the same name, so revoke the old
one first.

```sh
api-cli run module/wazuh1/list-agents
api-cli run module/wazuh1/remove-agent --data '{"id": "001"}'
```

## Customers

One server often watches several customers. A customer is a Wazuh agent group. An agent belongs
to one customer only. The token gives it at enrollment. An agent installed by hand without
`--group` goes in `default`, which is no customer.

A customer name holds letters, digits, dots, dashes and underscores, up to 128. Case matters:
`acme` and `Acme` are two customers.

To move a server, use Change customer in the agent menu. The agent keeps its id. Past events keep
the old customer. The target customer is created when missing.

A customer can be removed once it has no agents. Its zones, recipients and Telegram chat go with
it.

```sh
api-cli run module/wazuh1/list-customers --data '{}'
api-cli run module/wazuh1/set-agent-customer --data '{"id": "001", "customer": "acme"}'
api-cli run module/wazuh1/remove-customer --data '{"name": "acme"}'
```

### Login zones

On the Customers page, give a customer its allowed countries or continents. A successful login
from a public address outside them raises a finding. The customer recipients get an email, and
its Telegram chat a message if it has one. The admin recipients and the admin chat get it too,
whatever the minimum level. Each user, address and service is reported once a day.

```sh
api-cli run module/wazuh1/set-customer --data '{"name": "acme", "zones": ["@EU", "CA"], "recipients": ["soc@acme.example"], "telegram_enabled": true, "telegram_chat_id": "-1001234567890"}'
```

- `name`: the customer. It must exist already: a token or Change customer creates it.
- `zones` (required): ISO country codes like `FR`, or continents with `@`: `@AF`, `@AN`, `@AS`,
  `@EU`, `@NA`, `@OC`, `@SA`. `NA` alone is Namibia, `@NA` is North America. Empty to stop
  watching.
- `recipients` (required): addresses of the customer, besides the admin ones. Can be empty.
- `telegram_enabled`, `telegram_chat_id`: the Telegram chat of the customer. It only gets messages
  while the bot of the module is on.

A customer without zones is not watched, nor an agent in `default`. LAN and VPN logins have no
country and are not checked.

| Service | User in the alert | Needs |
| --- | --- | --- |
| Dovecot, SMTP, SSH, NS8 admin, Proxmox, SOGo | login name | nothing |
| Roundcube | email | its `log_logins` option, set since NethServer/ns8-roundcubemail#143 |
| Nextcloud | email | a log level of 1 (info) or lower |
| WebTop | login name | WebTop 5.27.5 or later, which writes a `webtop-auth` log line |

## Notifications

A timer sends the new findings: every minute to the export address, every 5 minutes by email and
Telegram. It keeps a cursor per channel, so nothing is lost when the pod stops or the endpoint is
down. A finding may be sent twice, never zero times.

Email and Telegram catch up one day at most. After a longer outage, the older findings are
counted but not sent. The export has no limit. A new channel starts at the time it is turned on:
past findings are not sent.

### Email

The email goes through the cluster smarthost. The user guide shows what it holds. Routine NS8
events stay out of it, but stay in the export:

- services that stop or go away without error, and the successful starts,
- CrowdSec bans and its firewall rule changes,
- vulnerabilities,
- Proxmox changes of `/etc/pve`, the anacron sudo line and the ClamAV spam signatures.

A service that fails to start is mailed when `notify_min_level` is `low` or `medium`. A stop of
firewalld, ssh, auditd, chrony, wazuh-agent or the CrowdSec service is mailed too.

### Telegram

One bot sends every Telegram message of the instance. The admin chat gets the same summary as the
email, at the same minimum level. Each customer chat gets only its logins from outside the
allowed zones.

To set it up:

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. Add the bot to the admin group or channel. In a channel, make it an administrator. For a
   private chat, send it a message.
3. In Settings, paste the token and turn the bot on.
4. Click Find chats. It lists the chats the bot joined or got a message from during the last
   day. Pick one, or type its ID by hand.
5. Send a test message, then save.

For a customer, add the bot to its chat, then pick the chat on the Customers page and turn its
Telegram alerts on.

Each chat keeps its own cursor: a chat that is down retries alone, and never makes another one
send twice. A customer chat that refuses the bot for good is skipped.

Find chats only reads the bot updates. It does not confirm them, so a bot shared with another
app keeps working. It fails if a webhook already reads them. Then type the chat ID by hand.

Removing the token turns the bot off and clears every chat ID.

```sh
api-cli run module/wazuh1/list-telegram-chats --data '{}'
api-cli run module/wazuh1/test-telegram --data '{"chat_id": "-1001234567890"}'
```

### HTTPS export

The export posts batches of up to 100 findings to `export_url`, with `export_token` as bearer
token:

```json
{"source": "ns8-wazuh", "host": "wazuh.example.org", "findings": [{"_id": "...", "_index": "...", "_source": {}}]}
```

## Samba audit

The samba module does not log logins by default. To fill NS8 - Directory, turn the audit on once
on the samba node. Replace `samba1` with your instance:

```sh
runagent -m samba1 podman exec samba-dc sh -c 'echo "log level = 0 auth_json_audit:3 dsdb_json_audit:5 dsdb_password_json_audit:5 dsdb_group_json_audit:5" >> /etc/samba/include.conf'
runagent -m samba1 systemctl --user restart samba-dc
```

`include.conf` survives samba updates. The node needs a Wazuh agent.

To turn it off:

```sh
runagent -m samba1 podman exec samba-dc sed -i '/auth_json_audit/d' /etc/samba/include.conf
runagent -m samba1 systemctl --user restart samba-dc
```

## Add your own detection

The module loads its decoders, rules and dashboards from `imageroot/content/` at each
configuration and update. The list is in [architecture](architecture.md#detection-content).

- For a log that reaches the server: add a decoder, then a rule, in `imageroot/content/`.
- For a log the agent does not read: add a `<localfile>` block in `/var/ossec/etc/ossec.conf` on
  the agent, then restart it.
- For a file to watch: add it to the `<syscheck>` block of the agent.

## Retention and disk

Events and findings are kept 365 days by default. Change it in Settings > Log storage, from 30
to 3650 days. A log can stay up to about one month more, or a twelfth of the retention beyond one
year. The details are in [architecture](architecture.md#retention).

Plan the disk first. Count about 20 MB a day per NS8 node, more for a busy mail or web server.
For 365 days, plan about 8 GB per node, plus 20% free. Check the real rate after a few days, from
the size of the `wazuh-events-v5-*` indices.

The Status page warns at 80% of disk. At 95% the indexer stops writing and new logs are lost.

## Export events

A dashboard table shows at most 10000 lines, so it cannot show a busy week. `export-events` pages
through every matching line. Run it on the node of the module:

```sh
runagent -m wazuh1 export-events --from now-7d --module mail1 --gzip > mail1.tsv.gz
```

- `--from` (required), `--to` (default `now`): an ISO date like `2026-12-01T00:00:00Z`, or
  `now-1h`, `now-7d`.
- `--agent`, `--module`, `--program`: agent name, NS8 module like `mail1`, program like
  `postfix/smtp`. Repeat one to match any of its values.
- `--contains`: words the log line must hold, in this order, whatever their case.
- `--all-events`: every event, not only the NS8 journal.
- `--format`: `tsv` (default) or `ndjson`. TSV has the time, agent, module, program and log line.
  Tabs, line breaks and backslashes inside a field are written `\t`, `\n`, `\r` and `\\`. NDJSON has
  every field.
- `--gzip`: compress the output.
- `--count`: print the number of lines only. Run it first: a busy server makes millions of lines a
  week.

Examples:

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

The export only reads. Progress goes to stderr. Each export leaves a line with its filters and the
line count in the journal, tag `export-events`. The lines hold user names, addresses and mail
addresses: keep the file private.

## Host name and certificates

Choose the host name once. Agents check it in the server certificate. `configure-module` refuses
a new name while agents are enrolled.

The module creates an internal certificate authority. It signs the certificates of the indexer
and of the agent ports. All last 10 years. Agents pin the authority at enrollment: a new one means
every agent enrolls again. Keep the backup, it holds the key.

The module issues a certificate again by itself when the host changes, after a restore, or when
one is missing. To issue them all again by hand, the authority stays, and the pod restarts:

```sh
api-cli run module/wazuh1/renew-certificates --data '{}'
```

Let's Encrypt only covers the dashboard.

## Update from 5.0.0-rc2

Release 1.3.4 and the ones just before run Wazuh `5.0.0-rc2`. The next release runs the final
`5.0.0`. The update moves the data of the server to the new layout. It is not tested from
`5.0.0-rc1`: install a new server instead.

1. Take a snapshot of the virtual machine, or run a backup. There is no way back after the update.
2. Update the module from the Software center. It takes about 5 minutes. The logs received while the
   server restarts and loads its rules, 2 to 4 minutes, are lost. The old events, the findings and
   the inventory stay.
3. After about 10 minutes, open the Status page. It must show no message about the indexer. If it
   does, follow [Troubleshooting](#troubleshooting).
4. Update each agent that shows Setup outdated, with its [Update command](#update-the-agents). An
   agent that still runs rc2 keeps sending its logs, so this can wait.
5. Install the `5.0.0` package over the old one on the Windows and macOS agents. The Agents page
   never marks them.
6. Run a new backup. A backup made on `5.0.0-rc2` needs the images of that version, and Docker Hub
   no longer offers them.

An update of a stopped module does not move the data. Start the module, then run the commands of
[Troubleshooting](#troubleshooting).

## Backup, restore and clone

The NS8 backup covers the module: a snapshot of the events, findings and dashboards, plus the
settings, customers, secrets, certificate authority and agent keys. The vulnerability feed, about
7 GB, is downloaded again.

A restore on another node gives back the same server, with its settings. Point the DNS name to
the new node: agents reconnect without a new token. A clone copies the settings too.

A restore, a clone and a move turn Let's Encrypt off, because the DNS may still point to the
old node. Turn it on again in Settings when the host name points to the new one.

## Uninstall

```sh
remove-module --no-preserve wazuh1
```

The agents keep running on the servers. Remove them there.

## Troubleshooting

`get-health` returns what the Status page shows: the indexer state, setup and disk use, the
stopped detectors, the number of agents, active and disconnected, and the expiry of the agent
certificate.

```sh
api-cli run module/wazuh1/get-health
```

The Status page says that the indexer is not ready: the server does not record new events. `setup`
is `failed`, or `content_error` tells why the detection rules are refused. `running` is normal for a
few minutes after a start. After 15 minutes, or when it is `failed`, repair the indexer. It restarts,
and its documents stay:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
```

The Status page says that a detector is stopped: it raises no alert. Wazuh lost the alias of the
index that holds its queries, which happens during an update from `5.0.0-rc2`. The module looks for
it every 5 minutes and repairs it. If the warning stays longer than 15 minutes, read why:

```sh
journalctl -t repair-detectors
```

You can also repair it by hand. Find the index, with the name of the
detector in place of `wazuh-ioc`:

```sh
q() { runagent -m wazuh1 podman exec wazuh-indexer curl -sk --cert /usr/share/wazuh-indexer/config/certs/admin.pem --key /usr/share/wazuh-indexer/config/certs/admin-key.pem -X "$1" "https://localhost:9200/$2"; }
q GET '_cat/aliases/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=alias,index'
q GET '_cat/indices/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=index&expand_wildcards=all'
```

The first command must show nothing. Then delete each index of the second one, by its exact name.
They hold the queries of the detector, not the logs nor the alerts:

```sh
q DELETE '.opensearch-sap-wazuh-ioc-detectors-queries-optimized-<id>-000001'
```

Wazuh creates them again with the alias within a minute or two, and the warning goes away.

An agent stays disconnected: check from the agent that the host name resolves and that TCP 1514,
1515 and 1517 answer. Then read `/var/ossec/logs/ossec.log` on the agent.

No email arrives: check the cluster smarthost, then try a real `notify_sender`. Some smarthosts
refuse `wazuh@<host>`.

Find chats fails: a webhook reads the bot updates. Type the chat ID by hand.

The dashboards are empty after an install: the indexer needs a few minutes to start, and Wazuh
downloads its rules from the Internet. Check `get-health`.
