# Administratorhandbuch

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · **Deutsch**

Dieses Handbuch ist für den NS8-Administrator, der das Modul betreibt und die Agents
installiert. Die Person, die die Alarme liest, hat ein eigenes
[Benutzerhandbuch](user-guide.md). Wie das Modul intern funktioniert, steht in
[Architektur](architecture.md).

Die Beispiele verwenden die Instanz `wazuh1`.

## Installation

Geben Sie dem Modul einen eigenen Knoten, außerhalb der Cluster, die es überwacht. Der Knoten
braucht mindestens 6 GB RAM, 50 GB Festplattenplatz und Internetzugang: Wazuh lädt seine Regeln
und seinen Schwachstellen-Feed herunter.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `wazuh1`.

Bei der Installation können die Volumes `wazuh-indexer-data`, `wazuh-snapshots` und
`wazuh-logs` auf eine zusätzliche Festplatte gelegt werden. Das Snapshot-Volume enthält vor
jeder Datensicherung eine Kopie der Indizes. Legen Sie es daher neben die Daten des Indexers.

Setzen Sie nach Möglichkeit `vm.max_map_count=262144` auf dem Knoten. Mit dem Standardwert von
Rocky Linux (65530) funktioniert der Indexer trotzdem, etwas langsamer.

Auf einem Knoten kann nur eine Instanz laufen: die Agent-Ports 1514, 1515 und 1517 sind fest.

## Seiten des Moduls

**Status** zeigt den Zustand des Indexers, die Agents, die Plattenbelegung und den Ablauf des
Agent-Zertifikats. Ab 80% Plattenbelegung warnt die Seite.

**Einstellungen** enthält den Hostnamen, Let's Encrypt, das Administratorpasswort, die
Benutzerdomäne, die Aufbewahrung, den Export und die E-Mail- und Telegram-Benachrichtigungen.

**Agents** erstellt Registrierungstoken, listet die Agents mit Kunde und Version auf und liefert
für jeden den Update-Befehl.

**Kunden** legt die erlaubten Anmeldezonen jedes Kunden fest und wer seine Alarme erhält.

## Einstellungen

Füllen Sie die Seite Einstellungen aus, oder führen Sie `configure-module` aus:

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

Lesen Sie die Einstellungen mit `api-cli run module/wazuh1/get-configuration`.

`configure-module` schreibt bei jedem Aufruf alle Einstellungen. Ein weggelassenes Feld wird
wieder leer oder false. Nur `admin_password`, `export_token`, `telegram_token` und
`retention_days` behalten ihren gespeicherten Wert, wenn sie weggelassen werden. Senden Sie das
ganze Objekt, wie im Beispiel.

### Felder

- `host`: öffentlicher Hostname des Dashboards, mit mindestens einem Punkt. Die Agents
  verbinden sich mit ihm. Er darf nicht von einer anderen Route von Traefik verwendet werden.
  Er kann nicht geändert werden, solange Agents registriert sind.
- `lets_encrypt`: Let's-Encrypt-Zertifikat für das Dashboard (true/false). Benötigt einen
  öffentlichen Namen, der auf den Knoten zeigt.
- `admin_password`: Passwort des lokalen Kontos `admin`. Die Seite Einstellungen fragt es beim
  ersten Mal ab. Lassen Sie es weg, um das aktuelle zu behalten. 12 bis 64 Zeichen, mit einem
  Großbuchstaben, einem Kleinbuchstaben, einer Ziffer und einem Sonderzeichen. Erlaubt sind nur
  Buchstaben, Ziffern und `. , _ + : @ % ^ = ~ -`.
- `ldap_domain`: Benutzerdomäne, die sich anmelden darf, OpenLDAP oder Samba AD. Leer, um dies
  zu deaktivieren.
- `ldap_admin_group`: Gruppe dieser Domäne mit der Administratorrolle.
- `ldap_readonly_group`: optionale Gruppe mit Lesezugriff.
- `index_unclassified_events`: auch die Logs behalten, die kein Decoder kennt (true/false).
  Meist nur Rauschen, lassen Sie es ausgeschaltet.
- `retention_days`: Anzahl der Tage, für die Ereignisse und Befunde aufbewahrt werden, 30 bis
  3650, standardmäßig 365.
- `notify_enabled`: die neuen Befunde alle 5 Minuten per E-Mail senden (true/false). Benötigt
  mindestens einen Empfänger und den Smarthost des Clusters.
