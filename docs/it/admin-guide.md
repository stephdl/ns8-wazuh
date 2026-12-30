# Guida per l'amministratore

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · **Italiano** · [Deutsch](../de/admin-guide.md)

Questa guida è per l'amministratore NS8 che gestisce il modulo e installa gli agent. Chi legge
gli avvisi ha la propria [guida utente](user-guide.md). Il funzionamento interno del modulo è
descritto in [architettura](architecture.md).

Gli esempi usano l'istanza `wazuh1`.

## Installazione

Assegnare al modulo un nodo dedicato, esterno ai cluster che sorveglia. Il nodo richiede almeno
6 GB di RAM, 50 GB di disco e l'accesso a Internet: Wazuh scarica le proprie regole e il
proprio feed delle vulnerabilità.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `wazuh1`.

Al momento dell'installazione, i volumi `wazuh-indexer-data`, `wazuh-snapshots` e `wazuh-logs`
possono essere collocati su un disco aggiuntivo. Il volume degli snapshot contiene una copia
degli indici prima di ogni backup, perciò va tenuto accanto ai dati dell'indexer.

Se possibile, impostare `vm.max_map_count=262144` sul nodo. Con il valore predefinito di Rocky
Linux (65530) l'indexer funziona comunque, un po' più lentamente.

Su un nodo può essere eseguita una sola istanza: le porte degli agent 1514, 1515 e 1517 sono
fisse.

## Pagine del modulo

**Stato** mostra lo stato dell'indexer, gli agent, l'uso del disco e la scadenza del
certificato degli agent. Avvisa a partire dall'80% di occupazione del disco.

**Impostazioni** contiene il nome host, Let's Encrypt, la password dell'amministratore, il
dominio utenti, la conservazione, l'esportazione e le notifiche email e Telegram.

**Agent** crea i token di registrazione, elenca gli agent con il loro cliente e la loro
versione, e fornisce il comando di aggiornamento di ciascuno.

**Clienti** imposta le zone di accesso consentite di ogni cliente, e chi ne riceve gli avvisi.

## Impostazioni

Compilare la pagina Impostazioni, oppure eseguire `configure-module`:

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

Leggere le impostazioni con `api-cli run module/wazuh1/get-configuration`.

`configure-module` scrive tutte le impostazioni a ogni chiamata. Un campo omesso torna vuoto o
false. Solo `admin_password`, `export_token`, `telegram_token` e `retention_days` mantengono il
valore salvato quando vengono omessi. Inviare l'oggetto completo, come nell'esempio.

### Campi

- `host`: nome host pubblico della dashboard, con almeno un punto. Gli agent si collegano a
  questo nome. Non deve essere usato da un'altra route di Traefik. Non può cambiare finché ci
  sono agent registrati.
- `lets_encrypt`: certificato Let's Encrypt per la dashboard (true/false). Richiede un nome
  pubblico che punti al nodo.
- `admin_password`: password dell'account locale `admin`. La pagina Impostazioni la richiede la
  prima volta. Ometterla per mantenere quella attuale. Da 12 a 64 caratteri, con una lettera
  maiuscola, una lettera minuscola, una cifra e un simbolo. Sono ammessi solo lettere, cifre e
  `. , _ + : @ % ^ = ~ -`.
- `ldap_domain`: dominio utenti autorizzato ad accedere, OpenLDAP o Samba AD. Vuoto per
  disabilitare.
- `ldap_admin_group`: gruppo di quel dominio con il ruolo di amministratore.
- `ldap_readonly_group`: gruppo facoltativo con accesso in sola lettura.
- `index_unclassified_events`: conserva anche i log che nessun decoder riconosce (true/false).
  È soprattutto rumore: lasciarlo disattivato.
- `retention_days`: giorni di conservazione di eventi e rilevamenti, da 30 a 3650, 365 in modo
  predefinito.
- `notify_enabled`: invia per email i nuovi rilevamenti ogni 5 minuti (true/false). Richiede
  almeno un destinatario e lo smarthost del cluster.
