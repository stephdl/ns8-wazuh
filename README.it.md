# ns8-wazuh

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Deutsch](README.de.md)

Un server [Wazuh](https://wazuh.com) 5 centrale per
[NethServer 8](https://github.com/NethServer/ns8-core). Gli agent Wazuh sui server gli inviano
i loro log. Il server li decodifica, genera avvisi e conserva tutto, consultabile con la
ricerca, per un anno in modo predefinito. I nuovi avvisi vengono inviati per email, su Telegram
o a un indirizzo HTTPS.

Eseguirlo su un nodo dedicato, esterno ai cluster che sorveglia. Il modulo esegue Wazuh
`5.0.0`. Il piano e i punti aperti sono in [docs/PLAN.md](docs/PLAN.md) (in inglese).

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

L'agent viene eseguito su ogni server sorvegliato. Legge il journal, controlla le modifiche ai
file, elenca i pacchetti e verifica la configurazione. È sempre lui a connettersi al server,
mai il contrario: solo il nodo Wazuh ha bisogno di porte aperte in ingresso.

L'indexer trasforma ogni riga in campi, come utente, IP di origine o URL, e la memorizza come
evento. Quando una regola corrisponde a un evento, memorizza un rilevamento: quello è l'avviso.
La dashboard mostra eventi, rilevamenti e agent. Il modulo aggiunge decoder, regole e dieci
dashboard per le applicazioni NS8: posta, accessi, web, CrowdSec, Samba AD, NethVoice, Proxmox
VE e altro.

Un solo server può sorvegliare più clienti. Ogni agent appartiene a un cliente, e ogni
dashboard ha un selettore Customer (cliente). Un cliente può ricevere un avviso quando uno dei
suoi utenti accede da un paese esterno alle zone consentite.

## Documentazione

- [Guida per l'amministratore](docs/it/admin-guide.md): per l'amministratore NS8. Installazione,
  impostazioni, agent, clienti, notifiche, conservazione, backup, esportazione degli eventi,
  risoluzione dei problemi.
- [Guida utente](docs/it/user-guide.md): per chi legge gli avvisi. Accesso, dashboard,
  rilevamenti, messaggi email e Telegram.
- [Architettura](docs/it/architecture.md): container, porte, contenuti di rilevamento, timer,
  conservazione, certificati, backup e azioni.

## Avvio rapido

Il nodo richiede almeno 6 GB di RAM, 50 GB di disco e l'accesso a Internet.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `wazuh1`. Compilare poi la
pagina Impostazioni, oppure:

```sh
api-cli run module/wazuh1/configure-module --data '{"host": "wazuh.example.org", "lets_encrypt": false, "admin_password": "Change.Me-2026"}'
```

Let's Encrypt richiede per `host` un nome di dominio pubblico valido, che punti al nodo.
Impostare `lets_encrypt` a `true` solo in questo caso. Scegliere il nome host una volta per
tutte: gli agent lo verificano, e non può cambiare finché ci sono agent registrati.

Aprire `https://wazuh.example.org/` e accedere come `admin`. Creare poi un token di
registrazione nella pagina Agent ed eseguire come root, su ogni server Linux, il comando che
viene fornito.

## Limiti noti

- Un'istanza per nodo: le porte degli agent 1514, 1515 e 1517 sono fisse.
- Lo script di installazione copre solo Linux. Gli agent Windows e macOS si installano a mano.
- Wazuh scarica le proprie regole da Internet. Il nodo deve potervi accedere.
- Il modulo non aggiorna mai gli agent. Un amministratore esegue il comando di aggiornamento su
  ciascuno, oppure tramite Ansible.
- Una dashboard modificata nell'interfaccia viene sovrascritta alla configurazione o
  all'aggiornamento successivo. Clonarla prima di modificarla.
- Al 95% di occupazione del disco l'indexer smette di scrivere e i nuovi log vanno persi. La
  pagina Stato avvisa all'80%.

## Test

I test unitari della libreria Python vengono eseguiti in container, con Python 3.11 e 3.13, le
versioni del core NS8. Richiedono solo podman, e la CI esegue lo stesso comando prima di creare
l'immagine.

```sh
tests/unit/run.sh
```

I test Robot Framework in [tests/](tests/) vengono eseguiti su un nodo NS8, in uno di due
scenari:

- `install` installa l'immagine da testare su un nodo pulito.
- `update` installa la release 1.3.4 con Wazuh `5.0.0-rc2` e registra un agent, poi la porta
  all'immagine da testare con `update-module`. Docker Hub ha eliminato i tag rc2, perciò
  [tests/rc2-mirror.sh](tests/rc2-mirror.sh) fornisce queste immagini sul nodo di test.

Entrambi registrano poi un agent sullo stesso nodo e verificano le funzioni principali. Il nodo
richiede l'accesso a Internet. La CI esegue entrambi gli scenari in una macchina virtuale QEMU
dopo ogni creazione dell'immagine. Per eseguire un solo scenario a mano, passare
`-v SCENARIO:update` a Robot.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/wazuh:latest
```

I comandi vengono eseguiti dal leader. Per installare il modulo e l'agent su un altro nodo del
cluster:

```sh
ROBOT_ARGS="-v INSTALL_NODE:2 -v INSTALL_ADDR:<node address>" ./test-module.sh <leader address> <image>
```

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese,
portoghese brasiliano e basco, in `ui/public/i18n/<lang>/translation.json`. Questo README e le
pagine di `docs/` sono tradotti in francese, spagnolo, italiano e tedesco, in
`README.<lang>.md` e `docs/<lang>/`. `docs/PLAN.md` resta in inglese.
