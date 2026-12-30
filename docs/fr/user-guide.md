# Guide de l'utilisateur

[English](../user-guide.md) · **Français** · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Ce guide s'adresse à la personne qui lit les alertes : une équipe de sécurité, ou un
administrateur qui surveille les serveurs. Votre administrateur vous donne l'adresse, comme
`https://wazuh.example.org/`, et un compte. Il concerne aussi les clients qui ne reçoivent que
les alertes de connexion par email ou Telegram.

## Se connecter

Ouvrez l'adresse et connectez-vous avec votre compte du domaine, ou avec le compte local
`admin`. Un membre du groupe des administrateurs peut tout modifier. Un membre du groupe en
lecture seule voit les événements, les alertes et les agents, mais ne modifie rien.

## Événements et alertes

```mermaid
flowchart LR
    L["Log line<br/>from a server"] --> E["Event<br/>stored, searchable"]
    E -- "a rule matches" --> F["Finding<br/>the alert"]
    F --> N["Email, Telegram,<br/>HTTPS export"]
```

Chaque ligne de journal envoyée par les serveurs devient un événement, avec des champs comme
l'utilisateur, l'IP source ou l'URL. Quand une règle correspond à un événement, Wazuh enregistre
un finding. C'est l'alerte. Chaque alerte a un niveau : informational, low, medium, high ou
critical.

## Tableaux de bord

Ouvrez Explore > Dashboards (explorer, tableaux de bord). Le module en fournit dix :

| Tableau de bord | Contenu |
| --- | --- |
| NS8 - Journal | chaque ligne de journal, comme `journalctl` |
| NS8 - Logins | connexions et échecs sur chaque service, avec une carte de chacun |
| NS8 - Web | codes d'état, erreurs, scans, avec les cartes des visiteurs et des scanners |
| NS8 - CrowdSec | attaques et bannissements : compteurs, deux cartes et un tableau par adresse sous chaque carte |
| NS8 - Fleet | alertes par niveau, règle et tactique MITRE, dernier rapport et uptime par serveur |
| NS8 - System changes | changements de comptes, groupes, services et pare-feu |
| NS8 - Mail | courriers envoyés et rejetés, spam, virus, avec les cartes des pays d'origine |
| NS8 - Directory | connexions et changements du domaine Samba |
| NS8 - Telephony | connexions NethVoice échouées, avec une carte |
| NS8 - Proxmox | connexions Proxmox VE, tâches, sauvegardes, machines supprimées, avec une carte |

Chaque tableau de bord a un sélecteur Customer (client) et un sélecteur Agent. Journal, Logins
et Telephony ont aussi un sélecteur Application, pour choisir un module NS8 comme `mail1`. Web a
un sélecteur Site. Logins, Web, CrowdSec et Telephony ont un sélecteur Country (pays). Pour
masquer un pays, sélectionnez-le, cliquez sur son filtre et choisissez Exclude results (exclure
les résultats).

Les pays et les villes viennent de GeoIP, pour les adresses publiques uniquement. Les cartes
nécessitent un accès à Internet dans votre navigateur. La carte Successful logins (connexions
réussies) affiche un cercle par ville, avec son nom et son pays au survol. Un clic sur un cercle
filtre sur cette ville.

Les tableaux de journaux chargent les 10000 lignes les plus récentes, 50 par page. Réduisez la
période pour voir des lignes plus anciennes. Pour obtenir plus de lignes, demandez un export à
votre administrateur.

NS8 - Fleet masque les alertes de routine avec le filtre `Routine findings hidden` : les
services qui démarrent ou s'arrêtent sans erreur, les bannissements CrowdSec et autres
événements du même genre. Retirez le filtre pour les voir.

NS8 - Directory reste vide tant que votre administrateur n'a pas activé l'audit Samba.

Votre administrateur peut recharger les tableaux de bord à tout moment, et une modification faite
dans l'interface est alors perdue. Clonez un tableau de bord avant de le modifier.

## Email

Quand votre administrateur l'a activé, vous recevez toutes les 5 minutes un email avec les
nouvelles alertes, à partir d'un niveau minimal. S'il n'y a rien de nouveau, aucun email n'est
envoyé. L'objet nomme le serveur, par exemple `Wazuh: 12 new findings on wazuh.example.org`.

Les alertes sont groupées par client, puis par serveur, avec un nombre par règle :

```text
12 new findings.

Customer acme

r1-node1
  2 x User account kuma13 deleted
  1 x Group deleted - kuma13

Open the dashboard: https://wazuh.example.org/
```

Certaines alertes ont leur propre bloc :

- Les connexions hors des zones autorisées d'un client figurent en tête de son bloc, en entier,
  quel que soit le niveau minimal.
- Les fichiers modifiés jusqu'à 13 heures après l'installation, la mise à jour ou la suppression
  d'un paquet sur le même serveur sont comptés comme des modifications de fichiers après des
  mises à jour de paquets, à part des nouvelles alertes. Il s'agit le plus souvent de la mise à
  jour elle-même. Le scan des fichiers s'exécute toutes les 12 heures. Une modification due à
  une mise à jour de nuit apparaît donc au scan suivant. Une mise à jour du core NS8 n'est pas
  une mise à jour de paquet : ses fichiers restent dans les nouvelles alertes.

Les événements NS8 de routine restent hors de l'email : les services qui s'arrêtent sans erreur,
les bannissements CrowdSec, les vulnérabilités. Cherchez-les dans les tableaux de bord.

Après une panne de plus d'un jour, les alertes les plus anciennes sont comptées dans l'email
mais pas listées. Cherchez-les dans NS8 - Fleet.

## Telegram

Le chat administrateur reçoit le même résumé que l'email, au même moment. Chaque message
commence par le nom du serveur, car un même chat peut recevoir les alertes de plusieurs
serveurs.

## Alertes de connexion pour un client

Votre administrateur peut attribuer à votre entreprise les pays ou les continents depuis
lesquels vos utilisateurs se connectent. Quand l'un de vos utilisateurs se connecte ailleurs
depuis une adresse publique, vous recevez un email, ou un message Telegram dans votre chat :

```text
Logins of acme from outside its allowed zones (Europe (continent), Canada (CA)):

2026-10-16 07:35 UTC  root on ssh from 86.201.48.4 (Paris, France), server mail1

Each user, address and service is reported once a day.
```

La ligne indique l'heure, l'utilisateur, le service, l'adresse et son lieu, et le serveur. Si
vous ne reconnaissez pas cette connexion, changez le mot de passe de cet utilisateur et prévenez
votre administrateur.

Les connexions depuis votre LAN ou un VPN ne sont jamais signalées : elles n'ont pas de pays.
