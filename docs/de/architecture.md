# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-wazuh intern funktioniert. Zur täglichen Nutzung des Moduls siehe das
[Administratorhandbuch](admin-guide.md).

## Netzwerk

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

Der Pod veröffentlicht das Dashboard auf `127.0.0.1` mit dem vom Core vergebenen Port, hinter
Traefik. Er veröffentlicht 1514, 1515 und 1517 auf allen Adressen, und `create-module` öffnet
sie in der Firewall. Diese Ports sind fest, daher erlaubt das Image-Label
`org.nethserver.max-per-node=1` nur eine Instanz pro Knoten.

Der Agent verbindet sich immer mit dem Server. Der Server öffnet nie eine Verbindung zu einem
Agent.

## Komponenten

| Container | Image | Aufgabe |
| --- | --- | --- |
| `wazuh-manager` | `docker.io/wazuh/wazuh-manager` | nimmt die Agents an, verwaltet ihre Schlüssel und das Inventar, Wazuh API |
| `wazuh-indexer` | `docker.io/wazuh/wazuh-indexer` | Wazuh-Engine: dekodiert die Zeilen, führt die Regeln aus, speichert Ereignisse und Befunde |
| `wazuh-dashboard` | `docker.io/wazuh/wazuh-dashboard` | Weboberfläche, Dashboards |

Die drei Images sind in `build-images.sh` auf `5.0.0` festgelegt.

### Systemd-Units

`wazuh.service` führt `fix-perms` aus, erstellt den Pod und startet die drei Container-Units.
Der Heap des Indexers beträgt 2 GB. `fix-perms` schaltet das Memory-Mapping der Indexdateien
ab, wenn `vm.max_map_count` unter 262144 liegt.

| Timer | Läuft | Aufgabe |
| --- | --- | --- |
| `send-findings-export.timer` | jede Minute | `send-findings --export` |
| `send-findings-email.timer` | alle 5 Minuten | `send-findings --email`: E-Mail, Telegram für Admin und Kunden |
| `provision-retention.timer` | jede Stunde | `provision-retention` |
| `repair-detectors.timer` | alle 5 Minuten | `repair-detectors` |

### Volumes

| Volume | Enthält | Datensicherung |
| --- | --- | --- |
| `wazuh-indexer-data` | Indizes | über einen Snapshot |
| `wazuh-snapshots` | Snapshot-Repository | ja |
| `wazuh-logs` | Logs des Managers | nein |
| `wazuh-etc` | Konfiguration des Managers, Agent-Schlüssel, Gruppen | ja |
| `wazuh-queue` | Warteschlangen des Managers | ja, ohne den Schwachstellen-Feed `vd` |
| `wazuh-api-configuration` | Einstellungen der Wazuh API | ja |
| `wazuh-multigroups` | Daten der Agent-Gruppen | ja |
| `wazuh-data`, `wazuh-dashboard-config`, `wazuh-dashboard-custom` | aus dem Image neu erzeugt | nein |

Die ersten drei können bei der Installation auf eine zusätzliche Festplatte gelegt werden.

## Erkennungsinhalte

Wazuh lädt seine eigenen Decoder und Regeln vom Dienst Wazuh CTI herunter. Sie decken gängige
Linux-Dienste ab, keine NS8-Anwendungen. Das Modul ergänzt seine eigenen in
`imageroot/content/` und lädt sie bei jeder Konfiguration und jedem Update mit
`provision-content` und `provision-detector`.

| Quelle | Dekodierte Zeilen |
| --- | --- |
| SSH, Dovecot, NS8 API server | Anmeldungen und Fehlversuche, mit Benutzer und Quell-IP |
| Postfix, Rspamd | SMTP-Anmeldungen, abgewiesene E-Mails, Zustellungen, Spam |
| Traefik | Zugriffszeilen des NS8-Proxys und der nginx- und apache-Sites dahinter: IP, Methode, Pfad, Status, User-Agent |
| CrowdSec | Alarme und Sperren |
| Samba AD | Domänenanmeldungen, Änderungen an Gruppen, Passwörtern, Konten und Richtlinien |
| SOGo, Roundcube, Nextcloud, WebTop, Matrix, Ejabberd, Mattermost | Anmeldungen oder Fehlversuche |
| NethVoice | fehlgeschlagene SIP-, CTI- und Reports-Anmeldungen |
| Proxmox VE | Anmeldungen, Fehlversuche und Aufgaben |
| ns8-uptime | Uptime und Boot-Zeit jedes Servers |

