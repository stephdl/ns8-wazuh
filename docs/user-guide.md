# User guide

**English** · [Français](fr/user-guide.md) · [Español](es/user-guide.md) · [Italiano](it/user-guide.md) · [Deutsch](de/user-guide.md)

This guide is for the person who reads the alerts: a security team, or an administrator who
watches the servers. Your administrator gives you the address, like `https://wazuh.example.org/`,
and an account. It also covers the customers who only get the login alerts by email or Telegram.

## Log in

Open the address and log in with your domain account, or with the local `admin` account. A
member of the admin group can change everything. A member of the read-only group sees the events,
findings and agents, but changes nothing.

## Events and findings

```mermaid
flowchart LR
    L["Log line<br/>from a server"] --> E["Event<br/>stored, searchable"]
    E -- "a rule matches" --> F["Finding<br/>the alert"]
    F --> N["Email, Telegram,<br/>HTTPS export"]
```

Every log line the servers send becomes an event, with fields like user, source IP or URL. When a
rule matches an event, Wazuh stores a finding. That is the alert. Each finding has a level:
informational, low, medium, high or critical.

## Dashboards

Open Explore > Dashboards. The module gives ten:

| Dashboard | Content |
| --- | --- |
| NS8 - Journal | every log line, like `journalctl` |
| NS8 - Logins | logins and failures on every service, with a map of each |
| NS8 - Web | status codes, errors, scans, with maps of the visitors and the scanners |
| NS8 - CrowdSec | attacks and bans: counters, two maps and a table by address under each map |
| NS8 - Fleet | alerts by level, rule and MITRE tactic, last report and uptime per server |
| NS8 - System changes | accounts, groups, services and firewall changes |
| NS8 - Mail | sent and rejected mail, spam, viruses, with maps of the source countries |
| NS8 - Directory | Samba domain logins and changes |
| NS8 - Telephony | failed NethVoice logins, with a map |
| NS8 - Proxmox | Proxmox VE logins, tasks, backups, deleted guests, with a map |

Every dashboard has a Customer and an Agent picker. Journal, Logins and Telephony also have an
Application picker, to pick an NS8 module like `mail1`. Web has a Site picker. Logins, Web,
CrowdSec and Telephony have a Country picker. To hide one country, pick it, click its filter and
choose Exclude results.

Countries and cities come from GeoIP, for public addresses only. The maps need Internet access
in your browser. The Successful logins map shows a circle per city, with its name and country on
hover. A click on a circle filters that city.

Log tables load the 10000 newest lines, 50 per page. Narrow the time range to see older lines.
For more lines, ask your administrator for an export.

NS8 - Fleet hides the routine findings with the `Routine findings hidden` filter: services that
start or stop without error, CrowdSec bans and the like. Remove the filter to see them.

NS8 - Directory stays empty until your administrator turns on the Samba audit.

Your administrator may reload the dashboards at any time, and a change made in the interface is
then lost. Clone a dashboard before you edit it.

## Email

When your administrator turned it on, you get an email every 5 minutes with the new findings, at
or above a minimum level. Nothing new, no email. The subject names the server, like
`Wazuh: 12 new findings on wazuh.example.org`.

The findings are grouped by customer, then by server, with a count per rule:

```text
12 new findings.

Customer acme

r1-node1
  2 x User account kuma13 deleted
  1 x Group deleted - kuma13

Open the dashboard: https://wazuh.example.org/
```

Some findings get their own block:

- Logins from outside the allowed zones of a customer come first in its block, in full, whatever
  the minimum level.
- Files changed up to 13 hours after a package install, update or removal on the same server are
  counted as file changes after package updates, apart from the new findings. They are most often
  the update itself. The file scan runs every 12 hours, so a change from a night update shows at
  the next scan. An NS8 core update is not a package update: its files stay in the new findings.

Routine NS8 events stay out of the email: services that stop without error, CrowdSec bans,
vulnerabilities. Look for them in the dashboards.

After an outage of more than a day, the older findings are counted in the email but not listed.
Look for them in NS8 - Fleet.

## Telegram

The admin chat gets the same summary as the email, at the same time. Each message starts with the
server name, since one chat can get the alerts of several servers.

## Login alerts for a customer

Your administrator can give your company the countries or continents your users log in from.
When one of your users logs in from a public address elsewhere, you get an email, or a Telegram
message in your chat:

```text
Logins of acme from outside its allowed zones (Europe (continent), Canada (CA)):

2026-10-16 07:35 UTC  root on ssh from 86.201.48.4 (Paris, France), server mail1

Each user, address and service is reported once a day.
```

The line gives the time, the user, the service, the address and its place, and the server. If you
do not know this login, change the password of that user and tell your administrator.

Logins from your LAN or a VPN are never reported: they have no country.