- `notify_recipients`: Adressen, die die E-Mail erhalten.
- `notify_sender`: Absenderadresse. Leer bedeutet `wazuh@<host>`. Manche Smarthosts lehnen sie
  ab, setzen Sie dann eine echte Adresse.
- `notify_min_level`: niedrigste Stufe, die per E-Mail gesendet wird: `low`, `medium`
  (Standard), `high` oder `critical`.
- `telegram_token`: Token des Telegram-Bots, von BotFather. Lassen Sie es weg, um das
  gespeicherte zu behalten, senden Sie `""`, um es zu entfernen.
- `telegram_enabled`: den Bot einschalten (true/false). Ist er aus, erhält kein Chat etwas,
  weder der Admin-Chat noch die Chats der Kunden.
- `telegram_admin_enabled`: die Zusammenfassung der Befunde an den Admin-Chat senden
  (true/false). Benötigt `telegram_chat_id`.
- `telegram_chat_id`: Admin-Chat. Eine Gruppen-ID wie `-1001234567890`, eine Benutzer-ID oder
  ein öffentlicher Kanal wie `@name`.
- `export_url`: HTTPS-Adresse, die die neuen Befunde jede Minute als JSON erhält. Leer, um den
  Export zu deaktivieren.
- `export_token`: optionales Bearer-Token für den Export. Lassen Sie es weg, um das
  gespeicherte zu behalten, senden Sie `""`, um es zu entfernen.

Das Speichern der Einstellungen startet nichts neu, außer wenn sich das Agent-Zertifikat
geändert hat, zum Beispiel nach einem Wechsel des Hostnamens, oder wenn ein Dienst nicht läuft.

### Mit einer Benutzerdomäne anmelden

Mit einer Benutzerdomäne prüft das Dashboard die Anmeldungen über den LDAP-Proxy von NS8:

| Gruppe | Indexer | Wazuh API |
| --- | --- | --- |
| `ldap_admin_group` | `all_access` | `administrator` |
| `ldap_readonly_group` | `readall`, `kibana_user` | `readonly` |

Das lokale Konto `admin` funktioniert immer, auch wenn die Domäne nicht erreichbar ist. Wenn
sich das Bind-Passwort der Domäne ändert, aktualisiert das Modul seine LDAP-Einstellungen
selbst.

## Agents

### Registrierungstoken

Erstellen Sie ein Token auf der Seite Agents, oder mit:

```sh
api-cli run module/wazuh1/get-enrollment-token --data '{"max_uses": 1, "group": "acme", "description": "web server"}'
```

- `group` (erforderlich): der Kunde der Server, die mit diesem Token registriert werden.
  Buchstaben, Ziffern, Punkte, Bindestriche und Unterstriche, bis zu 128. Nicht `default`. Der
  Kunde wird angelegt, wenn er fehlt.
- `max_uses`: wie viele Agents sich damit registrieren können, 1 bis 100, standardmäßig 1.
- `description`: freier Text, um das Token wiederzuerkennen.

Ein Token gilt einen Tag lang. Es enthält die Serveradresse und die Zertifizierungsstelle.
Registrierte Agents bleiben nach seinem Ablauf verbunden.

### Installation unter Linux

