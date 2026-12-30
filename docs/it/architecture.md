# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona ns8-wazuh al suo interno. Per l'uso quotidiano del modulo, vedere la
[guida per l'amministratore](admin-guide.md).

## Rete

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

Il pod pubblica la dashboard su `127.0.0.1` con la porta assegnata dal core, dietro Traefik.
Pubblica le porte 1514, 1515 e 1517 su tutti gli indirizzi, e `create-module` le apre nel
firewall. Queste porte sono fisse, perciò l'etichetta dell'immagine
`org.nethserver.max-per-node=1` consente una sola istanza per nodo.

È sempre l'agent a connettersi al server. Il server non apre mai una connessione verso un
agent.

## Componenti

| Container | Immagine | Ruolo |
| --- | --- | --- |
| `wazuh-manager` | `docker.io/wazuh/wazuh-manager` | riceve gli agent, ne conserva chiavi e inventario, API Wazuh |
| `wazuh-indexer` | `docker.io/wazuh/wazuh-indexer` | motore Wazuh: decodifica le righe, esegue le regole, memorizza eventi e rilevamenti |
| `wazuh-dashboard` | `docker.io/wazuh/wazuh-dashboard` | interfaccia web, dashboard |

Le tre immagini sono fissate alla versione `5.0.0` in `build-images.sh`.

### Unità systemd

`wazuh.service` esegue `fix-perms`, crea il pod e avvia le tre unità dei container. L'heap
dell'indexer è di 2 GB. `fix-perms` disattiva la mappatura in memoria dei file di indice quando
`vm.max_map_count` è inferiore a 262144.

| Timer | Frequenza | Operazione |
| --- | --- | --- |
| `send-findings-export.timer` | ogni minuto | `send-findings --export` |
| `send-findings-email.timer` | ogni 5 minuti | `send-findings --email`: email, Telegram dell'amministratore e dei clienti |
| `provision-retention.timer` | ogni ora | `provision-retention` |
| `repair-detectors.timer` | ogni 5 minuti | `repair-detectors` |

### Volumi

| Volume | Contenuto | Backup |
| --- | --- | --- |
| `wazuh-indexer-data` | indici | tramite uno snapshot |
| `wazuh-snapshots` | repository degli snapshot | sì |
| `wazuh-logs` | log del manager | no |
| `wazuh-etc` | configurazione del manager, chiavi degli agent, gruppi | sì |
| `wazuh-queue` | code del manager | sì, senza il feed delle vulnerabilità `vd` |
| `wazuh-api-configuration` | impostazioni dell'API Wazuh | sì |
| `wazuh-multigroups` | dati dei gruppi di agent | sì |
| `wazuh-data`, `wazuh-dashboard-config`, `wazuh-dashboard-custom` | ricreati dall'immagine | no |

I primi tre possono essere collocati su un disco aggiuntivo al momento dell'installazione.

## Contenuti di rilevamento

Wazuh scarica i propri decoder e le proprie regole dal servizio Wazuh CTI. Coprono i servizi
Linux comuni, non le applicazioni NS8. Il modulo aggiunge i propri, in `imageroot/content/`, e
li carica a ogni configurazione e aggiornamento con `provision-content` e
`provision-detector`.

| Origine | Righe decodificate |
| --- | --- |
| SSH, Dovecot, server API NS8 | accessi ed errori di accesso, con utente e IP di origine |
| Postfix, Rspamd | accessi SMTP, posta rifiutata, consegne, spam |
| Traefik | righe di accesso del proxy NS8 e dei siti nginx e apache dietro di esso: IP, metodo, percorso, stato, user agent |
| CrowdSec | avvisi e ban |
| Samba AD | accessi al dominio, modifiche a gruppi, password, account e criteri |
| SOGo, Roundcube, Nextcloud, WebTop, Matrix, Ejabberd, Mattermost | accessi o errori di accesso |
| NethVoice | accessi SIP, CTI e report falliti |
| Proxmox VE | accessi, errori di accesso e task |
| ns8-uptime | uptime e ora di avvio di ogni server |

Ogni riga del journal viene conservata, anche senza un decoder specifico. Lo stesso vale per
ogni riga di un file di log letto dall'agent, con il percorso del file come programma. Con
`index_unclassified_events`, vengono conservate anche le altre righe che nessun decoder
riconosce.

Tredici regole, dodici attive:

| Regola | Livello |
| --- | --- |
| NS8 authentication failure | basso |
| NS8 mail authentication failure | informativo: soprattutto password spraying da Internet |
| NS8 CrowdSec scenario triggered | informativo: l'indirizzo è già bannato |
| NS8 mail virus found | basso |
| NS8 mail relay denied | basso |
| NS8 domain account locked | medio |
| NS8 domain admin group changed | alto |
| NS8 domain password reset | basso |
| NS8 domain password policy changed | medio |
| NS8 web scan | disattivata: un rilevamento per richiesta. NS8 - Web mostra le scansioni |
| NS8 Proxmox guest destroyed | alto |
| NS8 Proxmox backup failed | medio |
| NS8 login from outside the allowed zones | medio |

### Zone di accesso

`provision-zones` scrive le zone consentite di ogni cliente in un database chiave-valore del
motore. Il decoder `99-login-zone` viene eseguito dopo i decoder di accesso dei servizi
elencati nella tabella della guida per l'amministratore. Per un accesso riuscito da un
indirizzo pubblico, legge il cliente dal gruppo dell'agent e confronta il paese e il
continente GeoIP con le zone. Al di fuori di queste, la regola `70-login-outside-zones` genera
un rilevamento. Un cliente senza zone non viene scritto, e un agent in `default` non ha
cliente.

### Dashboard

`provision-dashboards` carica le dieci dashboard di `imageroot/content/dashboards/` a ogni
configurazione e aggiornamento, e le sovrascrive. Imposta anche `discover:sampleSize` a 10000.

## Invio dei rilevamenti: send-findings

```mermaid
flowchart LR
    I[("findings<br/>in the indexer")] --> S["send-findings"]
    S -- "every minute,<br/>batches of 100" --> X["HTTPS export"]
    S -- "every 5 minutes,<br/>noise removed" --> E["admin email"]
    S --> TA["admin Telegram chat"]
    S -- "zone logins only" --> C["customer email<br/>and Telegram"]
```

Ogni canale mantiene il proprio cursore nello stato del modulo: l'ora dell'ultimo rilevamento
inviato. Un'esecuzione legge i rilevamenti successivi al cursore, li invia, poi sposta il
cursore. Un invio fallito lascia il cursore dov'è, quindi l'esecuzione successiva invia di
nuovo. Un rilevamento può partire due volte, mai zero volte. Un nuovo cursore parte dall'ora
attuale.

Email e Telegram leggono al massimo un giorno indietro (`MAX_CATCH_UP`). I rilevamenti più
vecchi vengono solo contati nel messaggio. L'esportazione non ha limiti.

`wazuh_noise.py` contiene i rilevamenti di routine esclusi dall'email e da Telegram, e il
filtro `Routine findings hidden` di NS8 - Fleet. I rilevamenti delle zone di accesso ignorano
il livello minimo e vengono deduplicati per un giorno per cliente, utente, indirizzo e
servizio, su ogni canale.

Una modifica di file rilevata fino a 13 ore dopo un evento sui pacchetti sullo stesso agent, e
almeno un minuto dopo di esso, viene raggruppata come modifica di file dopo gli aggiornamenti
dei pacchetti.

## Conservazione

`provision-retention` riscrive le index policy di Wazuh per gli stream di eventi e
rilevamenti. Wazuh ha 16 stream. Un indice al giorno produrrebbe migliaia di indici all'anno,
oltre il limite di shard di un singolo nodo. Perciò ogni stream effettua il rollover ogni 30
giorni, oppure ogni dodicesimo della conservazione quando questa supera un anno, e comunque ai
20 GB previsti dalla policy di Wazuh. Un indice viene eliminato quando la sua riga più recente
supera il periodo di conservazione. Una riga resta almeno per il periodo di conservazione, più
circa un altro rollover.

L'indexer riscrive le policy di Wazuh a ogni avvio, perciò il timer esegue lo script ogni ora.
Una policy modificata a mano viene sovrascritta.

## Certificati

`create-module` crea un'autorità di certificazione interna, valida 10 anni. Questa firma i
certificati dell'indexer, della dashboard, dell'amministratore, del connector e di `remoted`,
anch'essi validi 10 anni. `remoted` serve le porte degli agent e contiene il nome host, che gli
agent verificano.

`renew-certs` emette di nuovo un certificato quando manca, o non è firmato dall'autorità
attuale, e quello di `remoted` quando cambia il nome host. `configure-module` riavvia poi il
pod. L'azione `renew-certificates` li emette di nuovo tutti e riavvia il pod.

## LDAP

`setup-ldap` collega l'indexer e l'API Wazuh al proxy LDAP del nodo, e associa i due gruppi ai
rispettivi ruoli. Attende l'API Wazuh fino a circa due minuti. L'evento `user-domain-changed`
lo esegue di nuovo quando cambia la password di bind del dominio.

## Backup e ripristino

Prima del backup, `module-dump-state` salva uno snapshot di eventi, rilevamenti, stati, agent e
dashboard nel volume `wazuh-snapshots`. `module-cleanup-state` viene eseguito dopo. Il backup
contiene `state/secrets`, `state/ca`, `state/certs`, `state/customers.json` e i volumi elencati
sopra. `etc/state-exclude.conf` esclude il feed delle vulnerabilità, circa 7 GB.

`restore-module` ricopia le impostazioni ed esegue `configure-module`, che emette i certificati
necessari e avvia il pod. Poi `restore-snapshot` carica lo snapshot, e il rilevatore, la
conservazione e le dashboard vengono caricati di nuovo. Gli agent mantengono le proprie chiavi
e si ricollegano allo stesso nome host.

`clone-module` copia tutte le impostazioni, compresi conservazione, notifiche e Telegram.

## Aggiornamento

`update-module.d` viene eseguito in ordine:

| Passaggio | Operazione |
| --- | --- |
| `10migrate_rc2` | trasferisce i volumi di un modulo `5.0.0-rc1` alla struttura `5.0.0-rc2`, aggiunge il certificato della dashboard |
| `15migrate_indices` | trasferisce gli indici di `5.0.0-rc2` alla struttura di `5.0.0`, mantenendo i loro documenti |
| `20restart` | riavvia il pod con le nuove immagini |
| `30wait_setup` | attende il setup dell'indexer, e migra di nuovo gli indici se è bloccato |
| `40remove_alerting_outputs` | rimuove i monitor di Alerting delle versioni precedenti, sostituiti da `send-findings` |
| `50provision_content` | ricarica decoder, regole, conservazione e dashboard |

`15migrate_indices` non fa nulla quando gli indici hanno già la struttura `5.0.0`. Il plugin di
setup dell'indexer aggiorna poi da solo il loro mapping. Finché il setup non è `ready`, il
server non registra alcun evento. Per ripararlo a mano:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
runagent -m wazuh1 wait-setup
```

## Azioni

| Azione | Operazione |
| --- | --- |
| `configure-module` | impostazioni, route Traefik, certificati, LDAP, password dell'amministratore, contenuti |
| `get-configuration` | legge le impostazioni, mai i segreti |
| `get-health` | stato dell'indexer e disco, rilevatori fermi, agent, scadenza del certificato |
| `get-enrollment-token` | token valido un giorno e per un massimo di 100 agent |
| `list-agents`, `remove-agent` | agent con cliente, versione e configurazione, revoca |
| `list-customers`, `set-customer`, `remove-customer` | clienti e loro zone |
| `set-agent-customer` | sposta un agent a un altro cliente |
| `list-telegram-chats`, `test-telegram` | trova le chat del bot, invia una prova |
| `renew-certificates` | emette di nuovo i certificati |
| `clone-module`, `restore-module` | clonazione e ripristino |
