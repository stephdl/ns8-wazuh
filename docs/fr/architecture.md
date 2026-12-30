# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-wazuh. Pour l'utilisation quotidienne du module, consultez le
[guide de l'administrateur](admin-guide.md).

## Réseau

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

Le pod publie le tableau de bord sur `127.0.0.1` avec le port attribué par le core, derrière
Traefik. Il publie les ports 1514, 1515 et 1517 sur toutes les adresses, et `create-module` les
ouvre dans le pare-feu. Ces ports sont fixes : le label d'image `org.nethserver.max-per-node=1`
n'autorise donc qu'une instance par nœud.

C'est toujours l'agent qui se connecte au serveur. Le serveur n'ouvre jamais de connexion vers
un agent.

## Composants

| Conteneur | Image | Rôle |
| --- | --- | --- |
| `wazuh-manager` | `docker.io/wazuh/wazuh-manager` | reçoit les agents, conserve leurs clés et leur inventaire, API Wazuh |
| `wazuh-indexer` | `docker.io/wazuh/wazuh-indexer` | moteur Wazuh : décode les lignes, exécute les règles, stocke les événements et les alertes |
| `wazuh-dashboard` | `docker.io/wazuh/wazuh-dashboard` | interface web, tableaux de bord |

Les trois images sont épinglées à la version `5.0.0` dans `build-images.sh`.

### Unités systemd

`wazuh.service` exécute `fix-perms`, crée le pod et démarre les trois unités des conteneurs. Le
tas (heap) de l'indexeur est de 2 GB. `fix-perms` désactive la projection en mémoire des
fichiers d'index quand `vm.max_map_count` est inférieur à 262144.

| Minuterie | Exécution | Action |
| --- | --- | --- |
| `send-findings-export.timer` | toutes les minutes | `send-findings --export` |
| `send-findings-email.timer` | toutes les 5 minutes | `send-findings --email` : email, Telegram administrateur et clients |
| `provision-retention.timer` | toutes les heures | `provision-retention` |
| `repair-detectors.timer` | toutes les 5 minutes | `repair-detectors` |

### Volumes

| Volume | Contenu | Sauvegarde |
| --- | --- | --- |
| `wazuh-indexer-data` | indices | via un snapshot |
| `wazuh-snapshots` | dépôt des snapshots | oui |
| `wazuh-logs` | journaux du manager | non |
| `wazuh-etc` | configuration du manager, clés des agents, groupes | oui |
| `wazuh-queue` | files d'attente du manager | oui, sans le flux de vulnérabilités `vd` |
| `wazuh-api-configuration` | paramètres de l'API Wazuh | oui |
| `wazuh-multigroups` | données des groupes d'agents | oui |
| `wazuh-data`, `wazuh-dashboard-config`, `wazuh-dashboard-custom` | reconstruits à partir de l'image | non |

Les trois premiers peuvent être placés sur un disque supplémentaire à l'installation.

## Contenu de détection

Wazuh télécharge ses propres décodeurs et règles depuis le service Wazuh CTI. Ils couvrent les
services Linux courants, pas les applications NS8. Le module ajoute les siens, dans
`imageroot/content/`, et les charge à chaque configuration et mise à jour avec
`provision-content` et `provision-detector`.

| Source | Lignes décodées |
| --- | --- |
| SSH, Dovecot, serveur d'API NS8 | connexions et échecs, avec l'utilisateur et l'IP source |
| Postfix, Rspamd | connexions SMTP, courriers rejetés, remises, spam |
| Traefik | lignes d'accès du proxy NS8 et des sites nginx et apache situés derrière lui : IP, méthode, chemin, statut, user agent |
| CrowdSec | alertes et bannissements |
| Samba AD | connexions au domaine, changements de groupes, de mots de passe, de comptes et de stratégie |
| SOGo, Roundcube, Nextcloud, WebTop, Matrix, Ejabberd, Mattermost | connexions ou échecs |
| NethVoice | échecs de connexion SIP, CTI et rapports |
| Proxmox VE | connexions, échecs et tâches |
| ns8-uptime | uptime et heure de démarrage de chaque serveur |

Chaque ligne du journal système est conservée, même sans décodeur détaillé. Il en va de même
pour chaque ligne d'un fichier journal lu par l'agent, avec le chemin du fichier comme
programme. Avec `index_unclassified_events`, les autres lignes qu'aucun décodeur ne connaît sont
aussi conservées.

Treize règles, dont douze actives :

| Règle | Niveau |
| --- | --- |
| NS8 authentication failure | low |
| NS8 mail authentication failure | informational : surtout du password spraying venant d'Internet |
| NS8 CrowdSec scenario triggered | informational : l'adresse est déjà bannie |
| NS8 mail virus found | low |
| NS8 mail relay denied | low |
| NS8 domain account locked | medium |
| NS8 domain admin group changed | high |
| NS8 domain password reset | low |
| NS8 domain password policy changed | medium |
| NS8 web scan | désactivée : une alerte par requête. NS8 - Web affiche les scans |
| NS8 Proxmox guest destroyed | high |
| NS8 Proxmox backup failed | medium |
| NS8 login from outside the allowed zones | medium |

### Zones de connexion

`provision-zones` écrit les zones autorisées de chaque client dans une base clé-valeur du
moteur. Le décodeur `99-login-zone` s'exécute après les décodeurs de connexion des services
listés dans le tableau du guide de l'administrateur. Pour une connexion réussie depuis une
adresse publique, il lit le client à partir du groupe de l'agent et compare le pays et le
continent GeoIP avec les zones. Hors de ces zones, la règle `70-login-outside-zones` déclenche
une alerte. Un client sans zones n'est pas écrit, et un agent dans `default` n'a pas de client.

### Tableaux de bord

`provision-dashboards` charge les dix tableaux de bord de `imageroot/content/dashboards/` à
chaque configuration et mise à jour, et les écrase. Il définit aussi `discover:sampleSize` à
10000.

## Sortie des alertes : send-findings

```mermaid
flowchart LR
    I[("findings<br/>in the indexer")] --> S["send-findings"]
    S -- "every minute,<br/>batches of 100" --> X["HTTPS export"]
    S -- "every 5 minutes,<br/>noise removed" --> E["admin email"]
    S --> TA["admin Telegram chat"]
    S -- "zone logins only" --> C["customer email<br/>and Telegram"]
```

Chaque canal garde son propre curseur dans l'état du module : l'heure de la dernière alerte
envoyée. Une exécution lit les alertes postérieures au curseur, les envoie, puis avance le
curseur. Un envoi en échec laisse le curseur en place. L'exécution suivante envoie donc à
nouveau. Une alerte peut partir deux fois, jamais zéro fois. Un nouveau curseur commence à
l'heure actuelle.

L'email et Telegram remontent au maximum un jour en arrière (`MAX_CATCH_UP`). Les alertes plus
anciennes sont seulement comptées dans le message. L'export n'a pas de limite.

`wazuh_noise.py` contient les alertes de routine exclues de l'email et de Telegram, ainsi que le
filtre `Routine findings hidden` de NS8 - Fleet. Les alertes de zone de connexion ignorent le
niveau minimal et sont dédupliquées pendant un jour par client, utilisateur, adresse et service,
sur chaque canal.

Une modification de fichier détectée jusqu'à 13 heures après un événement de paquet sur le même
agent, et au moins une minute après, est regroupée parmi les modifications de fichiers après des
mises à jour de paquets.

## Conservation

`provision-retention` réécrit les stratégies d'index Wazuh des flux d'événements et d'alertes.
Wazuh a 16 flux. Un index par jour donnerait des milliers d'indices par an, au-delà de la limite
de shards d'un nœud unique. Chaque flux passe donc à un nouvel index tous les 30 jours, ou tous
les douzièmes de la durée de conservation au-delà d'un an, et toujours aux 20 GB de la stratégie
Wazuh. Un index est supprimé quand sa ligne la plus récente dépasse la durée de conservation.
Une ligne reste au moins pendant la durée de conservation, et environ une rotation de plus.

L'indexeur réécrit les stratégies Wazuh à chaque démarrage. La minuterie exécute donc le script
toutes les heures. Une stratégie modifiée à la main est écrasée.

## Certificats

`create-module` crée une autorité de certification interne, valable 10 ans. Elle signe les
certificats de l'indexeur, du tableau de bord, d'administration, du connecteur et `remoted`,
eux aussi valables 10 ans. `remoted` sert les ports des agents et contient le nom d'hôte, que
les agents vérifient.

`renew-certs` émet à nouveau un certificat quand il manque, ou quand il n'est pas signé par
l'autorité actuelle, ainsi que `remoted` quand l'hôte change. `configure-module` redémarre
ensuite le pod. L'action `renew-certificates` les émet tous à nouveau et redémarre le pod.

## LDAP

`setup-ldap` fait pointer l'indexeur et l'API Wazuh vers le proxy LDAP du nœud, et associe les
deux groupes à leurs rôles. Il attend l'API Wazuh jusqu'à environ deux minutes. L'événement
`user-domain-changed` le relance quand le mot de passe de liaison du domaine change.

## Sauvegarde et restauration

Avant la sauvegarde, `module-dump-state` prend un snapshot des événements, des alertes, des
états, des agents et des tableaux de bord dans le volume `wazuh-snapshots`.
`module-cleanup-state` s'exécute ensuite. La sauvegarde contient `state/secrets`, `state/ca`,
`state/certs`, `state/customers.json` et les volumes listés plus haut.
`etc/state-exclude.conf` exclut le flux de vulnérabilités, environ 7 GB.

`restore-module` recopie les paramètres et exécute `configure-module`, qui émet les certificats
qui doivent l'être et démarre le pod. Puis `restore-snapshot` charge le snapshot, et le
détecteur, la conservation et les tableaux de bord sont chargés à nouveau. Les agents
conservent leurs clés et se reconnectent au même nom d'hôte.

`clone-module` copie tous les paramètres, y compris la conservation, les notifications et
Telegram.

## Mise à jour

`update-module.d` exécute dans l'ordre :

| Étape | Action |
| --- | --- |
| `10migrate_rc2` | déplace les volumes d'un module `5.0.0-rc1` vers la structure `5.0.0-rc2`, ajoute le certificat du tableau de bord |
| `15migrate_indices` | déplace les indices de `5.0.0-rc2` vers la structure de `5.0.0`, en conservant leurs documents |
| `20restart` | redémarre le pod avec les nouvelles images |
| `30wait_setup` | attend l'initialisation de l'indexeur, et migre à nouveau les indices quand elle est bloquée |
| `40remove_alerting_outputs` | supprime les moniteurs Alerting des versions antérieures, remplacés par `send-findings` |
| `50provision_content` | recharge les décodeurs, les règles, la conservation et les tableaux de bord |

`15migrate_indices` ne fait rien une fois que les indices ont la structure `5.0.0`. Le plugin
setup de l'indexeur met alors à jour leur mapping de lui-même. Tant que l'initialisation n'est
pas `ready`, le serveur n'enregistre aucun événement. Pour le réparer à la main :

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
runagent -m wazuh1 wait-setup
```

## Actions

| Action | Effet |
| --- | --- |
| `configure-module` | paramètres, route Traefik, certificats, LDAP, mot de passe administrateur, contenu |
| `get-configuration` | lit les paramètres, jamais les secrets |
| `get-health` | état de l'indexeur et disque, détecteurs arrêtés, agents, expiration du certificat |
| `get-enrollment-token` | jeton valable un jour et pour 100 agents au maximum |
| `list-agents`, `remove-agent` | agents avec client, version et état de configuration, révocation |
| `list-customers`, `set-customer`, `remove-customer` | clients et leurs zones |
| `set-agent-customer` | déplace un agent vers un autre client |
| `list-telegram-chats`, `test-telegram` | trouve les chats du bot, envoie un test |
| `renew-certificates` | émet à nouveau les certificats |
| `clone-module`, `restore-module` | copie et restauration |
