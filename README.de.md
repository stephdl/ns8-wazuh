# ns8-wazuh

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Deutsch**

Ein zentraler [Wazuh](https://wazuh.com)-5-Server für [NethServer 8](https://github.com/NethServer/ns8-core).
Die Wazuh-Agents auf Ihren Servern senden ihm ihre Logs. Der Server dekodiert sie, erzeugt
Alarme und hält standardmäßig alles ein Jahr lang durchsuchbar. Neue Alarme gehen per E-Mail,
Telegram oder an eine HTTPS-Adresse hinaus.

Betreiben Sie ihn auf einem eigenen Knoten, außerhalb der Cluster, die er überwacht. Das Modul
führt Wazuh `5.0.0` aus. Der Plan und die offenen Punkte stehen in
[docs/PLAN.md](docs/PLAN.md) (auf Englisch).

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

Der Agent läuft auf jedem überwachten Server. Er liest das Journal, überwacht Dateiänderungen,
listet die Pakete auf und prüft die Konfiguration. Er verbindet sich immer mit dem Server, nie
umgekehrt. Deshalb braucht nur der Wazuh-Knoten offene eingehende Ports.

Der Indexer zerlegt jede Zeile in Felder wie Benutzer, Quell-IP oder URL und speichert sie als
Ereignis. Wenn eine Regel auf ein Ereignis passt, speichert er einen Befund: das ist der Alarm.
Das Dashboard zeigt Ereignisse, Befunde und Agents. Das Modul ergänzt Decoder, Regeln und zehn
Dashboards für NS8-Anwendungen: E-Mail, Anmeldungen, Web, CrowdSec, Samba AD, NethVoice,
Proxmox VE und mehr.

Ein Server kann mehrere Kunden überwachen. Jeder Agent gehört zu einem Kunden, und jedes
Dashboard hat eine Auswahl Customer. Ein Kunde kann einen Alarm erhalten, wenn sich einer
seiner Benutzer aus einem Land außerhalb seiner erlaubten Zonen anmeldet.

## Dokumentation

- [Administratorhandbuch](docs/de/admin-guide.md): für den NS8-Administrator. Installation,
  Einstellungen, Agents, Kunden, Benachrichtigungen, Aufbewahrung, Datensicherung,
  Export der Ereignisse, Fehlerbehebung.
- [Benutzerhandbuch](docs/de/user-guide.md): für die Person, die die Alarme liest. Anmeldung, die
  Dashboards, die Befunde, die E-Mail- und Telegram-Nachrichten.
- [Architektur](docs/de/architecture.md): Container, Ports, Erkennungsinhalte, Timer,
  Aufbewahrung, Zertifikate, Datensicherung und Aktionen.

## Schnellstart

Der Knoten braucht mindestens 6 GB RAM, 50 GB Festplattenplatz und Internetzugang.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `wazuh1`. Füllen Sie dann
die Seite Einstellungen aus, oder:

```sh
api-cli run module/wazuh1/configure-module --data '{"host": "wazuh.example.org", "lets_encrypt": false, "admin_password": "Change.Me-2026"}'
```

Let's Encrypt benötigt für `host` einen gültigen öffentlichen Domainnamen, der auf den Knoten
zeigt. Setzen Sie `lets_encrypt` nur dann auf `true`. Legen Sie den Hostnamen ein für alle Mal fest: die
Agents prüfen ihn, und er kann nicht geändert werden, solange Agents registriert sind.

Öffnen Sie `https://wazuh.example.org/` und melden Sie sich als `admin` an. Erstellen Sie dann
auf der Seite Agents ein Registrierungstoken und führen Sie den angezeigten Befehl als root auf
jedem Linux-Server aus.

## Bekannte Einschränkungen

- Eine Instanz pro Knoten: die Agent-Ports 1514, 1515 und 1517 sind fest.
- Das Installationsskript deckt nur Linux ab. Agents für Windows und macOS werden von Hand
  installiert.
- Wazuh lädt seine Regeln aus dem Internet herunter. Der Knoten braucht Zugang dazu.
- Das Modul aktualisiert die Agents nie. Ein Administrator führt den Update-Befehl auf jedem
  Agent aus, oder mit Ansible.
- Ein in der Oberfläche geändertes Dashboard wird bei der nächsten Konfiguration oder beim
  nächsten Update überschrieben. Klonen Sie es, bevor Sie es bearbeiten.
- Bei 95% Plattenbelegung hört der Indexer auf zu schreiben, und neue Logs gehen verloren. Die
  Seite Status warnt ab 80%.

## Tests

Die Unit-Tests der Python-Bibliothek laufen in Containern, mit Python 3.11 und 3.13, den
Versionen des NS8 Core. Sie brauchen nur podman, und die CI führt denselben Befehl aus, bevor
sie das Image baut.

```sh
tests/unit/run.sh
```

Die Robot-Framework-Tests in [tests/](tests/) laufen auf einem NS8-Knoten, in einem von zwei
Szenarien:

- `install` installiert das zu testende Image auf einem sauberen Knoten.
- `update` installiert Release 1.3.4 mit Wazuh `5.0.0-rc2` und registriert einen Agent, dann
  wechselt es mit `update-module` auf das zu testende Image. Docker Hub hat die rc2-Tags
  gelöscht, deshalb stellt [tests/rc2-mirror.sh](tests/rc2-mirror.sh) diese Images auf dem
  Testknoten bereit.

Beide registrieren dann einen Agent auf demselben Knoten und prüfen die wichtigsten Funktionen.
Der Knoten braucht Internetzugang. Die CI führt nach jedem Image-Build beide Szenarien in einer
virtuellen QEMU-Maschine aus. Um ein Szenario von Hand auszuführen, übergeben Sie
`-v SCENARIO:update` an Robot.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/wazuh:latest
```

Der Leader führt die Befehle aus. Um das Modul und den Agent auf einem anderen Knoten des
Clusters zu installieren:

```sh
ROBOT_ARGS="-v INSTALL_NODE:2 -v INSTALL_ADDR:<node address>" ./test-module.sh <leader address> <image>
```

## Übersetzungen

Die Oberfläche ist ins Englische, Französische, Italienische, Deutsche, Spanische,
Portugiesische, brasilianische Portugiesisch und Baskische übersetzt, in
`ui/public/i18n/<lang>/translation.json`. Diese README und die Seiten in `docs/` sind ins
Französische, Spanische, Italienische und Deutsche übersetzt, in `README.<lang>.md` und
`docs/<lang>/`. `docs/PLAN.md` bleibt auf Englisch.
