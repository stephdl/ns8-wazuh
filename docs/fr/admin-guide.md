# Guide de l'administrateur

[English](../admin-guide.md) · **Français** · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Ce guide s'adresse à l'administrateur NS8 qui exploite le module et installe les agents. La
personne qui lit les alertes a son propre [guide de l'utilisateur](user-guide.md). Le
fonctionnement interne du module est décrit dans [architecture](architecture.md).

Les exemples utilisent l'instance `wazuh1`.

## Installation

Donnez au module son propre nœud, en dehors des clusters qu'il surveille. Le nœud a besoin d'au
moins 6 GB de RAM, 50 GB de disque et d'un accès à Internet : Wazuh télécharge ses règles et son
flux de vulnérabilités.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

La commande renvoie le nom de l'instance, par exemple `wazuh1`.

À l'installation, les volumes `wazuh-indexer-data`, `wazuh-snapshots` et `wazuh-logs` peuvent
être placés sur un disque supplémentaire. Le volume des snapshots contient une copie des indices
avant chaque sauvegarde. Gardez-le donc à côté des données de l'indexeur.

Définissez `vm.max_map_count=262144` sur le nœud si vous le pouvez. Avec la valeur par défaut de
Rocky Linux (65530), l'indexeur fonctionne quand même, un peu plus lentement.

Une seule instance peut s'exécuter sur un nœud : les ports des agents 1514, 1515 et 1517 sont
fixes.

## Pages du module

**État** affiche l'état de l'indexeur, les agents, l'utilisation du disque et l'expiration du
certificat pour les agents. La page avertit à partir de 80% de disque.

**Paramètres** contient le nom d'hôte, Let's Encrypt, le mot de passe administrateur, le domaine
utilisateur, la conservation, l'export et les notifications par email et Telegram.

**Agents** crée les jetons d'enrôlement, liste les agents avec leur client et leur version, et
donne la commande de mise à jour de chacun.

**Clients** définit les zones de connexion autorisées de chaque client, et qui reçoit ses
alertes.

## Paramètres

Remplissez la page Paramètres, ou exécutez `configure-module` :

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

Lisez les paramètres avec `api-cli run module/wazuh1/get-configuration`.

`configure-module` écrit tous les paramètres à chaque appel. Un champ omis redevient vide ou
false. Seuls `admin_password`, `export_token`, `telegram_token` et `retention_days` conservent
leur valeur enregistrée quand ils sont omis. Envoyez l'objet entier, comme le fait l'exemple.

### Champs

- `host` : nom d'hôte public du tableau de bord, avec au moins un point. Les agents s'y
  connectent. Il ne doit pas être utilisé par une autre route de Traefik. Il ne peut pas changer
  tant que des agents sont enrôlés.
- `lets_encrypt` : certificat Let's Encrypt pour le tableau de bord (true/false). Nécessite un
  nom public qui pointe vers le nœud.
- `admin_password` : mot de passe du compte local `admin`. La page Paramètres le demande la
  première fois. Omettez-le pour conserver le mot de passe actuel. De 12 à 64 caractères, avec
  une majuscule, une minuscule, un chiffre et un symbole. Seuls les lettres, les chiffres et
  `. , _ + : @ % ^ = ~ -` sont autorisés.
- `ldap_domain` : domaine utilisateur autorisé à se connecter, OpenLDAP ou Samba AD. Vide pour
  désactiver.
- `ldap_admin_group` : groupe de ce domaine qui a le rôle d'administrateur.
- `ldap_readonly_group` : groupe facultatif avec un accès en lecture seule.
- `index_unclassified_events` : conserver aussi les journaux qu'aucun décodeur ne connaît
  (true/false). C'est surtout du bruit. Laissez l'option désactivée.
- `retention_days` : nombre de jours de conservation des événements et des alertes, de 30 à
  3650, 365 par défaut.
- `notify_enabled` : envoyer par email les nouvelles alertes toutes les 5 minutes (true/false).
  Nécessite au moins un destinataire et le smarthost du cluster.
- `notify_recipients` : adresses qui reçoivent l'email.
- `notify_sender` : adresse de l'expéditeur. Vide signifie `wazuh@<host>`. Certains smarthosts
  la refusent. Indiquez alors une vraie adresse.
- `notify_min_level` : niveau le plus bas envoyé par email : `low`, `medium` (par défaut),
  `high` ou `critical`.
- `telegram_token` : jeton du bot Telegram, fourni par BotFather. Omettez-le pour conserver le
  jeton enregistré. Envoyez `""` pour le supprimer.
- `telegram_enabled` : activer le bot (true/false). Quand il est désactivé, aucun chat ne reçoit
  quoi que ce soit, ni celui de l'administrateur ni ceux des clients.
- `telegram_admin_enabled` : envoyer le résumé des alertes au chat administrateur (true/false).
  Nécessite `telegram_chat_id`.
- `telegram_chat_id` : chat administrateur. Un ID de groupe comme `-1001234567890`, un ID
  d'utilisateur ou un canal public comme `@name`.
- `export_url` : adresse HTTPS qui reçoit les nouvelles alertes en JSON, toutes les minutes.
  Vide pour désactiver.
- `export_token` : jeton bearer facultatif pour l'export. Omettez-le pour conserver le jeton
  enregistré. Envoyez `""` pour le supprimer.

L'enregistrement des paramètres ne redémarre rien, sauf si le certificat pour les agents a
changé, par exemple après un changement de nom d'hôte, ou si un service est arrêté.

### Se connecter avec un domaine utilisateur

Avec un domaine utilisateur, le tableau de bord vérifie les connexions via le proxy LDAP de
NS8 :

| Groupe | Indexeur | API Wazuh |
| --- | --- | --- |
| `ldap_admin_group` | `all_access` | `administrator` |
| `ldap_readonly_group` | `readall`, `kibana_user` | `readonly` |

Le compte local `admin` fonctionne toujours, même quand le domaine est indisponible. Quand le
mot de passe de liaison du domaine change, le module met à jour ses paramètres LDAP de
lui-même.

## Agents

### Jetons d'enrôlement

Créez un jeton sur la page Agents, ou avec :

```sh
api-cli run module/wazuh1/get-enrollment-token --data '{"max_uses": 1, "group": "acme", "description": "web server"}'
```

- `group` (obligatoire) : le client des serveurs enrôlés avec ce jeton. Lettres, chiffres,
  points, tirets et tirets bas, jusqu'à 128. La valeur `default` n'est pas acceptée. Le client
  est créé s'il n'existe pas.
- `max_uses` : nombre d'agents qui peuvent s'enrôler avec ce jeton, de 1 à 100, 1 par défaut.
- `description` : texte libre pour reconnaître le jeton.

Un jeton est valable un jour. Il contient l'adresse du serveur et l'autorité de certification.
Les agents enrôlés restent connectés après son expiration.

### Installation sur Linux

Sur Debian, Ubuntu, Rocky Linux, AlmaLinux ou RHEL (x86_64 ou aarch64), exécutez en tant que
root :

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/main/scripts/install-agent.sh | sudo WAZUH_ENROLLMENT_TOKEN='<token>' bash
```

La page Agents donne la commande complète. Le script installe le paquet de l'agent, enrôle
l'agent et le démarre. Le serveur doit répondre sur les ports TCP 1514, 1515 et 1517, et son nom
d'hôte doit être résolu depuis l'agent. Le script vérifie uniquement le port 1517, et avertit
quand il ne répond pas.

Le serveur à surveiller a besoin de `curl`. Il a aussi besoin de `python3` pour lire le journal
et pour définir les exclusions de scan ci-dessous. Sans lui, ces étapes sont ignorées avec un
avertissement.

Les options se placent après `bash -s --` :

- `--token VALUE`, `--token-file FILE` : passer le jeton en option, ou le lire dans un fichier.
- `--name NAME` : nom de l'agent. Par défaut : le FQDN, sinon le nom d'hôte. Lettres, chiffres,
  points, tirets et tirets bas uniquement.
- `--group GROUP` : client du serveur. Le jeton en donne déjà un.
- `--version VERSION`, `--package-url URL` : installer un autre paquet de l'agent.
- `--sha256 HASH` : somme de contrôle attendue du paquet. La signature de Wazuh est toujours
  vérifiée, sauf pour un deb fourni avec `--package-url` : utilisez cette option dans ce cas.
- `--no-start` : configurer l'agent sans le démarrer.
- `--force` : enrôler à nouveau un agent qui a une clé, par exemple après une révocation.
- `--update` : mettre à jour un agent enrôlé, aucun jeton nécessaire. Incompatible avec
  `--force`.
- `--help` : lister les options.

Un nœud NS8 est un hôte Linux comme un autre. L'agent n'est pas un module NS8, car il a besoin
des droits root sur l'hôte.

### Ce que le script règle sur l'agent

Sur un nœud NS8, l'agent lit le journal via `/var/ossec/bin/ns8-journal`. Les lignes journald
brutes n'indiquent pas quel module les a écrites : mail1 journalise en tant que dovecot, postfix
et rspamd. ns8-journal ajoute le nom du module, ce qui permet aux tableaux de bord d'avoir un
sélecteur Application. Il s'exécute toutes les 10 secondes et envoie jusqu'à 5000 lignes par
exécution. Il garde sa position dans `/var/ossec/var/ns8-journal.cursor`. Aucune ligne n'est
donc perdue. Les lignes du système hôte reçoivent l'application `system`.

Sur chaque hôte Linux, l'agent exécute `/var/ossec/bin/ns8-uptime` au démarrage puis toutes les
heures. L'inventaire Wazuh n'a pas d'uptime. NS8 - Fleet affiche l'uptime et le dernier
démarrage de chaque serveur.

Le script réduit aussi le bruit de routine :

- Rootcheck ignore les images de conteneurs sur un nœud NS8 : leurs couches contiennent
  volontairement des fichiers modifiables par tous. Dans un conteneur LXC, il ne scanne pas
  `/dev`, où LXC garde ses propres fichiers.
- Le contrôle d'intégrité des fichiers ignore `/etc/pki/ca-trust/extracted/pem/directory-hash`
  sur chaque hôte. Une mise à jour de ca-certificates y réécrit tous les fichiers. Les fichiers
  regroupant les certificats des autorités restent surveillés.
- Le journal d'audit ignore les démarrages et arrêts de routine d'un nœud NS8 : les minuteries
  de sauvegarde et de métriques, dnf-makecache, logrotate, les sessions root et quelques autres.
  Ils produisaient environ 730 alertes par jour et par nœud. Seul un succès signalé par systemd
  est ignoré : une unité en échec, sshd, firewalld ou toute autre unité restent pris en compte.
  Il ignore aussi le bouncer CrowdSec quand celui-ci ajoute ou retire une adresse bannie,
  environ 80 alertes par jour et par nœud. La modification d'une règle ou d'une table reste
  prise en compte. Cela nécessite un journal d'audit dans `/var/log/audit/audit.log`. Debian
  n'en a pas par défaut.

### Durcissement de l'agent

Le serveur ne doit pas pouvoir changer ce qu'exécute un agent. Si quelqu'un prend le contrôle du
serveur, il ne doit pas obtenir les droits root sur les agents. Le script désactive trois
fonctionnalités de Wazuh sur chaque agent :

- Configuration à distance : `agent.remote_conf=0` dans
  `/var/ossec/etc/local_internal_options.conf`. Un `agent.conf` partagé par le serveur pourrait
  faire lire à l'agent n'importe quel fichier en tant que root et le lui faire envoyer.
- Réponse active : `<active-response><disabled>yes</disabled>`. Le module ne l'utilise pas,
  car CrowdSec bannit déjà.
- Mise à niveau à distance : `<agent-upgrade><enabled>no</enabled>`. L'agent est mis à jour
  uniquement par le script.

`--update` applique tous les réglages de cette section et de la précédente aux agents installés
auparavant.

### Windows et macOS

Le script ne couvre que Linux. Installez l'agent en suivant la
[documentation de Wazuh](https://documentation.wazuh.com/current/installation-guide/wazuh-agent/index.html),
puis enrôlez-le avec le même jeton. Le durcissement ci-dessus n'est pas appliqué : réglez-le à
la main. Ces agents n'affichent jamais Configuration obsolète.

### Mettre à jour les agents

Le script n'ajoute pas le dépôt Wazuh. Les mises à jour du système ne touchent donc pas à
l'agent. C'est volontaire : un agent ne doit pas être plus récent que son serveur.

La page Agents affiche deux étiquettes :

- Obsolète : l'agent exécute une version de Wazuh plus ancienne que celle du serveur.
- Configuration obsolète : l'agent exécute la bonne version, mais un script plus ancien l'a
  configuré. Une nouvelle version du module peut changer ce que le script règle sur l'agent,
  comme le durcissement ci-dessus.

L'action Commande de mise à jour d'un agent donne la commande à exécuter en tant que root sur
celui-ci. Elle télécharge le script de la version du module, ou de `main` sur une version de
développement :

```sh
curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/<module version>/scripts/install-agent.sh | sudo bash -s -- --update --version 5.0.0
```

`--update` installe `--version`, applique les réglages du script et redémarre l'agent. Il
conserve la clé et l'enrôlement. Le paquet est remplacé quand son contenu diffère, car une
version candidate et la version finale peuvent avoir le même numéro de version. Après une mise à
jour, l'étiquette Configuration obsolète peut rester jusqu'à une heure.

#### Nombreux agents : Ansible

Le module ne lance jamais la mise à jour lui-même. Avec de nombreux agents, exécutez la même
commande depuis Ansible, ou tout outil que vous utilisez déjà. Le playbook
[scripts/ansible/update-agents.yml](../../scripts/ansible/update-agents.yml) met à jour 20% des
agents à la fois et s'arrête au premier échec. Il se connecte avec un utilisateur qui peut
devenir root.

```ini
[wazuh_agents]
web1.example.com
mail.example.com
```

```sh
ansible-playbook -i inventory.ini scripts/ansible/update-agents.yml \
    -e module_tag=1.2.0 -e wazuh_version=5.0.0
```

`module_tag` est la version du module indiquée sur la page À propos. `wazuh_version` est la
valeur de `--version` dans la commande de mise à jour. Les deux sont obligatoires. Quand les
clients utilisent des serveurs différents, définissez les deux par groupe dans l'inventaire.

### Révoquer un agent

Sur la page Agents, Révoquer supprime l'agent du serveur. Ses événements passés restent. Le
service continue de s'exécuter sur l'hôte tant que vous ne l'y supprimez pas. Pour faire revenir
l'agent, exécutez à nouveau le script avec un nouveau jeton et `--force`. Le serveur refuse deux
agents portant le même nom. Révoquez donc d'abord l'ancien.

```sh
api-cli run module/wazuh1/list-agents
api-cli run module/wazuh1/remove-agent --data '{"id": "001"}'
```

## Clients

Un serveur surveille souvent plusieurs clients. Un client est un groupe d'agents Wazuh. Un agent
appartient à un seul client. Le jeton l'attribue à l'enrôlement. Un agent installé à la main
sans `--group` va dans `default`, qui n'est pas un client.

Un nom de client contient des lettres, des chiffres, des points, des tirets et des tirets bas,
jusqu'à 128. La casse compte : `acme` et `Acme` sont deux clients.

Pour déplacer un serveur, utilisez Changer de client dans le menu de l'agent. L'agent conserve
son id. Les événements passés gardent l'ancien client. Le client de destination est créé s'il
n'existe pas.

Un client peut être supprimé dès qu'il n'a plus d'agents. Ses zones, ses destinataires et son
chat Telegram sont supprimés avec lui.

```sh
api-cli run module/wazuh1/list-customers --data '{}'
api-cli run module/wazuh1/set-agent-customer --data '{"id": "001", "customer": "acme"}'
api-cli run module/wazuh1/remove-customer --data '{"name": "acme"}'
```

### Zones de connexion

Sur la page Clients, attribuez à un client ses pays ou continents autorisés. Une connexion
réussie depuis une adresse publique située hors de ces zones déclenche une alerte. Les
destinataires du client reçoivent un email, et son chat Telegram un message s'il en a un. Les
destinataires administrateurs et le chat administrateur la reçoivent aussi, quel que soit le
niveau minimal. Chaque utilisateur, adresse et service est signalé une fois par jour.

```sh
api-cli run module/wazuh1/set-customer --data '{"name": "acme", "zones": ["@EU", "CA"], "recipients": ["soc@acme.example"], "telegram_enabled": true, "telegram_chat_id": "-1001234567890"}'
```

- `name` : le client. Il doit déjà exister : un jeton ou Changer de client le crée.
- `zones` (obligatoire) : codes pays ISO comme `FR`, ou continents avec `@` : `@AF`, `@AN`,
  `@AS`, `@EU`, `@NA`, `@OC`, `@SA`. `NA` seul désigne la Namibie et `@NA` l'Amérique du Nord.
  Vide pour arrêter la surveillance.
- `recipients` (obligatoire) : adresses du client, en plus de celles des administrateurs. Peut
  être vide.
- `telegram_enabled`, `telegram_chat_id` : le chat Telegram du client. Il ne reçoit des messages
  que lorsque le bot du module est activé.

Un client sans zones n'est pas surveillé, pas plus qu'un agent dans `default`. Les connexions
depuis un LAN ou un VPN n'ont pas de pays et ne sont pas vérifiées.

| Service | Utilisateur dans l'alerte | Prérequis |
| --- | --- | --- |
| Dovecot, SMTP, SSH, administration NS8, Proxmox, SOGo | identifiant de connexion | aucun |
| Roundcube | email | son option `log_logins`, activée depuis NethServer/ns8-roundcubemail#143 |
| Nextcloud | email | un niveau de journalisation de 1 (info) ou inférieur |
| WebTop | identifiant de connexion | WebTop 5.27.5 ou ultérieur, qui écrit une ligne de journal `webtop-auth` |

## Notifications

Une minuterie envoie les nouvelles alertes : toutes les minutes à l'adresse d'export, toutes les
5 minutes par email et Telegram. Elle garde un curseur par canal. Rien n'est donc perdu quand le
pod s'arrête ou que le destinataire est indisponible. Une alerte peut être envoyée deux fois,
jamais zéro fois.

L'email et Telegram rattrapent au maximum un jour. Après une panne plus longue, les alertes les
plus anciennes sont comptées mais pas envoyées. L'export n'a pas de limite. Un nouveau canal
commence au moment où il est activé : les alertes passées ne sont pas envoyées.

### Email

L'email passe par le smarthost du cluster. Le guide de l'utilisateur montre son contenu. Les
événements NS8 de routine en sont exclus, mais restent dans l'export :

- les services qui s'arrêtent ou disparaissent sans erreur, et les démarrages réussis,
- les bannissements CrowdSec et ses modifications de règles de pare-feu,
- les vulnérabilités,
- les modifications de `/etc/pve` par Proxmox, la ligne sudo d'anacron et les signatures de spam
  ClamAV.

Un service qui ne démarre pas est signalé par email quand `notify_min_level` vaut `low` ou
`medium`. L'arrêt de firewalld, ssh, auditd, chrony, wazuh-agent ou du service CrowdSec est
également signalé par email.

### Telegram

Un seul bot envoie tous les messages Telegram de l'instance. Le chat administrateur reçoit le
même résumé que l'email, avec le même niveau minimal. Chaque chat client ne reçoit que ses
connexions hors des zones autorisées.

Pour le mettre en place :

1. Créez un bot avec [@BotFather](https://t.me/BotFather) et copiez son jeton.
2. Ajoutez le bot au groupe ou au canal administrateur. Dans un canal, donnez-lui le rôle
   d'administrateur. Pour un chat privé, envoyez-lui un message.
3. Dans Paramètres, collez le jeton et activez le bot.
4. Cliquez sur Trouver les chats. La liste affiche les chats que le bot a rejoints ou dont il a
   reçu un message au cours du dernier jour. Choisissez-en un, ou saisissez son ID à la main.
5. Envoyez un message de test, puis enregistrez.

Pour un client, ajoutez le bot à son chat, puis choisissez le chat sur la page Clients et
activez ses alertes Telegram.

Chaque chat garde son propre curseur : un chat indisponible réessaie seul, et ne provoque jamais
de double envoi dans un autre. Un chat client qui refuse définitivement le bot est ignoré.

Trouver les chats ne fait que lire les mises à jour du bot. Il ne les confirme pas. Un bot
partagé avec une autre application continue donc de fonctionner. La recherche échoue si un
webhook les lit déjà. Saisissez alors l'ID du chat à la main.

La suppression du jeton désactive le bot et efface tous les ID de chat.

```sh
api-cli run module/wazuh1/list-telegram-chats --data '{}'
api-cli run module/wazuh1/test-telegram --data '{"chat_id": "-1001234567890"}'
```

### Export HTTPS

L'export envoie des lots de 100 alertes au maximum à `export_url`, avec `export_token` comme
jeton bearer :

```json
{"source": "ns8-wazuh", "host": "wazuh.example.org", "findings": [{"_id": "...", "_index": "...", "_source": {}}]}
```

## Audit Samba

Le module samba ne journalise pas les connexions par défaut. Pour alimenter NS8 - Directory,
activez l'audit une fois sur le nœud samba. Remplacez `samba1` par votre instance :

```sh
runagent -m samba1 podman exec samba-dc sh -c 'echo "log level = 0 auth_json_audit:3 dsdb_json_audit:5 dsdb_password_json_audit:5 dsdb_group_json_audit:5" >> /etc/samba/include.conf'
runagent -m samba1 systemctl --user restart samba-dc
```

`include.conf` est conservé lors des mises à jour de samba. Le nœud a besoin d'un agent Wazuh.

Pour le désactiver :

```sh
runagent -m samba1 podman exec samba-dc sed -i '/auth_json_audit/d' /etc/samba/include.conf
runagent -m samba1 systemctl --user restart samba-dc
```

## Ajouter votre propre détection

Le module charge ses décodeurs, ses règles et ses tableaux de bord depuis `imageroot/content/` à
chaque configuration et mise à jour. La liste se trouve dans
[architecture](architecture.md#contenu-de-détection).

- Pour un journal qui parvient au serveur : ajoutez un décodeur, puis une règle, dans
  `imageroot/content/`.
- Pour un journal que l'agent ne lit pas : ajoutez un bloc `<localfile>` dans
  `/var/ossec/etc/ossec.conf` sur l'agent, puis redémarrez-le.
- Pour un fichier à surveiller : ajoutez-le au bloc `<syscheck>` de l'agent.

## Conservation et disque

Les événements et les alertes sont conservés 365 jours par défaut. Modifiez cette durée dans
Paramètres > Stockage des journaux, de 30 à 3650 jours. Un journal peut rester jusqu'à environ
un mois de plus, ou un douzième de la durée de conservation au-delà d'un an. Les détails sont
dans [architecture](architecture.md#conservation).

Prévoyez d'abord le disque. Comptez environ 20 MB par jour et par nœud NS8, davantage pour un
serveur de messagerie ou web très sollicité. Pour 365 jours, prévoyez environ 8 GB par nœud,
plus 20% d'espace libre. Vérifiez le débit réel après quelques jours, à partir de la taille des
indices `wazuh-events-v5-*`.

La page État avertit à 80% de disque utilisé. À 95%, l'indexeur cesse d'écrire et les nouveaux
journaux sont perdus.

## Exporter les événements

Un tableau d'un tableau de bord affiche au maximum 10000 lignes. Il ne peut donc pas montrer une
semaine chargée. `export-events` parcourt toutes les lignes correspondantes. Exécutez-le sur le
nœud du module :

```sh
runagent -m wazuh1 export-events --from now-7d --module mail1 --gzip > mail1.tsv.gz
```

- `--from` (obligatoire), `--to` (`now` par défaut) : une date ISO comme
  `2026-12-01T00:00:00Z`, ou `now-1h`, `now-7d`.
- `--agent`, `--module`, `--program` : nom de l'agent, module NS8 comme `mail1`, programme comme
  `postfix/smtp`. Répétez une option pour retenir l'une quelconque de ses valeurs.
- `--contains` : mots que la ligne de journal doit contenir, dans cet ordre, quelle que soit
  leur casse.
- `--all-events` : tous les événements, pas seulement le journal NS8.
- `--format` : `tsv` (par défaut) ou `ndjson`. Le TSV contient l'heure, l'agent, le module, le
  programme et la ligne de journal. Les tabulations, les sauts de ligne et les barres obliques
  inverses à l'intérieur d'un champ sont écrits `\t`, `\n`, `\r` et `\\`. Le NDJSON contient
  tous les champs.
- `--gzip` : compresser la sortie.
- `--count` : afficher uniquement le nombre de lignes. Lancez-le d'abord : un serveur très
  sollicité produit des millions de lignes par semaine.

Exemples :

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

L'export ne fait que lire. La progression est envoyée sur stderr. Chaque export laisse dans le
journal une ligne avec ses filtres et le nombre de lignes, sous le tag `export-events`. Les
lignes contiennent des noms d'utilisateurs, des adresses et des adresses email : gardez le
fichier confidentiel.

## Nom d'hôte et certificats

Choisissez le nom d'hôte une bonne fois. Les agents le vérifient dans le certificat du serveur.
`configure-module` refuse un nouveau nom tant que des agents sont enrôlés.

Le module crée une autorité de certification interne. Elle signe les certificats de l'indexeur
et des ports des agents. Tous sont valables 10 ans. Les agents épinglent l'autorité à
l'enrôlement : une nouvelle autorité impose d'enrôler à nouveau tous les agents. Conservez la
sauvegarde, elle contient la clé.

Le module émet à nouveau un certificat de lui-même quand l'hôte change, après une restauration,
ou quand il en manque un. Pour les émettre tous à nouveau à la main, exécutez la commande
suivante. L'autorité reste, et le pod redémarre :

```sh
api-cli run module/wazuh1/renew-certificates --data '{}'
```

Let's Encrypt ne couvre que le tableau de bord.

## Mise à jour depuis 5.0.0-rc2

La version 1.3.4 et celles qui la précèdent de peu exécutent Wazuh `5.0.0-rc2`. La version
suivante exécute la version finale `5.0.0`. La mise à jour déplace les données du serveur vers
la nouvelle structure. Elle n'est pas testée depuis `5.0.0-rc1` : installez plutôt un nouveau
serveur.

1. Prenez un instantané de la machine virtuelle, ou lancez une sauvegarde. Aucun retour en
   arrière n'est possible après la mise à jour.
2. Mettez à jour le module depuis le Software center (centre logiciel). Cela prend environ 5
   minutes. Les journaux reçus pendant que le serveur redémarre et charge ses règles, soit 2 à
   4 minutes, sont perdus. Les anciens événements, les alertes et l'inventaire restent.
3. Après environ 10 minutes, ouvrez la page État. Elle ne doit afficher aucun message sur
   l'indexeur. Si elle en affiche un, suivez la section [Dépannage](#dépannage).
4. Mettez à jour chaque agent qui affiche Configuration obsolète, avec sa
   [commande de mise à jour](#mettre-à-jour-les-agents). Un agent qui exécute encore rc2 continue
   d'envoyer ses journaux. Cela peut donc attendre.
5. Installez le paquet `5.0.0` par-dessus l'ancien sur les agents Windows et macOS. La page
   Agents ne les signale jamais.
6. Lancez une nouvelle sauvegarde. Une sauvegarde faite avec `5.0.0-rc2` nécessite les images de
   cette version, et Docker Hub ne les propose plus.

La mise à jour d'un module arrêté ne déplace pas les données. Démarrez le module, puis exécutez
les commandes de la section [Dépannage](#dépannage).

## Sauvegarde, restauration et clonage

La sauvegarde NS8 couvre le module : un snapshot des événements, des alertes et des tableaux de
bord, plus les paramètres, les clients, les secrets, l'autorité de certification et les clés des
agents. Le flux de vulnérabilités, environ 7 GB, est téléchargé à nouveau.

Une restauration sur un autre nœud redonne le même serveur, avec ses paramètres. Faites pointer
le nom DNS vers le nouveau nœud : les agents se reconnectent sans nouveau jeton. Un clone copie
aussi les paramètres.

Une restauration, un clonage et un déplacement désactivent Let's Encrypt, parce que le DNS peut
encore pointer vers l'ancien nœud. Réactivez-le dans les Paramètres quand le nom d'hôte pointe
vers le nouveau.

## Désinstallation

```sh
remove-module --no-preserve wazuh1
```

Les agents continuent de s'exécuter sur les serveurs. Supprimez-les sur place.

## Dépannage

`get-health` renvoie ce qu'affiche la page État : l'état de l'indexeur, son initialisation et
l'utilisation du disque, les détecteurs arrêtés, le nombre d'agents, actifs et déconnectés, et
l'expiration du certificat pour les agents.

```sh
api-cli run module/wazuh1/get-health
```

La page État indique que l'indexeur n'est pas prêt : le serveur n'enregistre pas les nouveaux
événements. `setup` vaut `failed`, ou `content_error` indique pourquoi les règles de détection
sont refusées. La valeur `running` est normale pendant quelques minutes après un démarrage.
Après 15 minutes, ou quand la valeur est `failed`, réparez l'indexeur. Il redémarre, et ses
documents restent :

```sh
runagent -m wazuh1 migrate-indices
runagent -m wazuh1 systemctl --user restart wazuh.service wazuh-indexer.service wazuh-manager.service wazuh-dashboard.service
```

La page État indique qu'un détecteur est arrêté : il n'émet aucune alerte. Wazuh a perdu l'alias
de l'index qui contient ses requêtes, ce qui arrive pendant une mise à jour depuis `5.0.0-rc2`.
Le module le recherche toutes les 5 minutes et le répare. Si l'avertissement reste plus de 15
minutes, lisez pourquoi :

```sh
journalctl -t repair-detectors
```

Vous pouvez aussi le réparer à la main. Recherchez l'index, en mettant le nom du détecteur à la
place de `wazuh-ioc` :

```sh
q() { runagent -m wazuh1 podman exec wazuh-indexer curl -sk --cert /usr/share/wazuh-indexer/config/certs/admin.pem --key /usr/share/wazuh-indexer/config/certs/admin-key.pem -X "$1" "https://localhost:9200/$2"; }
q GET '_cat/aliases/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=alias,index'
q GET '_cat/indices/.opensearch-sap-wazuh-ioc-detectors-queries-*?h=index&expand_wildcards=all'
```

La première commande ne doit rien afficher. Supprimez alors chaque index de la seconde, par son
nom exact. Ils contiennent les requêtes du détecteur, pas les journaux ni les alertes :

```sh
q DELETE '.opensearch-sap-wazuh-ioc-detectors-queries-optimized-<id>-000001'
```

Wazuh les recrée avec l'alias en une ou deux minutes, et l'avertissement disparaît.

Un agent reste déconnecté : vérifiez depuis l'agent que le nom d'hôte est résolu et que les
ports TCP 1514, 1515 et 1517 répondent. Lisez ensuite `/var/ossec/logs/ossec.log` sur l'agent.

Aucun email n'arrive : vérifiez le smarthost du cluster, puis essayez un vrai `notify_sender`.
Certains smarthosts refusent `wazuh@<host>`.

Trouver les chats échoue : un webhook lit les mises à jour du bot. Saisissez l'ID du chat à la
main.

Les tableaux de bord sont vides après une installation : l'indexeur a besoin de quelques minutes
pour démarrer, et Wazuh télécharge ses règles depuis Internet. Vérifiez avec `get-health`.
