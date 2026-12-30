# ns8-wazuh

**English** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

A central [Wazuh](https://wazuh.com) 5 server for [NethServer 8](https://github.com/NethServer/ns8-core).
Wazuh agents on your servers send their logs to it. The server decodes them, raises alerts and
keeps everything searchable for a year by default. New alerts go out by email, Telegram or to an
HTTPS address.

Run it on its own node, outside the clusters it watches. The module runs Wazuh `5.0.0`.
The plan and the open points are in [docs/PLAN.md](docs/PLAN.md).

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

The agent runs on each watched server. It reads the journal, watches file changes, lists the
packages and checks the configuration. It always connects to the server, never the opposite, so
only the Wazuh node needs open inbound ports.

The indexer turns each line into fields, such as user, source IP or URL, and stores it as an
event. When a rule matches an event, it stores a finding: that is the alert. The dashboard shows
events, findings and agents. The module adds decoders, rules and ten dashboards for NS8
applications: mail, logins, web, CrowdSec, Samba AD, NethVoice, Proxmox VE and more.

One server can watch several customers. Each agent belongs to one customer, and every dashboard
has a Customer picker. A customer can get an alert when one of its users logs in from a country
outside its allowed zones.

## Documentation

- [Admin guide](docs/admin-guide.md): for the NS8 administrator. Install, settings, agents,
  customers, notifications, retention, backup, export of events, troubleshooting.
- [User guide](docs/user-guide.md): for the person who reads the alerts. Log in, the dashboards,
  the findings, the email and Telegram messages.
- [Architecture](docs/architecture.md): containers, ports, detection content, timers, retention,
  certificates, backup and actions.

## Quick start

The node needs at least 6 GB of RAM, 50 GB of disk and Internet access.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

The output of the command returns the instance name, for example `wazuh1`. Then fill in the
Settings page, or:

```sh
api-cli run module/wazuh1/configure-module --data '{"host": "wazuh.example.org", "lets_encrypt": false, "admin_password": "Change.Me-2026"}'
```

Let's Encrypt needs a valid public domain name for `host`, pointing to the node. Set
`lets_encrypt` to `true` only then. Choose the host name once: agents check it, and it cannot
change while agents are enrolled.

Open `https://wazuh.example.org/` and log in as `admin`. Then create an enrollment token on the
Agents page and run the command it gives as root on each Linux server.

## Known limits

- One instance per node: the agent ports 1514, 1515 and 1517 are fixed.
- The install script covers Linux only. Windows and macOS agents are installed by hand.
- Wazuh downloads its rules from the Internet. The node needs access to it.
- The module never updates the agents. An administrator runs the update command on each one,
  or with Ansible.
- A dashboard changed in the interface is overwritten at the next configuration or update.
  Clone it before you edit it.
- At 95% of disk the indexer stops writing and new logs are lost. The Status page warns at 80%.

## Testing

The unit tests of the Python library run in containers, on Python 3.11 and 3.13, the versions of
the NS8 core. They need only podman, and the CI runs the same command before it builds the image.

```sh
tests/unit/run.sh
```

The Robot Framework tests in [tests/](tests/) run on an NS8 node, in one of two scenarios:

- `install` installs the image under test on a clean node.
- `update` installs release 1.3.4 with Wazuh `5.0.0-rc2` and enrolls an agent, then moves it to the
  image under test with `update-module`. Docker Hub deleted the rc2 tags, so
  [tests/rc2-mirror.sh](tests/rc2-mirror.sh) serves these images on the test node.

Both then enroll an agent on the same node and check the main features. The node needs Internet
access. The CI runs both scenarios in a QEMU virtual machine after each image build. To run one
scenario by hand, pass `-v SCENARIO:update` to Robot.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/wazuh:latest
```

The leader runs the commands. To install the module and the agent on another node of the cluster:

```sh
ROBOT_ARGS="-v INSTALL_NODE:2 -v INSTALL_ADDR:<node address>" ./test-module.sh <leader address> <image>
```

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese, Brazilian
Portuguese and Basque, in `ui/public/i18n/<lang>/translation.json`. This README and the pages
of `docs/` are translated into French, Spanish, Italian and German, in `README.<lang>.md` and
`docs/<lang>/`. `docs/PLAN.md` stays in English.