Führen Sie unter Debian, Ubuntu, Rocky Linux, AlmaLinux oder RHEL (x86_64 oder aarch64) als
root aus:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/main/scripts/install-agent.sh | sudo WAZUH_ENROLLMENT_TOKEN='<token>' bash
```

Die Seite Agents liefert den vollständigen Befehl. Das Skript installiert das Agent-Paket,
registriert den Agent und startet ihn. Der Server muss auf TCP 1514, 1515 und 1517 antworten,
und sein Hostname muss vom Agent aus auflösbar sein. Das Skript prüft nur Port 1517 und warnt,
wenn er nicht antwortet.

Der Server braucht `curl`. Er braucht außerdem `python3`, um das Journal zu lesen und die unten
beschriebenen Scan-Ausnahmen zu setzen. Fehlt es, werden diese Schritte mit einer Warnung
übersprungen.

Optionen stehen nach `bash -s --`:

- `--token VALUE`, `--token-file FILE`: das Token als Option angeben oder aus einer Datei lesen.
- `--name NAME`: Name des Agents. Standard: der FQDN, sonst der Hostname. Nur Buchstaben,
  Ziffern, Punkte, Bindestriche und Unterstriche.
- `--group GROUP`: Kunde des Servers. Das Token gibt bereits einen vor.
- `--version VERSION`, `--package-url URL`: ein anderes Agent-Paket installieren.
- `--sha256 HASH`: erwartete Prüfsumme des Pakets. Die Signatur von Wazuh wird immer geprüft,
  außer bei einem mit `--package-url` angegebenen deb: verwenden Sie dafür diese Option.
- `--no-start`: den Agent konfigurieren, ohne ihn zu starten.
- `--force`: einen Agent, der bereits einen Schlüssel hat, erneut registrieren, zum Beispiel
  nach einem Widerruf.
- `--update`: einen registrierten Agent aktualisieren, kein Token nötig. Nicht zusammen mit
  `--force`.
- `--help`: die Optionen auflisten.

Ein NS8-Knoten ist ein Linux-Host wie jeder andere. Der Agent ist kein NS8-Modul, weil er root
auf dem Host braucht.

### Was das Skript auf dem Agent einstellt

Auf einem NS8-Knoten liest der Agent das Journal über `/var/ossec/bin/ns8-journal`. Einfache
journald-Zeilen sagen nicht, welches Modul sie geschrieben hat: mail1 protokolliert als
dovecot, postfix und rspamd. ns8-journal ergänzt den Modulnamen, sodass die Dashboards eine
Auswahl Application haben. Es läuft alle 10 Sekunden und sendet bis zu 5000 Zeilen pro Lauf. Es
merkt sich seine Position in `/var/ossec/var/ns8-journal.cursor`, sodass keine Zeile verloren
geht. Zeilen aus dem Hostsystem erhalten die Anwendung `system`.

Auf jedem Linux-Host führt der Agent `/var/ossec/bin/ns8-uptime` beim Start und dann jede
Stunde aus. Das Wazuh-Inventar kennt keine Uptime. NS8 - Fleet zeigt die Uptime und den letzten
Boot jedes Servers.

Das Skript reduziert außerdem das Routinerauschen:

- Rootcheck überspringt auf einem NS8-Knoten die Container-Images: ihre Layer enthalten
  absichtlich für alle beschreibbare Dateien. In einem LXC-Container durchsucht es `/dev`
  nicht, wo LXC seine eigenen Dateien ablegt.
- Die Dateiintegritätsprüfung überspringt auf jedem Host
  `/etc/pki/ca-trust/extracted/pem/directory-hash`. Ein Update von ca-certificates schreibt
  dort jede Datei neu. Die CA-Bundles bleiben überwacht.
- Das Audit-Log überspringt die routinemäßigen Starts und Stopps eines NS8-Knotens: die Timer
  für Datensicherung und Metriken, dnf-makecache, logrotate, die root-Sitzungen und einige weitere. Sie
  erzeugten etwa 730 Befunde pro Tag und Knoten. Übersprungen wird nur ein Erfolg durch
  systemd: eine fehlgeschlagene Unit, sshd, firewalld und jede andere Unit bleiben erhalten. Es
  überspringt außerdem den CrowdSec-Bouncer, wenn er eine gesperrte Adresse hinzufügt oder
  entfernt, etwa 80 Befunde pro Tag und Knoten. Eine Änderung an einer Regel oder einer Tabelle
  bleibt erhalten. Dafür ist ein Audit-Log in `/var/log/audit/audit.log` nötig. Debian hat
  standardmäßig keines.

### Härtung des Agents

Der Server darf nicht ändern, was ein Agent ausführt. Wenn jemand den Server übernimmt, darf er
auf den Agents kein root erlangen. Das Skript schaltet auf jedem Agent drei Funktionen von
Wazuh ab:

- Fernkonfiguration: `agent.remote_conf=0` in `/var/ossec/etc/local_internal_options.conf`.
  Eine gemeinsame `agent.conf` vom Server könnte den Agent dazu bringen, jede Datei als root zu
  lesen und zu senden.
- Active Response: `<active-response><disabled>yes</disabled>`. Das Modul verwendet sie nicht,
  CrowdSec sperrt bereits.
- Fern-Upgrade: `<agent-upgrade><enabled>no</enabled>`. Der Agent wird nur durch das Skript
  aktualisiert.

`--update` wendet alle Einstellungen dieses und des vorherigen Abschnitts auf bereits
installierte Agents an.

### Windows und macOS

Das Skript deckt nur Linux ab. Installieren Sie den Agent mit der
[Wazuh-Dokumentation](https://documentation.wazuh.com/current/installation-guide/wazuh-agent/index.html)
und registrieren Sie ihn dann mit demselben Token. Die oben beschriebene Härtung wird nicht
angewendet: stellen Sie sie von Hand ein. Diese Agents zeigen nie "Einrichtung veraltet" an.

### Die Agents aktualisieren

Das Skript fügt das Wazuh-Repository nicht hinzu, daher lassen Systemupdates den Agent
unberührt. Das ist Absicht: ein Agent darf nicht neuer sein als sein Server.

Die Seite Agents zeigt zwei Markierungen:

- Veraltet: der Agent läuft mit einer älteren Wazuh-Version als der Server.
- Einrichtung veraltet: der Agent läuft mit der richtigen Version, wurde aber von einem älteren
  Skript eingerichtet. Ein neues Modul-Release kann ändern, was das Skript auf dem Agent
  einstellt, wie die oben beschriebene Härtung.

Der "Update-Befehl" eines Agents liefert den Befehl, der darauf als root auszuführen ist. Er
lädt das Skript der Modulversion herunter, oder das von `main` bei einem Entwicklungs-Build:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/<module version>/scripts/install-agent.sh | sudo bash -s -- --update --version 5.0.0
```