- `notify_recipients`: indirizzi che ricevono l'email.
- `notify_sender`: indirizzo del mittente. Se vuoto, `wazuh@<host>`. Alcuni smarthost lo
  rifiutano. In tal caso, impostare un indirizzo reale.
- `notify_min_level`: livello minimo inviato per email: `low`, `medium` (predefinito), `high` o
  `critical`.
- `telegram_token`: token del bot Telegram, ottenuto da BotFather. Ometterlo per mantenere
  quello salvato, inviare `""` per rimuoverlo.
- `telegram_enabled`: attiva il bot (true/false). Se disattivato, nessuna chat riceve nulla, né
  quella dell'amministratore né quelle dei clienti.
- `telegram_admin_enabled`: invia il riepilogo dei rilevamenti alla chat dell'amministratore
  (true/false). Richiede `telegram_chat_id`.
- `telegram_chat_id`: chat dell'amministratore. Un ID di gruppo come `-1001234567890`, un ID
  utente o un canale pubblico come `@name`.
- `export_url`: indirizzo HTTPS che riceve i nuovi rilevamenti in formato JSON, ogni minuto.
  Vuoto per disabilitare.
- `export_token`: token bearer facoltativo per l'esportazione. Ometterlo per mantenere quello
  salvato, inviare `""` per rimuoverlo.

Il salvataggio delle impostazioni non riavvia nulla, a meno che il certificato degli agent sia
cambiato, per esempio dopo una modifica del nome host, o che un servizio sia fermo.

### Accesso con un dominio utenti

Con un dominio utenti, la dashboard verifica gli accessi tramite il proxy LDAP di NS8:

| Gruppo | Indexer | API Wazuh |
| --- | --- | --- |
| `ldap_admin_group` | `all_access` | `administrator` |
| `ldap_readonly_group` | `readall`, `kibana_user` | `readonly` |

L'account locale `admin` funziona sempre, anche quando il dominio non è disponibile. Quando
cambia la password di bind del dominio, il modulo aggiorna da solo le proprie impostazioni
LDAP.

## Agent

### Token di registrazione

Creare un token nella pagina Agent, oppure con:

```sh
api-cli run module/wazuh1/get-enrollment-token --data '{"max_uses": 1, "group": "acme", "description": "web server"}'
```

- `group` (obbligatorio): il cliente dei server registrati con questo token. Lettere, cifre,
  punti, trattini e trattini bassi, fino a 128. Non `default`. Viene creato se non esiste.
- `max_uses`: quanti agent possono registrarsi con il token, da 1 a 100, 1 in modo predefinito.
- `description`: testo libero per riconoscere il token.

Un token vale un giorno. Contiene l'indirizzo del server e l'autorità di certificazione. Gli
agent registrati restano connessi dopo la sua scadenza.

### Installazione su Linux

