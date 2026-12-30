# Benutzerhandbuch

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · **Deutsch**

Dieses Handbuch ist für die Person, die die Alarme liest: ein Sicherheitsteam oder ein
Administrator, der die Server überwacht. Ihr Administrator gibt Ihnen die Adresse, zum
Beispiel `https://wazuh.example.org/`, und ein Konto. Es richtet sich auch an die Kunden, die
nur die Anmeldealarme per E-Mail oder Telegram erhalten.

## Anmelden

Öffnen Sie die Adresse und melden Sie sich mit Ihrem Domänenkonto oder mit dem lokalen Konto
`admin` an. Ein Mitglied der Administratorgruppe kann alles ändern. Ein Mitglied der Gruppe mit
Lesezugriff sieht Ereignisse, Befunde und Agents, ändert aber nichts.

## Ereignisse und Befunde

```mermaid
flowchart LR
    L["Log line<br/>from a server"] --> E["Event<br/>stored, searchable"]
    E -- "a rule matches" --> F["Finding<br/>the alert"]
    F --> N["Email, Telegram,<br/>HTTPS export"]
```

Jede Logzeile, die die Server senden, wird zu einem Ereignis mit Feldern wie Benutzer,
Quell-IP oder URL. Wenn eine Regel auf ein Ereignis passt, speichert Wazuh einen Befund. Das
ist der Alarm. Jeder Befund hat eine Stufe: informational, low, medium, high oder critical.

## Dashboards

Öffnen Sie Explore > Dashboards (Erkunden > Dashboards). Das Modul liefert zehn:

| Dashboard | Inhalt |
| --- | --- |
| NS8 - Journal | jede Logzeile, wie `journalctl` |
| NS8 - Logins | Anmeldungen und Fehlversuche bei jedem Dienst, mit je einer Karte |
| NS8 - Web | Statuscodes, Fehler, Scans, mit Karten der Besucher und der Scanner |
| NS8 - CrowdSec | Angriffe und Sperren: Zähler, zwei Karten und unter jeder Karte eine Tabelle nach Adresse |
| NS8 - Fleet | Alarme nach Stufe, Regel und MITRE-Taktik, letzte Meldung und Uptime pro Server |
| NS8 - System changes | Änderungen an Konten, Gruppen, Diensten und Firewall |
| NS8 - Mail | gesendete und abgewiesene E-Mails, Spam, Viren, mit Karten der Herkunftsländer |
| NS8 - Directory | Anmeldungen und Änderungen der Samba-Domäne |
| NS8 - Telephony | fehlgeschlagene NethVoice-Anmeldungen, mit einer Karte |
| NS8 - Proxmox | Proxmox-VE-Anmeldungen, Aufgaben, Datensicherungen, gelöschte Gäste, mit einer Karte |

Jedes Dashboard hat eine Auswahl Customer und eine Auswahl Agent. Journal, Logins und Telephony
haben außerdem eine Auswahl Application, um ein NS8-Modul wie `mail1` zu wählen. Web hat eine
Auswahl Site. Logins, Web, CrowdSec und Telephony haben eine Auswahl Country. Um ein Land
auszublenden, wählen Sie es aus, klicken Sie auf seinen Filter und wählen Sie
"Ergebnisse ausschließen".

Länder und Städte stammen aus GeoIP, nur für öffentliche Adressen. Die Karten brauchen
Internetzugang in Ihrem Browser. Die Karte Successful logins zeigt einen Kreis pro Stadt, mit
Name und Land beim Überfahren mit der Maus. Ein Klick auf einen Kreis filtert nach dieser
Stadt.

Logtabellen laden die 10000 neuesten Zeilen, 50 pro Seite. Schränken Sie den Zeitraum ein, um
ältere Zeilen zu sehen. Für mehr Zeilen bitten Sie Ihren Administrator um einen Export.

NS8 - Fleet blendet die Routinebefunde mit dem Filter `Routine findings hidden` aus: Dienste,
die ohne Fehler starten oder stoppen, CrowdSec-Sperren und Ähnliches. Entfernen Sie den Filter,
um sie zu sehen.

NS8 - Directory bleibt leer, bis Ihr Administrator das Samba-Audit einschaltet.

Ihr Administrator kann die Dashboards jederzeit neu laden. Eine in der Oberfläche vorgenommene
Änderung geht dann verloren. Klonen Sie ein Dashboard, bevor Sie es bearbeiten.

## E-Mail

Wenn Ihr Administrator die E-Mail eingeschaltet hat, erhalten Sie alle 5 Minuten eine E-Mail
mit den neuen Befunden ab einer Mindeststufe. Gibt es nichts Neues, kommt keine E-Mail. Der
Betreff nennt den Server, zum Beispiel `Wazuh: 12 new findings on wazuh.example.org`.

Die Befunde sind nach Kunde und dann nach Server gruppiert, mit einer Anzahl pro Regel:

```text
12 new findings.

Customer acme

r1-node1
  2 x User account kuma13 deleted
  1 x Group deleted - kuma13

Open the dashboard: https://wazuh.example.org/
```

Einige Befunde bekommen einen eigenen Block:

- Anmeldungen von außerhalb der erlaubten Zonen eines Kunden stehen zuerst in dessen Block,
  vollständig, unabhängig von der Mindeststufe.
- Dateien, die bis zu 13 Stunden nach einer Installation, Aktualisierung oder Entfernung eines
  Pakets auf demselben Server geändert wurden, werden als Dateiänderungen nach
  Paket-Updates gezählt, getrennt von den neuen Befunden. Meist sind sie das Update selbst. Der
  Dateiscan läuft alle 12 Stunden. Eine Änderung durch ein nächtliches Update erscheint daher
  beim nächsten Scan. Ein Update des NS8 Core ist kein Paket-Update: seine Dateien bleiben in
  den neuen Befunden.

Routineereignisse von NS8 bleiben aus der E-Mail heraus: Dienste, die ohne Fehler stoppen,
CrowdSec-Sperren, Schwachstellen. Suchen Sie sie in den Dashboards.

Nach einem Ausfall von mehr als einem Tag werden die älteren Befunde in der E-Mail gezählt,
aber nicht aufgelistet. Suchen Sie sie in NS8 - Fleet.

## Telegram

Der Admin-Chat erhält dieselbe Zusammenfassung wie die E-Mail, zur selben Zeit. Jede Nachricht
beginnt mit dem Servernamen, da ein Chat die Alarme mehrerer Server erhalten kann.

## Anmeldealarme für einen Kunden

Ihr Administrator kann angeben, aus welchen Ländern oder Kontinenten sich die Benutzer Ihrer
Firma anmelden. Wenn sich einer Ihrer Benutzer von einer öffentlichen Adresse an einem anderen
Ort anmeldet, erhalten Sie eine E-Mail oder eine Telegram-Nachricht in Ihrem Chat:

```text
Logins of acme from outside its allowed zones (Europe (continent), Canada (CA)):

2026-10-16 07:35 UTC  root on ssh from 86.201.48.4 (Paris, France), server mail1

Each user, address and service is reported once a day.
```

Die Zeile nennt Uhrzeit, Benutzer, Dienst, Adresse mit ihrem Ort und Server. Wenn Sie diese
Anmeldung nicht kennen, ändern Sie das Passwort dieses Benutzers und informieren Sie Ihren
Administrator.

Anmeldungen aus Ihrem LAN oder einem VPN werden nie gemeldet: sie haben kein Land.
