# ns8-wazuh

[English](README.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Un serveur [Wazuh](https://wazuh.com) 5 central pour [NethServer 8](https://github.com/NethServer/ns8-core).
Les agents Wazuh installés sur vos serveurs lui envoient leurs journaux. Le serveur les décode,
déclenche des alertes et garde tout consultable pendant un an par défaut. Les nouvelles alertes
partent par email, par Telegram ou vers une adresse HTTPS.

Installez-le sur son propre nœud, en dehors des clusters qu'il surveille. Le module exécute
Wazuh `5.0.0`. Le plan et les points ouverts sont dans [docs/PLAN.md](docs/PLAN.md)
(en anglais).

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

L'agent s'exécute sur chaque serveur surveillé. Il lit le journal, surveille les modifications
de fichiers, liste les paquets et vérifie la configuration. C'est toujours lui qui se connecte
au serveur, jamais l'inverse. Seul le nœud Wazuh a besoin de ports ouverts en entrée.

L'indexeur découpe chaque ligne en champs, comme l'utilisateur, l'IP source ou l'URL, et
l'enregistre comme un événement. Quand une règle correspond à un événement, il enregistre un
finding : c'est l'alerte. Le tableau de bord affiche les événements, les alertes et les agents.
Le module ajoute des décodeurs, des règles et dix tableaux de bord pour les applications NS8 :
messagerie, connexions, web, CrowdSec, Samba AD, NethVoice, Proxmox VE et d'autres.

Un seul serveur peut surveiller plusieurs clients. Chaque agent appartient à un seul client, et
chaque tableau de bord a un sélecteur Customer. Un client peut recevoir une alerte quand l'un de
ses utilisateurs se connecte depuis un pays hors de ses zones autorisées.

## Documentation

- [Guide de l'administrateur](docs/fr/admin-guide.md) : pour l'administrateur NS8. Installation,
  paramètres, agents, clients, notifications, conservation, sauvegarde, export des événements,
  dépannage.
- [Guide de l'utilisateur](docs/fr/user-guide.md) : pour la personne qui lit les alertes.
  Connexion, tableaux de bord, alertes, messages email et Telegram.
- [Architecture](docs/fr/architecture.md) : conteneurs, ports, contenu de détection, minuteries,
  conservation, certificats, sauvegarde et actions.

## Démarrage rapide

Le nœud a besoin d'au moins 6 GB de RAM, 50 GB de disque et d'un accès à Internet.

```sh
add-module ghcr.io/stephdl/wazuh:latest 1
```

La commande renvoie le nom de l'instance, par exemple `wazuh1`. Remplissez ensuite la page
Paramètres, ou exécutez :

```sh
api-cli run module/wazuh1/configure-module --data '{"host": "wazuh.example.org", "lets_encrypt": false, "admin_password": "Change.Me-2026"}'
```

Let's Encrypt exige pour `host` un nom de domaine public valide, qui pointe vers le nœud. Ne
mettez `lets_encrypt` à `true` que dans ce cas. Choisissez le nom d'hôte une bonne fois : les
agents le vérifient, et il ne peut pas changer tant que des agents sont enrôlés.

Ouvrez `https://wazuh.example.org/` et connectez-vous en tant que `admin`. Créez ensuite un
jeton d'enrôlement sur la page Agents et exécutez la commande qu'elle donne en tant que root sur
chaque serveur Linux.

## Limites connues

- Une seule instance par nœud : les ports des agents 1514, 1515 et 1517 sont fixes.
- Le script d'installation ne couvre que Linux. Les agents Windows et macOS s'installent à la
  main.
- Wazuh télécharge ses règles depuis Internet. Le nœud a besoin d'y accéder.
- Le module ne met jamais à jour les agents. Un administrateur exécute la commande de mise à
  jour sur chacun, ou avec Ansible.
- Un tableau de bord modifié dans l'interface est écrasé à la configuration ou à la mise à jour
  suivante. Clonez-le avant de le modifier.
- À 95% de disque utilisé, l'indexeur cesse d'écrire et les nouveaux journaux sont perdus. La
  page État avertit à 80%.

## Tests

Les tests unitaires de la bibliothèque Python s'exécutent dans des conteneurs, avec Python 3.11
et 3.13, les versions du core NS8. Ils ne nécessitent que podman, et la CI exécute la même
commande avant de construire l'image.

```sh
tests/unit/run.sh
```

Les tests Robot Framework de [tests/](tests/) s'exécutent sur un nœud NS8, dans l'un de deux
scénarios :

- `install` installe l'image testée sur un nœud vierge.
- `update` installe la version 1.3.4 avec Wazuh `5.0.0-rc2` et enrôle un agent, puis la fait
  passer à l'image testée avec `update-module`. Docker Hub a supprimé les tags rc2. C'est
  pourquoi [tests/rc2-mirror.sh](tests/rc2-mirror.sh) sert ces images sur le nœud de test.

Les deux enrôlent ensuite un agent sur le même nœud et vérifient les principales
fonctionnalités. Le nœud a besoin d'un accès à Internet. La CI exécute les deux scénarios dans
une machine virtuelle QEMU après chaque construction d'image. Pour lancer un scénario à la main,
passez `-v SCENARIO:update` à Robot.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/wazuh:latest
```

Le leader exécute les commandes. Pour installer le module et l'agent sur un autre nœud du
cluster :

```sh
ROBOT_ARGS="-v INSTALL_NODE:2 -v INSTALL_ADDR:<node address>" ./test-module.sh <leader address> <image>
```

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais,
portugais du Brésil et basque, dans `ui/public/i18n/<lang>/translation.json`. Ce README et les
pages de `docs/` sont traduits en français, espagnol, italien et allemand, dans
`README.<lang>.md` et `docs/<lang>/`. `docs/PLAN.md` reste en anglais.