Jede Journalzeile wird behalten, auch ohne detaillierten Decoder. Das gilt auch für jede Zeile
einer Logdatei, die der Agent liest, mit dem Dateipfad als Programm. Mit
`index_unclassified_events` werden auch die übrigen Zeilen behalten, die kein Decoder kennt.

Dreizehn Regeln, zwölf davon aktiv:

| Regel | Stufe |
| --- | --- |
| NS8 authentication failure | low |
| NS8 mail authentication failure | informational: meist Password Spraying aus dem Internet |
| NS8 CrowdSec scenario triggered | informational: die Adresse ist bereits gesperrt |
| NS8 mail virus found | low |
| NS8 mail relay denied | low |
| NS8 domain account locked | medium |
| NS8 domain admin group changed | high |
| NS8 domain password reset | low |
| NS8 domain password policy changed | medium |
| NS8 web scan | aus: ein Befund pro Anfrage. NS8 - Web zeigt die Scans |
| NS8 Proxmox guest destroyed | high |
| NS8 Proxmox backup failed | medium |
| NS8 login from outside the allowed zones | medium |

### Anmeldezonen

`provision-zones` schreibt die erlaubten Zonen jedes Kunden in eine Schlüssel-Wert-Datenbank
der Engine. Der Decoder `99-login-zone` läuft nach den Anmelde-Decodern der Dienste aus der
Tabelle im Administratorhandbuch. Bei einer erfolgreichen Anmeldung von einer öffentlichen
Adresse liest er den Kunden aus der Agent-Gruppe und vergleicht Land und Kontinent laut GeoIP
mit den Zonen. Liegen sie außerhalb, erzeugt die Regel `70-login-outside-zones` einen Befund.
Ein Kunde ohne Zonen wird nicht geschrieben, und ein Agent in `default` hat keinen Kunden.

### Dashboards

`provision-dashboards` lädt bei jeder Konfiguration und jedem Update die zehn Dashboards aus
`imageroot/content/dashboards/` und überschreibt sie. Außerdem setzt es `discover:sampleSize`
auf 10000.

## Befunde nach außen: send-findings

```mermaid
flowchart LR
    I[("findings<br/>in the indexer")] --> S["send-findings"]
    S -- "every minute,<br/>batches of 100" --> X["HTTPS export"]
    S -- "every 5 minutes,<br/>noise removed" --> E["admin email"]
    S --> TA["admin Telegram chat"]
    S -- "zone logins only" --> C["customer email<br/>and Telegram"]
```

Jeder Kanal führt seinen eigenen Cursor im Modulzustand: den Zeitpunkt des letzten gesendeten
Befunds. Ein Lauf liest die Befunde nach dem Cursor, sendet sie und verschiebt dann den Cursor.
Ein fehlgeschlagener Versand lässt den Cursor stehen, sodass der nächste Lauf erneut sendet.
Ein Befund kann zweimal hinausgehen, nie null Mal. Ein neuer Cursor beginnt beim aktuellen
Zeitpunkt.

E-Mail und Telegram lesen höchstens einen Tag zurück (`MAX_CATCH_UP`). Die älteren Befunde
werden in der Nachricht nur gezählt. Der Export hat keine Grenze.

`wazuh_noise.py` enthält die Routinebefunde, die in E-Mail und Telegram weggelassen werden, und
den Filter `Routine findings hidden` von NS8 - Fleet. Befunde zu Anmeldezonen übergehen die
Mindeststufe und werden auf jedem Kanal einen Tag lang pro Kunde, Benutzer, Adresse und Dienst
dedupliziert.

Eine Dateiänderung, die bis zu 13 Stunden nach einem Paketereignis auf demselben Agent und
mindestens eine Minute danach gefunden wird, wird als Dateiänderung nach Paket-Updates
gruppiert.

## Aufbewahrung

`provision-retention` schreibt die Wazuh-Indexrichtlinien der Ereignis- und Befund-Streams neu.
Wazuh hat 16 Streams. Ein Index pro Tag ergäbe Tausende Indizes pro Jahr, mehr als das
Shard-Limit eines einzelnen Knotens. Daher wird jeder Stream alle 30 Tage rotiert, oder bei
mehr als einem Jahr nach jedem Zwölftel der Aufbewahrungsdauer, und weiterhin bei den 20 GB der
Wazuh-Richtlinie. Ein Index wird gelöscht, sobald seine neueste Zeile älter als die
Aufbewahrungsdauer ist. Eine Zeile bleibt mindestens für die Aufbewahrungsdauer und etwa eine
Rotation länger.