Su Debian, Ubuntu, Rocky Linux, AlmaLinux o RHEL (x86_64 o aarch64), eseguire come root:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/main/scripts/install-agent.sh | sudo WAZUH_ENROLLMENT_TOKEN='<token>' bash
```

La pagina Agent fornisce il comando completo. Lo script installa il pacchetto dell'agent,
registra l'agent e lo avvia. Il server deve rispondere sulle porte TCP 1514, 1515 e 1517, e il
suo nome host deve essere risolvibile dall'agent. Lo script controlla solo la porta 1517, e
avvisa quando non risponde.

Il server richiede `curl`. Richiede anche `python3` per leggere il journal e per impostare le
esclusioni di scansione descritte più avanti. Senza, questi passaggi vengono saltati con un
avviso.

Le opzioni vanno dopo `bash -s --`:

- `--token VALUE`, `--token-file FILE`: passa il token come opzione, o lo legge da un file.
- `--name NAME`: nome dell'agent. Predefinito: l'FQDN, altrimenti il nome host. Solo lettere,
  cifre, punti, trattini e trattini bassi.
- `--group GROUP`: cliente del server. Il token ne fornisce già uno.
- `--version VERSION`, `--package-url URL`: installa un altro pacchetto dell'agent.
- `--sha256 HASH`: checksum atteso del pacchetto. La firma di Wazuh viene sempre verificata,
  tranne per un deb indicato con `--package-url`: usare questa opzione in tal caso.
- `--no-start`: configura l'agent senza avviarlo.
- `--force`: registra di nuovo un agent che ha già una chiave, per esempio dopo una revoca.
- `--update`: aggiorna un agent registrato, non serve alcun token. Non con `--force`.
- `--help`: elenca le opzioni.

Un nodo NS8 è un host Linux come un altro. L'agent non è un modulo NS8, perché richiede i
privilegi di root sull'host.

### Cosa configura lo script sull'agent

Su un nodo NS8, l'agent legge il journal tramite `/var/ossec/bin/ns8-journal`. Le semplici
righe di journald non indicano quale modulo le ha scritte: mail1 scrive nei log come dovecot,
postfix e rspamd. ns8-journal aggiunge il nome del modulo, così le dashboard hanno un selettore
Application (applicazione). Viene eseguito ogni 10 secondi e invia fino a 5000 righe per
esecuzione. Conserva la propria posizione in `/var/ossec/var/ns8-journal.cursor`, quindi
nessuna riga va persa. Le righe del sistema host ricevono l'applicazione `system`.

Su ogni host Linux, l'agent esegue `/var/ossec/bin/ns8-uptime` all'avvio e poi ogni ora.
L'inventario di Wazuh non ha l'uptime. NS8 - Fleet mostra l'uptime e l'ultimo avvio di ogni
server.

Lo script riduce anche il rumore di routine:

- Rootcheck salta le immagini dei container su un nodo NS8: i loro layer contengono
  volutamente file scrivibili da tutti. In un container LXC non esamina `/dev`, dove LXC tiene
  i propri file.
- Il controllo di integrità dei file salta `/etc/pki/ca-trust/extracted/pem/directory-hash` su
  ogni host. Un aggiornamento di ca-certificates riscrive tutti i file in quella directory. I
  bundle delle CA restano sorvegliati.
- L'audit log salta gli avvii e gli arresti di routine di un nodo NS8: i timer di backup e
  metriche, dnf-makecache, logrotate, le sessioni di root e pochi altri. Producevano circa 730
  rilevamenti al giorno per nodo. Viene saltato solo un successo di systemd: un'unità fallita,
  sshd, firewalld o qualsiasi altra unità resta inclusa. Salta anche il bouncer di CrowdSec
  quando aggiunge o rimuove un indirizzo bannato, circa 80 rilevamenti al giorno per nodo. Una
  modifica a una regola o a una tabella resta inclusa. Serve un audit log in
  `/var/log/audit/audit.log`. Debian non ne ha uno in modo predefinito.

### Hardening dell'agent

Il server non deve cambiare ciò che un agent esegue. Se qualcuno prende il controllo del
server, non deve ottenere i privilegi di root sugli agent. Lo script disattiva tre funzioni di
Wazuh su ogni agent:

- Configurazione remota: `agent.remote_conf=0` in
  `/var/ossec/etc/local_internal_options.conf`. Un `agent.conf` condiviso dal server potrebbe
  far leggere all'agent qualsiasi file come root e farglielo inviare.
- Risposta attiva: `<active-response><disabled>yes</disabled>`. Il modulo non la usa, CrowdSec
  provvede già ai ban.
- Aggiornamento remoto: `<agent-upgrade><enabled>no</enabled>`. L'agent viene aggiornato solo
  dallo script.

`--update` applica agli agent installati in precedenza tutte le impostazioni di questa sezione
e di quella precedente.

### Windows e macOS

Lo script copre solo Linux. Installare l'agent seguendo la
[documentazione di Wazuh](https://documentation.wazuh.com/current/installation-guide/wazuh-agent/index.html),
poi registrarlo con lo stesso token. L'hardening descritto sopra non viene applicato:
impostarlo a mano. Questi agent non mostrano mai Configurazione obsoleta.

### Aggiornare gli agent

Lo script non aggiunge il repository di Wazuh, quindi gli aggiornamenti di sistema non toccano
l'agent. È voluto: un agent non deve essere più recente del suo server.

La pagina Agent mostra due etichette:

- Obsoleto: l'agent esegue una versione di Wazuh più vecchia di quella del server.
- Configurazione obsoleta: l'agent esegue la versione giusta, ma è stato configurato da uno
  script più vecchio. Una nuova release del modulo può cambiare ciò che lo script configura
  sull'agent, come l'hardening descritto sopra.

Il Comando di aggiornamento di un agent fornisce il comando da eseguire come root su di esso.
Scarica lo script della versione del modulo, o di `main` per una build di sviluppo:

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/<module version>/scripts/install-agent.sh | sudo bash -s -- --update --version 5.0.0
```