`--update` installiert `--version`, wendet die Einstellungen des Skripts an und startet den
Agent neu. Schlüssel und Registrierung bleiben erhalten. Das Paket wird ersetzt, wenn sein
Inhalt abweicht, weil ein Release-Kandidat und das endgültige Release dieselbe Versionsnummer
haben können. Nach einem Update kann die Markierung "Einrichtung veraltet" noch bis zu einer
Stunde bestehen bleiben.

#### Viele Agents: Ansible

Das Modul führt das Update nie selbst aus. Bei vielen Agents führen Sie denselben Befehl mit
Ansible oder einem anderen Werkzeug aus, das Sie bereits verwenden. Das Playbook
[scripts/ansible/update-agents.yml](../../scripts/ansible/update-agents.yml) aktualisiert jeweils
20% der Agents und bricht beim ersten Fehler ab. Es verbindet sich als Benutzer, der root
werden kann.

```ini
[wazuh_agents]
web1.example.com
mail.example.com
```

```sh
ansible-playbook -i inventory.ini scripts/ansible/update-agents.yml \
    -e module_tag=1.2.0 -e wazuh_version=5.0.0
```

`module_tag` ist die Modulversion auf der Seite Über. `wazuh_version` ist der Wert `--version`
aus dem Update-Befehl. Beide sind erforderlich. Wenn die Kunden unterschiedliche Server
betreiben, setzen Sie beide pro Gruppe im Inventar.

### Einen Agent widerrufen

Auf der Seite Agents löscht "Widerrufen" den Agent vom Server. Seine bisherigen Ereignisse
bleiben erhalten. Der Dienst läuft auf dem Host weiter, bis Sie ihn dort entfernen. Um ihn
zurückzuholen, führen Sie das Skript erneut mit einem neuen Token und `--force` aus. Der Server
lehnt zwei Agents mit demselben Namen ab, widerrufen Sie daher zuerst den alten.

```sh
api-cli run module/wazuh1/list-agents
api-cli run module/wazuh1/remove-agent --data '{"id": "001"}'
```

## Kunden

Oft überwacht ein Server mehrere Kunden. Ein Kunde ist eine Agent-Gruppe von Wazuh. Ein Agent
gehört nur zu einem Kunden. Das Token legt ihn bei der Registrierung fest. Ein von Hand ohne
`--group` installierter Agent landet in `default`, das kein Kunde ist.

Ein Kundenname besteht aus Buchstaben, Ziffern, Punkten, Bindestrichen und Unterstrichen, bis
zu 128. Groß- und Kleinschreibung zählen: `acme` und `Acme` sind zwei Kunden.

Um einen Server zu verschieben, verwenden Sie "Kunden ändern" im Menü des Agents. Der Agent
behält seine ID. Bisherige Ereignisse behalten den alten Kunden. Der Zielkunde wird angelegt,
wenn er fehlt.

Ein Kunde kann entfernt werden, sobald er keine Agents mehr hat. Seine Zonen, Empfänger und
sein Telegram-Chat werden mit ihm entfernt.

```sh
api-cli run module/wazuh1/list-customers --data '{}'
api-cli run module/wazuh1/set-agent-customer --data '{"id": "001", "customer": "acme"}'
api-cli run module/wazuh1/remove-customer --data '{"name": "acme"}'
```

### Anmeldezonen

Geben Sie einem Kunden auf der Seite Kunden seine erlaubten Länder oder Kontinente. Eine
erfolgreiche Anmeldung von einer öffentlichen Adresse außerhalb davon erzeugt einen Befund. Die
Empfänger des Kunden erhalten eine E-Mail und sein Telegram-Chat eine Nachricht, falls er einen
hat. Die Admin-Empfänger und der Admin-Chat erhalten sie ebenfalls, unabhängig von der
Mindeststufe. Jeder Benutzer, jede Adresse und jeder Dienst wird einmal pro Tag gemeldet.