Der Indexer schreibt die Wazuh-Richtlinien bei jedem Start zurück, daher führt der Timer das
Skript jede Stunde aus. Eine von Hand geänderte Richtlinie wird überschrieben.

## Zertifikate

`create-module` erstellt eine interne Zertifizierungsstelle, 10 Jahre gültig. Sie signiert die
Zertifikate für Indexer, Dashboard, Admin, Connector und `remoted`, ebenfalls 10 Jahre gültig.
`remoted` bedient die Agent-Ports und enthält den Hostnamen, den die Agents prüfen.

`renew-certs` stellt ein Zertifikat neu aus, wenn es fehlt oder nicht von der aktuellen
Zertifizierungsstelle signiert ist, und `remoted`, wenn sich der Host ändert.
`configure-module` startet dann den Pod neu. Die Aktion `renew-certificates` stellt alle neu
aus und startet den Pod neu.

## LDAP

`setup-ldap` richtet den Indexer und die Wazuh API auf den LDAP-Proxy des Knotens aus und
ordnet die zwei Gruppen ihren Rollen zu. Es wartet bis zu etwa zwei Minuten auf die Wazuh API.
Das Ereignis `user-domain-changed` führt es erneut aus, wenn sich das Bind-Passwort der Domäne
ändert.

## Datensicherung und Wiederherstellung

Vor der Datensicherung legt `module-dump-state` einen Snapshot der Ereignisse, Befunde, Zustände,
Agents und Dashboards im Volume `wazuh-snapshots` ab. `module-cleanup-state` läuft danach. Die
Datensicherung enthält `state/secrets`, `state/ca`, `state/certs`, `state/customers.json` und die oben
aufgeführten Volumes. `etc/state-exclude.conf` lässt den Schwachstellen-Feed weg, etwa 7 GB.

`restore-module` kopiert die Einstellungen zurück und führt `configure-module` aus, das die
nötigen Zertifikate ausstellt und den Pod startet. Dann lädt `restore-snapshot` den Snapshot,
und Detektor, Aufbewahrung und Dashboards werden erneut geladen. Die Agents behalten ihre
Schlüssel und verbinden sich wieder mit demselben Hostnamen.

`clone-module` kopiert alle Einstellungen, einschließlich Aufbewahrung, Benachrichtigungen und
Telegram.

## Update

`update-module.d` läuft in dieser Reihenfolge:

| Schritt | Aufgabe |
| --- | --- |
| `10migrate_rc2` | überführt die Volumes eines Moduls mit `5.0.0-rc1` in die Struktur von `5.0.0-rc2`, ergänzt das Dashboard-Zertifikat |
| `15migrate_indices` | überführt die Indizes von `5.0.0-rc2` in die Struktur von `5.0.0` und behält dabei ihre Dokumente |
| `20restart` | startet den Pod mit den neuen Images neu |
| `30wait_setup` | wartet auf die Einrichtung des Indexers und migriert die Indizes erneut, wenn sie blockiert ist |
| `40remove_alerting_outputs` | entfernt die Alerting-Monitore früherer Versionen, ersetzt durch `send-findings` |
| `50provision_content` | lädt Decoder, Regeln, Aufbewahrung und Dashboards neu |

`15migrate_indices` tut nichts, sobald die Indizes die Struktur von `5.0.0` haben. Das
Setup-Plugin des Indexers aktualisiert dann ihr Mapping selbst. Solange die Einrichtung nicht
`ready` ist, zeichnet der Server kein Ereignis auf. So reparieren Sie es von Hand:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
runagent -m wazuh1 wait-setup
```

## Aktionen

| Aktion | Aufgabe |
| --- | --- |
| `configure-module` | Einstellungen, Traefik-Route, Zertifikate, LDAP, Administratorpasswort, Inhalte |
| `get-configuration` | liest die Einstellungen, nie die Geheimnisse |
| `get-health` | Zustand und Speicherplatz des Indexers, gestoppte Detektoren, Agents, Ablauf des Zertifikats |
| `get-enrollment-token` | Token für einen Tag und bis zu 100 Agents |
| `list-agents`, `remove-agent` | Agents mit Kunde, Version und Einrichtung, Widerruf |
| `list-customers`, `set-customer`, `remove-customer` | Kunden und ihre Zonen |
| `set-agent-customer` | verschiebt einen Agent zu einem anderen Kunden |
| `list-telegram-chats`, `test-telegram` | sucht die Chats des Bots, sendet einen Test |
| `renew-certificates` | stellt die Zertifikate neu aus |
| `clone-module`, `restore-module` | Kopie und Wiederherstellung |