`--update` installa `--version`, applica le impostazioni dello script e riavvia l'agent.
Mantiene la chiave e la registrazione. Il pacchetto viene sostituito quando il suo contenuto è
diverso, perché una release candidate e la release finale possono avere lo stesso numero di
versione. Dopo un aggiornamento, l'etichetta Configurazione obsoleta può restare fino a
un'ora.

#### Molti agent: Ansible

Il modulo non esegue mai l'aggiornamento da solo. Con molti agent, eseguire lo stesso comando
da Ansible, o da qualsiasi strumento già in uso. Il playbook
[scripts/ansible/update-agents.yml](../../scripts/ansible/update-agents.yml) aggiorna il 20% degli
agent per volta e si ferma al primo errore. Si connette con un utente che può diventare root.

```ini
[wazuh_agents]
web1.example.com
mail.example.com
```

```sh
ansible-playbook -i inventory.ini scripts/ansible/update-agents.yml \
    -e module_tag=1.2.0 -e wazuh_version=5.0.0
```

`module_tag` è la versione del modulo indicata nella pagina Informazioni. `wazuh_version` è il
valore di `--version` del Comando di aggiornamento. Sono entrambi obbligatori. Quando i clienti
eseguono server diversi, impostarli entrambi per gruppo nell'inventory.

### Revocare un agent

Nella pagina Agent, Revoca elimina l'agent dal server. I suoi eventi passati restano. Il
servizio continua a funzionare sull'host finché non viene rimosso lì. Per riattivarlo,
eseguire di nuovo lo script con un nuovo token e `--force`. Il server rifiuta due agent con lo
stesso nome, quindi revocare prima quello vecchio.

```sh
api-cli run module/wazuh1/list-agents
api-cli run module/wazuh1/remove-agent --data '{"id": "001"}'
```

## Clienti

Spesso un solo server sorveglia più clienti. Un cliente è un gruppo di agent Wazuh. Un agent
appartiene a un solo cliente. Il token lo assegna alla registrazione. Un agent installato a
mano senza `--group` finisce in `default`, che non è un cliente.

Il nome di un cliente contiene lettere, cifre, punti, trattini e trattini bassi, fino a 128.
Maiuscole e minuscole contano: `acme` e `Acme` sono due clienti.

Per spostare un server, usare Cambia cliente nel menu dell'agent. L'agent mantiene il proprio
id. Gli eventi passati mantengono il vecchio cliente. Il cliente di destinazione viene creato
se non esiste.

Un cliente può essere rimosso quando non ha più agent. Le sue zone, i destinatari e la chat
Telegram vengono rimossi con lui.

```sh
api-cli run module/wazuh1/list-customers --data '{}'
api-cli run module/wazuh1/set-agent-customer --data '{"id": "001", "customer": "acme"}'
api-cli run module/wazuh1/remove-customer --data '{"name": "acme"}'
```

### Zone di accesso