```sh
api-cli run module/wazuh1/set-customer --data '{"name": "acme", "zones": ["@EU", "CA"], "recipients": ["soc@acme.example"], "telegram_enabled": true, "telegram_chat_id": "-1001234567890"}'
```

- `name`: der Kunde. Er muss bereits existieren: ein Token oder "Kunden ändern" legt ihn an.
- `zones` (erforderlich): ISO-Ländercodes wie `FR`, oder Kontinente mit `@`: `@AF`, `@AN`,
  `@AS`, `@EU`, `@NA`, `@OC`, `@SA`. `NA` allein ist Namibia, `@NA` ist Nordamerika. Leer, um
  die Überwachung zu beenden.
- `recipients` (erforderlich): Adressen des Kunden, zusätzlich zu denen der Administratoren.
  Kann leer sein.
- `telegram_enabled`, `telegram_chat_id`: der Telegram-Chat des Kunden. Er erhält nur dann
  Nachrichten, wenn der Bot des Moduls eingeschaltet ist.

Ein Kunde ohne Zonen wird nicht überwacht, ebenso wenig ein Agent in `default`. Anmeldungen aus
dem LAN und über VPN haben kein Land und werden nicht geprüft.

| Dienst | Benutzer im Alarm | Benötigt |
| --- | --- | --- |
| Dovecot, SMTP, SSH, NS8 admin, Proxmox, SOGo | Anmeldename | nichts |
| Roundcube | E-Mail-Adresse | seine Option `log_logins`, gesetzt seit NethServer/ns8-roundcubemail#143 |
| Nextcloud | E-Mail-Adresse | ein Log-Level von 1 (info) oder niedriger |
| WebTop | Anmeldename | WebTop 5.27.5 oder neuer, das eine Logzeile `webtop-auth` schreibt |

## Benachrichtigungen

Ein Timer sendet die neuen Befunde: jede Minute an die Exportadresse, alle 5 Minuten per E-Mail
und Telegram. Er führt pro Kanal einen Cursor, sodass nichts verloren geht, wenn der Pod stoppt
oder der Endpunkt nicht erreichbar ist. Ein Befund kann zweimal gesendet werden, nie null Mal.

E-Mail und Telegram holen höchstens einen Tag nach. Nach einem längeren Ausfall werden die
älteren Befunde gezählt, aber nicht gesendet. Der Export hat keine Grenze. Ein neuer Kanal
beginnt zu dem Zeitpunkt, an dem er eingeschaltet wird: frühere Befunde werden nicht gesendet.

### E-Mail

Die E-Mail geht über den Smarthost des Clusters. Das Benutzerhandbuch zeigt, was sie enthält.
Routineereignisse von NS8 bleiben aus ihr heraus, bleiben aber im Export:

- Dienste, die ohne Fehler stoppen oder verschwinden, und die erfolgreichen Starts,
- CrowdSec-Sperren und dessen Änderungen an Firewall-Regeln,
- Schwachstellen,
- Proxmox-Änderungen an `/etc/pve`, die sudo-Zeile von anacron und die Spam-Signaturen von
  ClamAV.

Ein Dienst, der nicht startet, wird per E-Mail gemeldet, wenn `notify_min_level` auf `low` oder
`medium` steht. Ein Stopp von firewalld, ssh, auditd, chrony, wazuh-agent oder dem
CrowdSec-Dienst wird ebenfalls per E-Mail gemeldet.

### Telegram

Ein Bot sendet alle Telegram-Nachrichten der Instanz. Der Admin-Chat erhält dieselbe
Zusammenfassung wie die E-Mail, mit derselben Mindeststufe. Jeder Kundenchat erhält nur dessen
Anmeldungen von außerhalb der erlaubten Zonen.

So richten Sie ihn ein:

1. Erstellen Sie einen Bot mit [@BotFather](https://t.me/BotFather) und kopieren Sie sein Token.
2. Fügen Sie den Bot zur Admin-Gruppe oder zum Kanal hinzu. In einem Kanal machen Sie ihn zum
   Administrator. Bei einem privaten Chat senden Sie ihm eine Nachricht.
3. Fügen Sie in den Einstellungen das Token ein und schalten Sie den Bot ein.
4. Klicken Sie auf "Chats suchen". Es werden die Chats aufgelistet, denen der Bot während des
   letzten Tages beigetreten ist oder aus denen er eine Nachricht erhalten hat. Wählen Sie
   einen aus oder geben Sie seine ID von Hand ein.
5. Senden Sie eine Testnachricht und speichern Sie dann.

Für einen Kunden fügen Sie den Bot zu dessen Chat hinzu, wählen dann den Chat auf der Seite
Kunden und schalten die Telegram-Alarme des Kunden ein.

Jeder Chat führt seinen eigenen Cursor: ein nicht erreichbarer Chat wird allein erneut versucht
und führt nie dazu, dass ein anderer etwas zweimal erhält. Ein Kundenchat, der den Bot
dauerhaft ablehnt, wird übersprungen.

"Chats suchen" liest nur die Updates des Bots. Es bestätigt sie nicht, sodass ein mit einer
anderen Anwendung geteilter Bot weiter funktioniert. Es schlägt fehl, wenn bereits ein Webhook
sie liest. Geben Sie dann die Chat-ID von Hand ein.

Das Entfernen des Tokens schaltet den Bot aus und löscht alle Chat-IDs.

```sh
api-cli run module/wazuh1/list-telegram-chats --data '{}'
api-cli run module/wazuh1/test-telegram --data '{"chat_id": "-1001234567890"}'
```

### HTTPS-Export

Der Export sendet Pakete von bis zu 100 Befunden per POST an `export_url`, mit `export_token`
als Bearer-Token:

```json
{"source": "ns8-wazuh", "host": "wazuh.example.org", "findings": [{"_id": "...", "_index": "...", "_source": {}}]}
```

## Samba-Audit

Das Samba-Modul protokolliert Anmeldungen standardmäßig nicht. Um NS8 - Directory zu füllen,
schalten Sie das Audit einmalig auf dem Samba-Knoten ein. Ersetzen Sie `samba1` durch Ihre
Instanz:

```sh
runagent -m samba1 podman exec samba-dc sh -c 'echo "log level = 0 auth_json_audit:3 dsdb_json_audit:5 dsdb_password_json_audit:5 dsdb_group_json_audit:5" >> /etc/samba/include.conf'
runagent -m samba1 systemctl --user restart samba-dc
```

`include.conf` übersteht Samba-Updates. Der Knoten braucht einen Wazuh-Agent.

So schalten Sie es aus:

```sh
runagent -m samba1 podman exec samba-dc sed -i '/auth_json_audit/d' /etc/samba/include.conf
runagent -m samba1 systemctl --user restart samba-dc
```

## Eigene Erkennung hinzufügen

Das Modul lädt seine Decoder, Regeln und Dashboards bei jeder Konfiguration und jedem Update
aus `imageroot/content/`. Die Liste steht in [Architektur](architecture.md#erkennungsinhalte).

- Für ein Log, das den Server erreicht: fügen Sie in `imageroot/content/` einen Decoder und
  dann eine Regel hinzu.
- Für ein Log, das der Agent nicht liest: fügen Sie auf dem Agent in
  `/var/ossec/etc/ossec.conf` einen Block `<localfile>` hinzu und starten Sie ihn dann neu.
- Für eine zu überwachende Datei: fügen Sie sie dem Block `<syscheck>` des Agents hinzu.

## Aufbewahrung und Speicherplatz

Ereignisse und Befunde werden standardmäßig 365 Tage aufbewahrt. Ändern Sie dies unter
Einstellungen > Log-Speicherung, von 30 bis 3650 Tagen. Ein Log kann bis zu etwa einem Monat
länger bleiben, oder ein Zwölftel der Aufbewahrungsdauer bei mehr als einem Jahr. Die Details
stehen in [Architektur](architecture.md#aufbewahrung).

Planen Sie zuerst den Speicherplatz. Rechnen Sie mit etwa 20 MB pro Tag und NS8-Knoten, mehr
bei einem stark genutzten Mail- oder Webserver. Planen Sie für 365 Tage etwa 8 GB pro Knoten
ein, plus 20% freien Platz. Prüfen Sie nach einigen Tagen die tatsächliche Rate anhand der
Größe der Indizes `wazuh-events-v5-*`.

Die Seite Status warnt ab 80% Plattenbelegung. Bei 95% hört der Indexer auf zu schreiben, und
neue Logs gehen verloren.

## Ereignisse exportieren

Eine Tabelle im Dashboard zeigt höchstens 10000 Zeilen, eine verkehrsreiche Woche kann sie also
nicht darstellen. `export-events` blättert durch alle passenden Zeilen. Führen Sie es auf dem
Knoten des Moduls aus:

```sh
runagent -m wazuh1 export-events --from now-7d --module mail1 --gzip > mail1.tsv.gz
```

- `--from` (erforderlich), `--to` (Standard `now`): ein ISO-Datum wie `2026-12-01T00:00:00Z`,
  oder `now-1h`, `now-7d`.
- `--agent`, `--module`, `--program`: Name des Agents, NS8-Modul wie `mail1`, Programm wie
  `postfix/smtp`. Wiederholen Sie eine Option, um nach einem beliebigen ihrer Werte zu suchen.
- `--contains`: Wörter, die die Logzeile enthalten muss, in dieser Reihenfolge, unabhängig von
  Groß- und Kleinschreibung.
- `--all-events`: alle Ereignisse, nicht nur das NS8-Journal.
- `--format`: `tsv` (Standard) oder `ndjson`. TSV enthält Zeit, Agent, Modul, Programm und
  Logzeile. Tabulatoren, Zeilenumbrüche und Backslashes innerhalb eines Feldes werden als `\t`,
  `\n`, `\r` und `\\` geschrieben. NDJSON enthält alle Felder.
- `--gzip`: die Ausgabe komprimieren.
- `--count`: nur die Anzahl der Zeilen ausgeben. Führen Sie dies zuerst aus: ein stark
  genutzter Server erzeugt Millionen Zeilen pro Woche.

Beispiele:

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

Der Export liest nur. Der Fortschritt geht nach stderr. Jeder Export hinterlässt im Journal
eine Zeile mit seinen Filtern und der Zeilenanzahl, Tag `export-events`. Die Zeilen enthalten
Benutzernamen, Adressen und E-Mail-Adressen: halten Sie die Datei vertraulich.

## Hostname und Zertifikate

Legen Sie den Hostnamen ein für alle Mal fest. Die Agents prüfen ihn im Serverzertifikat.
`configure-module` lehnt einen neuen Namen ab, solange Agents registriert sind.

Das Modul erstellt eine interne Zertifizierungsstelle. Sie signiert die Zertifikate des
Indexers und der Agent-Ports. Alle sind 10 Jahre gültig. Die Agents binden die
Zertifizierungsstelle bei der Registrierung fest: eine neue bedeutet, dass sich jeder Agent neu
registrieren muss. Bewahren Sie die Datensicherung auf, sie enthält den Schlüssel.

Das Modul stellt ein Zertifikat selbst neu aus, wenn sich der Host ändert, nach einer
Wiederherstellung oder wenn eines fehlt. Mit dem folgenden Befehl stellen Sie alle von Hand neu
aus. Die Zertifizierungsstelle bleibt, und der Pod wird neu gestartet:

```sh
api-cli run module/wazuh1/renew-certificates --data '{}'
```

Let's Encrypt deckt nur das Dashboard ab.

## Update von 5.0.0-rc2

Release 1.3.4 und die kurz davor führen Wazuh `5.0.0-rc2` aus. Das nächste Release führt das
endgültige `5.0.0` aus. Das Update überführt die Daten des Servers in die neue Struktur. Von
`5.0.0-rc1` aus ist es nicht getestet: installieren Sie stattdessen einen neuen Server.

1. Erstellen Sie einen Snapshot der virtuellen Maschine oder führen Sie eine Datensicherung aus. Nach
   dem Update gibt es kein Zurück.
2. Aktualisieren Sie das Modul über das SoftwareCenter. Das dauert etwa 5 Minuten. Die Logs,
   die eingehen, während der Server neu startet und seine Regeln lädt, 2 bis 4 Minuten lang,
   gehen verloren. Die alten Ereignisse, die Befunde und das Inventar bleiben erhalten.
3. Öffnen Sie nach etwa 10 Minuten die Seite Status. Sie darf keine Meldung zum Indexer
   anzeigen. Falls doch, folgen Sie der [Fehlerbehebung](#fehlerbehebung).
4. Aktualisieren Sie jeden Agent, der "Einrichtung veraltet" anzeigt, mit seinem
   [Update-Befehl](#die-agents-aktualisieren). Ein Agent, der noch rc2 ausführt, sendet weiterhin
   seine Logs, das kann also warten.
5. Installieren Sie auf den Windows- und macOS-Agents das Paket `5.0.0` über das alte. Die
   Seite Agents markiert sie nie.
6. Führen Sie eine neue Datensicherung aus. Eine unter `5.0.0-rc2` erstellte Datensicherung
   braucht die Images dieser Version, und Docker Hub bietet sie nicht mehr an.

Ein Update eines gestoppten Moduls überführt die Daten nicht. Starten Sie das Modul und führen
Sie dann die Befehle der [Fehlerbehebung](#fehlerbehebung) aus.

## Datensicherung, Wiederherstellung und Klonen

Die NS8-Datensicherung deckt das Modul ab: einen Snapshot der Ereignisse, Befunde und Dashboards sowie
die Einstellungen, Kunden, Geheimnisse, Zertifizierungsstelle und Agent-Schlüssel. Der
Schwachstellen-Feed, etwa 7 GB, wird erneut heruntergeladen.

Eine Wiederherstellung auf einem anderen Knoten ergibt denselben Server mit seinen
Einstellungen. Lassen Sie den DNS-Namen auf den neuen Knoten zeigen: die Agents verbinden sich
ohne neues Token wieder. Auch ein Klon kopiert die Einstellungen.

Eine Wiederherstellung, ein Klon und eine Verschiebung deaktivieren Let's Encrypt, weil das DNS
möglicherweise noch auf den alten Knoten zeigt. Aktivieren Sie es in den Einstellungen wieder,
wenn der Hostname auf den neuen Knoten zeigt.

## Deinstallation

```sh
remove-module --no-preserve wazuh1
```

Die Agents laufen auf den Servern weiter. Entfernen Sie sie dort.

## Fehlerbehebung

`get-health` liefert, was die Seite Status zeigt: Zustand, Einrichtung und Plattenbelegung des
Indexers, die gestoppten Detektoren, die Anzahl der Agents, aktive und getrennte, und den
Ablauf des Agent-Zertifikats.

```sh
api-cli run module/wazuh1/get-health
```

Die Seite Status meldet, dass der Indexer nicht bereit ist: der Server zeichnet keine neuen
Ereignisse auf. `setup` ist `failed`, oder `content_error` nennt den Grund, warum die
Erkennungsregeln abgelehnt werden. `running` ist in den ersten Minuten nach einem Start normal.
Reparieren Sie den Indexer nach 15 Minuten, oder wenn der Wert `failed` ist. Er startet neu,
und seine Dokumente bleiben erhalten:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
```

Die Seite Status meldet, dass ein Detektor gestoppt ist: er erzeugt keinen Alarm. Wazuh hat den
Alias des Index verloren, der seine Abfragen enthält, was bei einem Update von `5.0.0-rc2`
passiert. Das Modul sucht alle 5 Minuten danach und repariert ihn. Wenn die Warnung länger als
15 Minuten bestehen bleibt, lesen Sie den Grund:

```sh
journalctl -t repair-detectors
```

Sie können ihn auch von Hand reparieren. Suchen Sie den Index, mit dem Namen des Detektors
anstelle von `wazuh-ioc`:

```sh
q() { runagent -m wazuh1 podman exec wazuh-indexer curl -sk --cert /usr/share/wazuh-indexer/config/certs/admin.pem --key /usr/share/wazuh-indexer/config/certs/admin-key.pem -X "$1" "https://localhost:9200/$2"; }
q GET '_cat/aliases/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=alias,index'
q GET '_cat/indices/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=index&expand_wildcards=all'
```

Der erste Befehl darf nichts anzeigen. Löschen Sie dann jeden Index des zweiten Befehls mit
seinem genauen Namen. Sie enthalten die Abfragen des Detektors, weder die Logs noch die Alarme:

```sh
q DELETE '.opensearch-sap-wazuh-ioc-detectors-queries-optimized-<id>-000001'
```

Wazuh legt sie innerhalb von ein bis zwei Minuten mit dem Alias neu an, und die Warnung
verschwindet.

Ein Agent bleibt getrennt: prüfen Sie vom Agent aus, dass der Hostname aufgelöst wird und dass
TCP 1514, 1515 und 1517 antworten. Lesen Sie dann `/var/ossec/logs/ossec.log` auf dem Agent.

Es kommt keine E-Mail an: prüfen Sie den Smarthost des Clusters und probieren Sie dann einen
echten `notify_sender`. Manche Smarthosts lehnen `wazuh@<host>` ab.

"Chats suchen" schlägt fehl: ein Webhook liest die Updates des Bots. Geben Sie die Chat-ID von
Hand ein.

Die Dashboards sind nach einer Installation leer: der Indexer braucht einige Minuten zum
Starten, und Wazuh lädt seine Regeln aus dem Internet herunter. Prüfen Sie `get-health`.
