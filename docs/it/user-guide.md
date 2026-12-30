# Guida utente

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · **Italiano** · [Deutsch](../de/user-guide.md)

Questa guida è per chi legge gli avvisi: un team di sicurezza, o un amministratore che
sorveglia i server. L'amministratore fornisce l'indirizzo, per esempio
`https://wazuh.example.org/`, e un account. La guida riguarda anche i clienti che ricevono solo
gli avvisi di accesso per email o su Telegram.

## Accedere

Aprire l'indirizzo e accedere con il proprio account di dominio, oppure con l'account locale
`admin`. Un membro del gruppo degli amministratori può modificare tutto. Un membro del gruppo
di sola lettura vede eventi, rilevamenti e agent, ma non modifica nulla.

## Eventi e rilevamenti

```mermaid
flowchart LR
    L["Log line<br/>from a server"] --> E["Event<br/>stored, searchable"]
    E -- "a rule matches" --> F["Finding<br/>the alert"]
    F --> N["Email, Telegram,<br/>HTTPS export"]
```

Ogni riga di log inviata dai server diventa un evento, con campi come utente, IP di origine o
URL. Quando una regola corrisponde a un evento, Wazuh memorizza un rilevamento. Quello è
l'avviso. Ogni rilevamento ha un livello: informativo, basso, medio, alto o critico.

## Dashboard

Aprire Explore > Dashboards (Esplora > Dashboard). Il modulo ne fornisce dieci:

| Dashboard | Contenuto |
| --- | --- |
| NS8 - Journal | tutte le righe di log, come `journalctl` |
| NS8 - Logins | accessi ed errori di accesso su ogni servizio, ciascuno con una mappa |
| NS8 - Web | codici di stato, errori, scansioni, con mappe dei visitatori e degli scanner |
| NS8 - CrowdSec | attacchi e ban: contatori, due mappe e sotto ogni mappa una tabella per indirizzo |
| NS8 - Fleet | avvisi per livello, regola e tattica MITRE, ultimo report e uptime di ogni server |
| NS8 - System changes | modifiche ad account, gruppi, servizi e firewall |
| NS8 - Mail | posta inviata e rifiutata, spam, virus, con mappe dei paesi di origine |
| NS8 - Directory | accessi e modifiche del dominio Samba |
| NS8 - Telephony | accessi NethVoice falliti, con una mappa |
| NS8 - Proxmox | accessi, task, backup e guest eliminati di Proxmox VE, con una mappa |

Ogni dashboard ha un selettore Customer (cliente) e uno Agent. Journal, Logins e Telephony
hanno anche un selettore Application (applicazione), per scegliere un modulo NS8 come `mail1`.
Web ha un selettore Site (sito). Logins, Web, CrowdSec e Telephony hanno un selettore Country
(paese). Per nascondere un paese, selezionarlo, fare clic sul suo filtro e scegliere Exclude
results (escludi i risultati).

Paesi e città derivano da GeoIP, solo per gli indirizzi pubblici. Le mappe richiedono
l'accesso a Internet nel browser. La mappa Successful logins (accessi riusciti) mostra un
cerchio per città, con nome e paese al passaggio del mouse. Un clic su un cerchio filtra quella
città.

Le tabelle dei log caricano le 10000 righe più recenti, 50 per pagina. Restringere
l'intervallo di tempo per vedere le righe più vecchie. Per avere più righe, chiedere
un'esportazione all'amministratore.

NS8 - Fleet nasconde i rilevamenti di routine con il filtro `Routine findings hidden`: servizi
che si avviano o si fermano senza errori, ban di CrowdSec e simili. Rimuovere il filtro per
vederli.

NS8 - Directory resta vuota finché l'amministratore non attiva l'audit di Samba.

L'amministratore può ricaricare le dashboard in qualsiasi momento, e una modifica fatta
nell'interfaccia va allora persa. Clonare una dashboard prima di modificarla.

## Email

Quando l'amministratore l'ha attivata, ogni 5 minuti arriva un'email con i nuovi rilevamenti,
pari o superiori a un livello minimo. Niente di nuovo, nessuna email. L'oggetto indica il
server, per esempio `Wazuh: 12 new findings on wazuh.example.org`.

I rilevamenti sono raggruppati per cliente, poi per server, con un conteggio per regola:

```text
12 new findings.

Customer acme

r1-node1
  2 x User account kuma13 deleted
  1 x Group deleted - kuma13

Open the dashboard: https://wazuh.example.org/
```

Alcuni rilevamenti hanno un blocco a sé:

- Gli accessi da fuori delle zone consentite di un cliente compaiono per primi nel suo blocco,
  per intero, qualunque sia il livello minimo.
- I file modificati fino a 13 ore dopo l'installazione, l'aggiornamento o la rimozione di un
  pacchetto sullo stesso server vengono contati come modifiche di file dopo gli aggiornamenti
  dei pacchetti, separatamente dai nuovi rilevamenti. Nella maggior parte dei casi sono dovuti
  all'aggiornamento stesso. La scansione dei file viene eseguita ogni 12 ore, quindi una
  modifica dovuta a un aggiornamento notturno compare alla scansione successiva. Un
  aggiornamento del core di NS8 non è un aggiornamento di pacchetti: i suoi file restano tra i
  nuovi rilevamenti.

Gli eventi NS8 di routine restano fuori dall'email: servizi che si fermano senza errori, ban di
CrowdSec, vulnerabilità. Cercarli nelle dashboard.

Dopo un'interruzione di più di un giorno, i rilevamenti più vecchi vengono contati nell'email
ma non elencati. Cercarli in NS8 - Fleet.

## Telegram

La chat dell'amministratore riceve lo stesso riepilogo dell'email, nello stesso momento. Ogni
messaggio inizia con il nome del server, dato che una chat può ricevere gli avvisi di più
server.

## Avvisi di accesso per un cliente

L'amministratore può assegnare a un'azienda cliente i paesi o i continenti da cui i suoi
utenti effettuano l'accesso. Quando uno di loro accede da un indirizzo pubblico situato
altrove, l'azienda riceve un'email, o un messaggio Telegram nella propria chat:

```text
Logins of acme from outside its allowed zones (Europe (continent), Canada (CA)):

2026-10-16 07:35 UTC  root on ssh from 86.201.48.4 (Paris, France), server mail1

Each user, address and service is reported once a day.
```

La riga indica l'ora, l'utente, il servizio, l'indirizzo e la sua posizione, e il server. Se
non si riconosce questo accesso, cambiare la password di quell'utente e avvisare
l'amministratore.

Gli accessi dalla LAN o da una VPN non vengono mai segnalati: non hanno un paese.