Nella pagina Clienti, assegnare a un cliente i paesi o i continenti consentiti. Un accesso
riuscito da un indirizzo pubblico esterno a queste zone genera un rilevamento. I destinatari
del cliente ricevono un'email, e la sua chat Telegram un messaggio, se ne ha una. Lo ricevono
anche i destinatari dell'amministratore e la chat dell'amministratore, qualunque sia il livello
minimo. Ogni utente, indirizzo e servizio viene segnalato una volta al giorno.

```sh
api-cli run module/wazuh1/set-customer --data '{"name": "acme", "zones": ["@EU", "CA"], "recipients": ["soc@acme.example"], "telegram_enabled": true, "telegram_chat_id": "-1001234567890"}'
```

- `name`: il cliente. Deve già esistere: lo crea un token oppure Cambia cliente.
- `zones` (obbligatorio): codici ISO dei paesi come `FR`, oppure continenti con `@`: `@AF`,
  `@AN`, `@AS`, `@EU`, `@NA`, `@OC`, `@SA`. `NA` da solo è la Namibia, `@NA` è il Nord America.
  Vuoto per smettere di sorvegliare.
- `recipients` (obbligatorio): indirizzi del cliente, oltre a quelli dell'amministratore. Può
  essere vuoto.
- `telegram_enabled`, `telegram_chat_id`: la chat Telegram del cliente. Riceve messaggi solo
  mentre il bot del modulo è attivo.

Un cliente senza zone non è sorvegliato, e nemmeno un agent in `default`. Gli accessi da LAN e
VPN non hanno un paese e non vengono controllati.

| Servizio | Utente nell'avviso | Richiede |
| --- | --- | --- |
| Dovecot, SMTP, SSH, NS8 admin, Proxmox, SOGo | nome di accesso | nulla |
| Roundcube | email | la sua opzione `log_logins`, attiva a partire da NethServer/ns8-roundcubemail#143 |
| Nextcloud | email | un livello di log pari a 1 (info) o inferiore |
| WebTop | nome di accesso | WebTop 5.27.5 o successivo, che scrive una riga di log `webtop-auth` |

## Notifiche

Un timer invia i nuovi rilevamenti: ogni minuto all'indirizzo di esportazione, ogni 5 minuti
per email e Telegram. Mantiene un cursore per canale, così nulla va perso quando il pod si
ferma o l'endpoint non è raggiungibile. Un rilevamento può essere inviato due volte, mai zero
volte.

Email e Telegram recuperano al massimo un giorno. Dopo un'interruzione più lunga, i
rilevamenti più vecchi vengono contati ma non inviati. L'esportazione non ha limiti. Un nuovo
canale parte dal momento in cui viene attivato: i rilevamenti passati non vengono inviati.

### Email

L'email passa dallo smarthost del cluster. La guida utente mostra cosa contiene. Gli eventi
NS8 di routine ne restano esclusi, ma restano nell'esportazione:

- i servizi che si fermano o scompaiono senza errori, e gli avvii riusciti,
- i ban di CrowdSec e le sue modifiche alle regole del firewall,
- le vulnerabilità,
- le modifiche di Proxmox a `/etc/pve`, la riga sudo di anacron e le firme antispam di ClamAV.

Un servizio che non riesce ad avviarsi viene segnalato per email quando `notify_min_level` è
`low` o `medium`. Viene segnalato per email anche l'arresto di firewalld, ssh, auditd, chrony,
wazuh-agent o del servizio CrowdSec.

### Telegram

Un solo bot invia tutti i messaggi Telegram dell'istanza. La chat dell'amministratore riceve lo
stesso riepilogo dell'email, con lo stesso livello minimo. Ogni chat cliente riceve solo i
propri accessi da fuori delle zone consentite.

Per configurarlo:

1. Creare un bot con [@BotFather](https://t.me/BotFather) e copiarne il token.
2. Aggiungere il bot al gruppo o al canale dell'amministratore. In un canale, renderlo
   amministratore. Per una chat privata, inviargli un messaggio.
3. In Impostazioni, incollare il token e attivare il bot.
4. Fare clic su Trova chat. Elenca le chat a cui il bot si è unito o da cui ha ricevuto un
   messaggio nell'ultimo giorno. Sceglierne una, o digitarne l'ID a mano.
5. Inviare un messaggio di prova, poi salvare.

Per un cliente, aggiungere il bot alla sua chat, poi scegliere la chat nella pagina Clienti e
attivare i suoi avvisi Telegram.

Ogni chat mantiene il proprio cursore: una chat non raggiungibile ritenta da sola, e non ne fa
mai inviare due volte un'altra. Una chat cliente che rifiuta il bot in modo definitivo viene
saltata.

Trova chat si limita a leggere gli aggiornamenti del bot. Non li conferma, quindi un bot
condiviso con un'altra applicazione continua a funzionare. Non riesce se un webhook li legge
già. In tal caso, digitare l'ID della chat a mano.

La rimozione del token disattiva il bot e cancella tutti gli ID di chat.

```sh
api-cli run module/wazuh1/list-telegram-chats --data '{}'
api-cli run module/wazuh1/test-telegram --data '{"chat_id": "-1001234567890"}'
```

### Esportazione HTTPS

L'esportazione invia a `export_url` blocchi di al massimo 100 rilevamenti, con `export_token`
come token bearer:

```json
{"source": "ns8-wazuh", "host": "wazuh.example.org", "findings": [{"_id": "...", "_index": "...", "_source": {}}]}
```

## Audit di Samba

Il modulo samba non registra gli accessi in modo predefinito. Per popolare NS8 - Directory,
attivare l'audit una sola volta sul nodo samba. Sostituire `samba1` con la propria istanza:

```sh
runagent -m samba1 podman exec samba-dc sh -c 'echo "log level = 0 auth_json_audit:3 dsdb_json_audit:5 dsdb_password_json_audit:5 dsdb_group_json_audit:5" >> /etc/samba/include.conf'
runagent -m samba1 systemctl --user restart samba-dc
```

`include.conf` sopravvive agli aggiornamenti di samba. Il nodo richiede un agent Wazuh.

Per disattivarlo:

```sh
runagent -m samba1 podman exec samba-dc sed -i '/auth_json_audit/d' /etc/samba/include.conf
runagent -m samba1 systemctl --user restart samba-dc
```

## Aggiungere rilevamenti propri

Il modulo carica i propri decoder, regole e dashboard da `imageroot/content/` a ogni
configurazione e aggiornamento. L'elenco si trova in
[architettura](architecture.md#contenuti-di-rilevamento).

- Per un log che raggiunge il server: aggiungere un decoder, poi una regola, in
  `imageroot/content/`.
- Per un log che l'agent non legge: aggiungere un blocco `<localfile>` in
  `/var/ossec/etc/ossec.conf` sull'agent, poi riavviarlo.
- Per un file da sorvegliare: aggiungerlo al blocco `<syscheck>` dell'agent.

## Conservazione e disco

Eventi e rilevamenti sono conservati per 365 giorni in modo predefinito. Il valore si cambia in
Impostazioni > Conservazione dei log, da 30 a 3650 giorni. Un log può restare fino a circa un
mese in più, oppure un dodicesimo della conservazione quando questa supera un anno. I dettagli
sono in [architettura](architecture.md#conservazione).

Pianificare prima il disco. Calcolare circa 20 MB al giorno per nodo NS8, di più per un server
di posta o web molto attivo. Per 365 giorni, prevedere circa 8 GB per nodo, più il 20% libero.
Verificare il ritmo reale dopo qualche giorno, dalla dimensione degli indici
`wazuh-events-v5-*`.

La pagina Stato avvisa all'80% di occupazione del disco. Al 95% l'indexer smette di scrivere e
i nuovi log vanno persi.

## Esportare gli eventi

Una tabella di una dashboard mostra al massimo 10000 righe, quindi non può mostrare una
settimana intensa. `export-events` scorre tutte le righe corrispondenti, pagina per pagina.
Eseguirlo sul nodo del modulo:

```sh
runagent -m wazuh1 export-events --from now-7d --module mail1 --gzip > mail1.tsv.gz
```

- `--from` (obbligatorio), `--to` (predefinito `now`): una data ISO come
  `2026-12-01T00:00:00Z`, oppure `now-1h`, `now-7d`.
- `--agent`, `--module`, `--program`: nome dell'agent, modulo NS8 come `mail1`, programma come
  `postfix/smtp`. Ripetere un'opzione per selezionare uno qualsiasi dei suoi valori.
- `--contains`: parole che la riga di log deve contenere, in questo ordine, senza distinzione
  tra maiuscole e minuscole.
- `--all-events`: tutti gli eventi, non solo il journal di NS8.
- `--format`: `tsv` (predefinito) o `ndjson`. TSV contiene ora, agent, modulo, programma e riga
  di log. Tabulazioni, interruzioni di riga e barre rovesciate all'interno di un campo sono
  scritte come `\t`, `\n`, `\r` e `\\`. NDJSON contiene tutti i campi.
- `--gzip`: comprime l'output.
- `--count`: stampa solo il numero di righe. Eseguirlo per primo: un server attivo produce
  milioni di righe alla settimana.

Esempi:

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

L'esportazione si limita a leggere. L'avanzamento viene scritto su stderr. Ogni esportazione
lascia nel journal una riga con i filtri usati e il numero di righe, con il tag
`export-events`. Le righe esportate contengono nomi utente, indirizzi e indirizzi email: tenere
il file riservato.

## Nome host e certificati

Scegliere il nome host una volta per tutte. Gli agent lo verificano nel certificato del server.
`configure-module` rifiuta un nuovo nome finché ci sono agent registrati.

Il modulo crea un'autorità di certificazione interna. Questa firma i certificati dell'indexer e
delle porte degli agent. Tutti valgono 10 anni. Gli agent fissano l'autorità al momento della
registrazione: una nuova autorità implica che ogni agent si registri di nuovo. Conservare il
backup: contiene la chiave.

Il modulo emette di nuovo un certificato da solo quando cambia il nome host, dopo un
ripristino, o quando ne manca uno. Per emetterli di nuovo tutti a mano, mantenendo l'autorità e
riavviando il pod:

```sh
api-cli run module/wazuh1/renew-certificates --data '{}'
```

Let's Encrypt copre solo la dashboard.

## Aggiornamento da 5.0.0-rc2

La release 1.3.4 e quelle immediatamente precedenti eseguono Wazuh `5.0.0-rc2`. La release
successiva esegue la versione finale `5.0.0`. L'aggiornamento trasferisce i dati del server
alla nuova struttura. Non è testato a partire da `5.0.0-rc1`: installare invece un nuovo
server.

1. Fare uno snapshot della macchina virtuale, oppure eseguire un backup. Dopo l'aggiornamento
   non si può tornare indietro.
2. Aggiornare il modulo dal Software center. Richiede circa 5 minuti. I log ricevuti mentre il
   server si riavvia e carica le regole, da 2 a 4 minuti, vanno persi. I vecchi eventi, i
   rilevamenti e l'inventario restano.
3. Dopo circa 10 minuti, aprire la pagina Stato. Non deve mostrare alcun messaggio
   sull'indexer. In caso contrario, seguire [Risoluzione dei problemi](#risoluzione-dei-problemi).
4. Aggiornare ogni agent che mostra Configurazione obsoleta, con il suo
   [Comando di aggiornamento](#aggiornare-gli-agent). Un agent che esegue ancora rc2 continua a
   inviare i suoi log, quindi questo passaggio può attendere.
5. Installare il pacchetto `5.0.0` sopra quello vecchio sugli agent Windows e macOS. La pagina
   Agent non li segnala mai.
6. Eseguire un nuovo backup. Un backup fatto con `5.0.0-rc2` richiede le immagini di quella
   versione, e Docker Hub non le offre più.

L'aggiornamento di un modulo fermo non trasferisce i dati. Avviare il modulo, poi eseguire i
comandi di [Risoluzione dei problemi](#risoluzione-dei-problemi).

## Backup, ripristino e clonazione

Il backup di NS8 copre il modulo: uno snapshot di eventi, rilevamenti e dashboard, oltre a
impostazioni, clienti, segreti, autorità di certificazione e chiavi degli agent. Il feed delle
vulnerabilità, circa 7 GB, viene scaricato di nuovo.

Un ripristino su un altro nodo restituisce lo stesso server, con le sue impostazioni. Far
puntare il nome DNS al nuovo nodo: gli agent si ricollegano senza un nuovo token. Anche una
clonazione copia le impostazioni.

Un ripristino, una clonazione e uno spostamento disattivano Let's Encrypt, perché il DNS
potrebbe puntare ancora al vecchio nodo. Riattivarlo nelle Impostazioni quando il nome host
punta a quello nuovo.

## Disinstallazione

```sh
remove-module --no-preserve wazuh1
```

Gli agent continuano a funzionare sui server. Rimuoverli lì.

## Risoluzione dei problemi

`get-health` restituisce ciò che mostra la pagina Stato: lo stato dell'indexer, il setup e
l'uso del disco, i rilevatori fermi, il numero di agent, attivi e disconnessi, e la scadenza
del certificato degli agent.

```sh
api-cli run module/wazuh1/get-health
```

La pagina Stato dice che l'indexer non è pronto: il server non registra i nuovi eventi.
`setup` è `failed`, oppure `content_error` indica perché le regole di rilevamento vengono
rifiutate. `running` è normale per alcuni minuti dopo un avvio. Dopo 15 minuti, o quando è
`failed`, riparare l'indexer. Si riavvia, e i suoi documenti restano:

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
```

La pagina Stato dice che un rilevatore è fermo: non genera avvisi. Wazuh ha perso l'alias
dell'indice che contiene le sue query, cosa che accade durante un aggiornamento da
`5.0.0-rc2`. Il modulo lo cerca ogni 5 minuti e lo ripara. Se l'avviso resta più di 15 minuti,
leggerne il motivo:

```sh
journalctl -t repair-detectors
```

Si può anche riparare a mano. Trovare l'indice, con il nome del rilevatore al posto di
`wazuh-ioc`:

```sh
q() { runagent -m wazuh1 podman exec wazuh-indexer curl -sk --cert /usr/share/wazuh-indexer/config/certs/admin.pem --key /usr/share/wazuh-indexer/config/certs/admin-key.pem -X "$1" "https://localhost:9200/$2"; }
q GET '_cat/aliases/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=alias,index'
q GET '_cat/indices/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=index&expand_wildcards=all'
```

Il primo comando non deve mostrare nulla. Eliminare poi ogni indice elencato dal secondo, con
il suo nome esatto. Contengono le query del rilevatore, non i log né gli avvisi:

```sh
q DELETE '.opensearch-sap-wazuh-ioc-detectors-queries-optimized-<id>-000001'
```

Wazuh li ricrea con l'alias entro un minuto o due, e l'avviso scompare.

Un agent resta disconnesso: verificare dall'agent che il nome host sia risolvibile e che le
porte TCP 1514, 1515 e 1517 rispondano. Leggere poi `/var/ossec/logs/ossec.log` sull'agent.

Non arriva nessuna email: controllare lo smarthost del cluster, poi provare un `notify_sender`
reale. Alcuni smarthost rifiutano `wazuh@<host>`.

Trova chat non riesce: un webhook legge gli aggiornamenti del bot. Digitare l'ID della chat a
mano.

Le dashboard sono vuote dopo un'installazione: l'indexer richiede alcuni minuti per avviarsi, e
Wazuh scarica le proprie regole da Internet. Controllare `get-health`.
