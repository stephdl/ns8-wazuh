*** Settings ***
Library    SSHLibrary

*** Variables ***
# The agent runs on the same node and reaches the server through this name, set in /etc/hosts
${TEST_HOST}         wazuh.ns8-ci.test
${AGENT_NAME}        robot-agent
${ADMIN_PASSWORD}    Robot.Test-2026
${AGENT_SCRIPT}      ${CURDIR}/../scripts/install-agent.sh
# The cluster admin of the CI node, set by the NS8 install
${CLUSTER_USER}      admin
${CLUSTER_PASSWORD}  Nethesis,1234
${SCREENSHOTS}       ${OUTPUT DIR}/browser/screenshot
# install tests the image on a clean node. update starts from release 1.3.4, the last one with
# Wazuh 5.0.0-rc2, then upgrades it below. A fixed release: the next ones no longer hold rc2 data.
${SCENARIO}          install
${RC2_RELEASE}       1.3.4
${RC2_AGENT}         rc2-agent

*** Keywords ***
Use the install node
    # Commands on the node of the module: runagent, ss, the agent. The leader runs the cluster actions.
    Switch Connection    install

Use the leader
    Switch Connection    leader

Run action
    [Arguments]    ${action}    ${data}={}
    Use the leader
    ${output}  ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/${action} --data '${data}'
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0    ${action} failed: ${output}
    ${result} =    Evaluate    json.loads('''${output}''') if '''${output}'''.strip() else {}    modules=json
    RETURN    ${result}

Run action that fails
    [Arguments]    ${action}    ${data}
    Use the leader
    ${output}  ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/${action} --data '${data}'
    ...    return_rc=True
    Should Not Be Equal As Integers    ${rc}  0    ${action} did not fail: ${output}
    RETURN    ${output}

Customer of the agent should be
    [Arguments]    ${expected}
    ${result} =    Run action    list-agents
    ${groups} =    Evaluate    [a['groups'] for a in $result['agents'] if a['name'] == '${AGENT_NAME}']
    Should Be Equal    ${groups}    ${{ [['${expected}']] }}

Customer should be listed
    [Arguments]    ${name}    ${agents}
    ${result} =    Run action    list-customers
    ${found} =    Evaluate    [c['agents'] for c in $result['customers'] if c['name'] == '${name}']
    Should Be Equal    ${found}    ${{ [${agents}] }}

Customer should not be listed
    [Arguments]    ${name}
    ${result} =    Run action    list-customers
    ${names} =    Evaluate    [c['name'] for c in $result['customers']]
    Should Not Contain    ${names}    ${name}

Login to cluster-admin
    New Page    https://${NODE_ADDR}/cluster-admin/
    Fill Text    text="Username"    ${CLUSTER_USER}
    Click    button >> text="Continue"
    Fill Text    text="Password"    ${CLUSTER_PASSWORD}
    Click    button >> text="Log in"
    Wait For Elements State    css=#main-content    visible    timeout=10s

Open the module page
    [Arguments]    ${page}    ${title}
    Go To    https://${NODE_ADDR}/cluster-admin/#/apps/${module_id}?page=${page}
    Wait For Elements State    iframe >>> h2 >> text="${title}"    visible    timeout=20s
    # The page lists through a task: let it fill the table before the shot
    Sleep    5s

Status of agent should be
    [Arguments]    ${name}    ${expected}
    ${result} =    Run action    list-agents
    ${statuses} =    Evaluate    [a['status'] for a in $result['agents'] if a['name'] == '${name}']
    Should Be Equal    ${statuses}    ${{ ['${expected}'] }}

Agent status should be
    [Arguments]    ${expected}
    Status of agent should be    ${AGENT_NAME}    ${expected}

Update the agent
    [Arguments]    ${version}
    ${output}  ${stderr}  ${rc} =    Execute Command    bash /root/install-agent.sh --update --version ${version}
    ...    return_rc=True  return_stderr=True
    Should Be Equal As Integers    ${rc}  0    ${stderr}
    RETURN    ${stderr}

Agent setup should be current
    ${result} =    Run action    list-agents
    Should Not Be Empty    ${result}[setup]
    ${setups} =    Evaluate    [a['setup'] for a in $result['agents'] if a['name'] == '${AGENT_NAME}']
    Should Be Equal    ${setups}    ${{ ['${result}[setup]'] }}

Uptime should be indexed
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk -u 'admin:${ADMIN_PASSWORD}' -H 'Content-Type: application/json' 'https://localhost:9200/wazuh-events-v5-applications*/_search' -d '{"size":1,"_source":["host.uptime"],"query":{"bool":{"filter":[{"term":{"event.action":"uptime-reported"}},{"term":{"wazuh.agent.name":"${AGENT_NAME}"}}]}}}'
    Should Match Regexp    ${output}    "host":\\{"uptime":\\d+\\}

Count agent events
    [Arguments]    ${space}    ${location}
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk -u 'admin:${ADMIN_PASSWORD}' -H 'Content-Type: application/json' 'https://localhost:9200/wazuh-events-v5-*/_count' -d '{"query":{"bool":{"filter":[{"term":{"wazuh.agent.name":"${AGENT_NAME}"}},{"term":{"wazuh.space.name":"${space}"}},{"term":{"wazuh.protocol.location":"${location}"}}]}}}'
    Should Contain    ${output}    "count"
    ${count} =    Evaluate    json.loads($output)['count']    modules=json
    RETURN    ${count}

CVE feed should be loaded
    ${count} =    Execute Command    journalctl -q -t wazuh-manager | grep -c 'Feed update process completed'
    Should Be True    ${count} > 0

Agent inventory should be indexed
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk -u 'admin:${ADMIN_PASSWORD}' -H 'Content-Type: application/json' 'https://localhost:9200/wazuh-states-inventory-system-*/_count' -d '{"query":{"term":{"wazuh.agent.name":"${AGENT_NAME}"}}}'
    Should Contain    ${output}    "count"
    ${count} =    Evaluate    json.loads($output)['count']    modules=json
    Should Be True    ${count} > 0

Read the indexer
    [Arguments]    ${path}
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk --cert config/certs/admin.pem --key config/certs/admin-key.pem 'https://localhost:9200/${path}'
    ${answer} =    Evaluate    json.loads($output)    modules=json
    RETURN    ${answer}

Count documents
    [Arguments]    ${index}
    ${answer} =    Read the indexer    ${index}/_count
    RETURN    ${answer}[count]

Index should hold documents
    [Arguments]    ${index}
    ${count} =    Count documents    ${index}
    Should Be True    ${count} > 0

A new journal line should be indexed
    # A new line at each try: the ones received while the decoders load are lost
    ${stamp} =    Evaluate    time.time_ns()    modules=time
    Execute Command    logger -t sshd 'update check ${stamp}'
    Sleep    45 s
    ${count} =    Execute Command
    ...    runagent -m ${module_id} export-events --from now-1h --contains 'update check ${stamp}' --count
    Should Be True    ${count} > 0

Detection rules should be loaded
    # The indexer refuses the rules that use a field missing from the events templates, the phases stay pending
    ${ruleset} =    Read the indexer    .wazuh-cti-consumers/_doc/cti:catalog:consumer:ruleset
    Should Be Equal    ${ruleset}[_source][status]    ready
    Should Be Empty    ${ruleset}[_source][pending_sync_phases]

Indexer should be healthy
    ${health} =    Run action    get-health
    Should Be Equal    ${health}[indexer][status]    green
    Should Be Equal    ${health}[indexer][setup]    ready
    Should Be Empty    ${health}[indexer][content_error]
    Should Be Empty    ${health}[indexer][stopped_detectors]

Agent events should be indexed
    [Arguments]    ${space}    ${location}
    ${count} =    Count agent events    ${space}    ${location}
    Should Be True    ${count} > 0

Exported journal lines should be
    [Arguments]    ${expected}
    ${count} =    Execute Command
    ...    runagent -m ${module_id} export-events --from now-1h --program robot --contains 'ns8-journal check line' --count
    Should Be Equal As Integers    ${count}  ${expected}

*** Test Cases ***
Check if wazuh is installed correctly
    IF    '${SCENARIO}' == 'update'
        Use the install node
        Put File    ${CURDIR}/rc2-mirror.sh    /root/rc2-mirror.sh    mode=0700
        ${output}  ${stderr}  ${rc} =    Execute Command    /root/rc2-mirror.sh up
        ...    return_rc=True  return_stderr=True
        Should Be Equal As Integers    ${rc}  0    ${stderr}
        ${image} =    Set Variable    ghcr.io/stephdl/wazuh:${RC2_RELEASE}
    ELSE
        ${image} =    Set Variable    ${IMAGE_URL}
    END
    Use the leader
    ${output}  ${rc} =    Execute Command    add-module ${image} ${INSTALL_NODE}
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    &{output} =    Evaluate    ${output}
    Set Suite Variable    ${module_id}    ${output.module_id}
    IF    '${SCENARIO}' == 'update'
        Use the install node
        Execute Command    /root/rc2-mirror.sh down
    END

Check if the secrets are not readable by other users
    Use the install node
    ${mode} =    Execute Command    stat -c %a /home/${module_id}/.config/state/secrets/indexer.env
    Should Be Equal As Strings    ${mode}    600
    ${output} =    Execute Command    runagent -m ${module_id} env
    Should Not Contain    ${output}    WAZUH_INDEXER_ADMIN_PASSWORD
    Should Not Contain    ${output}    WAZUH_MANAGER_API_PASSWORD

Check if wazuh can be configured
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","admin_password":"${ADMIN_PASSWORD}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":"","notify_enabled":false}

Check if an rc2 agent fills the rc2 server
    Skip If    '${SCENARIO}' != 'update'    scenario is ${SCENARIO}, nothing to update
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":true,"export_url":"","notify_enabled":false}
    ${token} =    Run action    get-enrollment-token    {"max_uses":1,"description":"rc2","group":"robot"}
    Use the install node
    Execute Command    grep -q '${TEST_HOST}' /etc/hosts || echo '127.0.0.1 ${TEST_HOST}' >> /etc/hosts
    Execute Command    umask 077; printf '%s' '${token}[token]' > /root/robot.token
    ${output}  ${stderr}  ${rc} =    Execute Command
    ...    curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-wazuh/${RC2_RELEASE}/scripts/install-agent.sh | bash -s -- --token-file /root/robot.token --name ${RC2_AGENT} --group robot
    ...    return_rc=True  return_stderr=True
    Execute Command    rm -f /root/robot.token
    Should Be Equal As Integers    ${rc}  0    ${stderr}
    FOR    ${index}    IN    wazuh-states-sca    wazuh-states-fim-files
        Wait Until Keyword Succeeds    20 min    20 s    Index should hold documents    ${index}
    END
    Wait Until Keyword Succeeds    10 min    5 s    A new journal line should be indexed

Check if wazuh updates to the image under test
    Skip If    '${SCENARIO}' != 'update'    scenario is ${SCENARIO}, nothing to update
    Use the install node
    ${sca} =    Count documents    wazuh-states-sca
    ${fim} =    Count documents    wazuh-states-fim-files
    ${events} =    Count documents    wazuh-events-v5-*
    Set Suite Variable    ${rc2_counts}    ${{ {'wazuh-states-sca': $sca, 'wazuh-states-fim-files': $fim, 'wazuh-events-v5-*': $events} }}
    ${start} =    Execute Command    date +%s
    Set Suite Variable    ${update_start}    ${start}
    Use the leader
    ${rc} =    Execute Command
    ...    api-cli run update-module --data '{"force":true,"module_url":"${IMAGE_URL}","instances":["${module_id}"]}'
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Use the install node
    ${env} =    Execute Command    runagent -m ${module_id} printenv IMAGE_URL
    Should Be Equal    ${env}    ${IMAGE_URL}

Check if the update keeps the data and the server still records
    Skip If    '${SCENARIO}' != 'update'    scenario is ${SCENARIO}, nothing to update
    Use the install node
    ${failed} =    Execute Command    journalctl -q --since @${update_start} -t agent@${module_id} | grep 'has failed'
    Should Be Empty    ${failed}
    ${setup} =    Read the indexer    .wazuh-setup-status/_doc/setup-status
    Should Be Equal    ${setup}[_source][status]    ready    ${setup}
    FOR    ${index}    IN    @{rc2_counts}
        ${count} =    Count documents    ${index}
        # The agent reports the files deleted meanwhile, a lost index would miss far more
        ${lowest} =    Evaluate    $rc2_counts[$index] * (0.99 if $index == 'wazuh-states-fim-files' else 1)
        Should Be True    ${count} >= ${lowest}    ${index}: ${rc2_counts}[${index}] documents before, ${count} after
    END
    Wait Until Keyword Succeeds    10 min    5 s    A new journal line should be indexed

Check if the rc2 agent moves to the final package
    Skip If    '${SCENARIO}' != 'update'    scenario is ${SCENARIO}, nothing to update
    Wait Until Keyword Succeeds    2 min    10 s    Status of agent should be    ${RC2_AGENT}    active
    ${agents} =    Run action    list-agents
    ${outdated} =    Evaluate    [a['setup_outdated'] for a in $agents['agents'] if a['name'] == '${RC2_AGENT}']
    Should Be Equal    ${outdated}    ${{ [True] }}
    Use the install node
    Put File    ${AGENT_SCRIPT}    /root/install-agent.sh    mode=0700
    # The version is 5.0.0-1 for both packages, only their content differs
    ${binary} =    Execute Command    sha256sum /var/ossec/bin/wazuh-agentd
    ${key} =    Execute Command    sha256sum /var/ossec/etc/client.keys
    ${stderr} =    Update the agent    ${agents}[package_version]
    Should Contain    ${stderr}    another build of the same version
    ${new_binary} =    Execute Command    sha256sum /var/ossec/bin/wazuh-agentd
    ${new_key} =    Execute Command    sha256sum /var/ossec/etc/client.keys
    Should Not Be Equal    ${binary}    ${new_binary}
    Should Be Equal    ${key}    ${new_key}
    ${stderr} =    Update the agent    ${agents}[package_version]
    Should Contain    ${stderr}    the package is kept
    Wait Until Keyword Succeeds    2 min    10 s    Status of agent should be    ${RC2_AGENT}    active

Check if the rc2 agent can be removed
    # The next cases expect a node without an agent
    Skip If    '${SCENARIO}' != 'update'    scenario is ${SCENARIO}, nothing to update
    ${agents} =    Run action    list-agents
    ${ids} =    Evaluate    [a['id'] for a in $agents['agents'] if a['name'] == '${RC2_AGENT}']
    Run action    remove-agent    {"id":"${ids}[0]"}
    Use the install node
    ${rc} =    Execute Command
    ...    systemctl disable --now wazuh-agent; if command -v dpkg; then DEBIAN_FRONTEND=noninteractive apt-get purge -y wazuh-agent; else rpm -e wazuh-agent; fi && rm -rf /var/ossec
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":"","notify_enabled":false}

Check if wazuh configuration reads back
    ${config} =    Run action    get-configuration
    Should Be Equal    ${config}[host]    ${TEST_HOST}
    Should Be Equal    ${config}[ldap_domain]    ${EMPTY}
    Should Be Equal    ${config}[notify_enabled]    ${False}
    Should Be Equal    ${config}[telegram_enabled]    ${False}
    Should Be Equal    ${config}[telegram_admin_enabled]    ${False}
    Should Be Equal    ${config}[telegram_token_set]    ${False}
    Should Be Equal As Integers    ${config}[retention_days]    365
    Should Be Equal As Integers    ${config}[agents_enrolled]    0

Check if the Telegram token stays secret
    # Enabled without a token: nothing could be sent
    ${output} =    Run action that fails    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":"","notify_enabled":false,"telegram_enabled":true,"telegram_admin_enabled":true,"telegram_chat_id":"-100123"}
    Should Contain    ${output}    telegram_token_required
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":"","notify_enabled":false,"telegram_enabled":true,"telegram_admin_enabled":true,"telegram_chat_id":"-100123","telegram_token":"123456:robot-token"}
    ${config} =    Run action    get-configuration
    Should Be Equal    ${config}[telegram_enabled]    ${True}
    Should Be Equal    ${config}[telegram_admin_enabled]    ${True}
    Should Be Equal    ${config}[telegram_chat_id]    -100123
    Should Be Equal    ${config}[telegram_token_set]    ${True}
    Should Not Contain    ${config}    robot-token
    Use the install node
    ${output} =    Execute Command    runagent -m ${module_id} env
    Should Not Contain    ${output}    robot-token
    ${mode} =    Execute Command    stat -c %a /home/${module_id}/.config/state/secrets/telegram.env
    Should Be Equal As Strings    ${mode}    600
    # Telegram does not know this token, or is out of reach of the test runner
    ${output} =    Run action that fails    test-telegram    {"chat_id":"-100123"}
    Should Match Regexp    ${output}    telegram_token_invalid|telegram_unreachable
    Should Not Contain    ${output}    robot-token
    # Omitted, the token is kept. Empty, it is removed
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":"","notify_enabled":false,"telegram_enabled":false,"telegram_chat_id":""}
    ${config} =    Run action    get-configuration
    Should Be Equal    ${config}[telegram_token_set]    ${True}
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":"","notify_enabled":false,"telegram_enabled":false,"telegram_chat_id":"","telegram_token":""}
    ${config} =    Run action    get-configuration
    Should Be Equal    ${config}[telegram_token_set]    ${False}

Check if the three services are running
    Use the install node
    FOR    ${service}    IN    wazuh-indexer    wazuh-manager    wazuh-dashboard
        ${output}  ${rc} =    Execute Command
        ...    runagent -m ${module_id} systemctl --user is-active ${service}.service
        ...    return_rc=True
        Should Be Equal As Integers    ${rc}  0
        Should Be Equal    ${output}    active
    END

Check if the agent ports are open on the node
    Use the install node
    FOR    ${port}    IN    1514    1515    1517
        ${rc} =    Execute Command    ss -ltn | grep -q ':${port} '
        ...    return_rc=True  return_stdout=False
        Should Be Equal As Integers    ${rc}  0
    END

Check if the module timers are enabled
    Use the install node
    FOR    ${timer}    IN    send-findings-export.timer    send-findings-email.timer    provision-retention.timer    repair-detectors.timer
        ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user is-enabled ${timer}
        ...    return_rc=True  return_stdout=False
        Should Be Equal As Integers    ${rc}  0
    END

Check if wazuh reports its health
    Wait Until Keyword Succeeds    15 min    15 s    Indexer should be healthy

Check if the events templates keep the message field
    Use the install node
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk -u 'admin:${ADMIN_PASSWORD}' https://localhost:9200/_index_template/wazuh-events-v5-applications-template
    ${message} =    Evaluate    json.loads($output)['index_templates'][0]['index_template']['template']['mappings']['properties']['message']    modules=json
    Should Be Equal    ${message}[type]    match_only_text

Check if all the detection rules are loaded
    Use the install node
    Wait Until Keyword Succeeds    20 min    30 s    Detection rules should be loaded

Check if the administrator can log in
    Use the install node
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk -o /dev/null -w '\%{http_code}' -u 'admin:${ADMIN_PASSWORD}' https://localhost:9200/
    Should Be Equal    ${output}    200

Check if a saved setting does not restart the services
    Use the install node
    ${before} =    Execute Command    runagent -m ${module_id} podman inspect -f '{{.State.StartedAt}}' wazuh-manager
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":true,"export_url":"","notify_enabled":false}
    Use the install node
    ${after} =    Execute Command    runagent -m ${module_id} podman inspect -f '{{.State.StartedAt}}' wazuh-manager
    Should Be Equal    ${before}    ${after}

Check if the log retention is set in the indexer
    Run action    configure-module
    ...    {"host":"${TEST_HOST}","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":"","notify_enabled":false,"retention_days":400}
    ${config} =    Run action    get-configuration
    Should Be Equal As Integers    ${config}[retention_days]    400
    Use the install node
    FOR    ${policy}    IN    stream-events-policy    stream-findings-policy
        ${output} =    Execute Command
        ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk -u 'admin:${ADMIN_PASSWORD}' https://localhost:9200/_plugins/_ism/policies/${policy}
        Should Contain    ${output}    "min_rollover_age":"400d"
        # 400 days: a rollover every 33 days, so each stream keeps about 13 indices
        Should Contain    ${output}    "min_index_age":"33d"
    END

Check if an agent on the same node can enroll
    Use the install node
    Execute Command    grep -q '${TEST_HOST}' /etc/hosts || echo '127.0.0.1 ${TEST_HOST}' >> /etc/hosts
    Put File    ${AGENT_SCRIPT}    /root/install-agent.sh    mode=0700
    ${token} =    Run action    get-enrollment-token    {"max_uses":1,"description":"robot","group":"robot"}
    Should Be Equal    ${token}[address]    ${TEST_HOST}
    Use the install node
    # The token goes through a root only file, never on the command line
    Execute Command    umask 077; printf '%s' '${token}[token]' > /root/robot.token
    ${output}  ${stderr}  ${rc} =    Execute Command
    ...    bash /root/install-agent.sh --token-file /root/robot.token --name ${AGENT_NAME} --group robot
    ...    return_rc=True  return_stderr=True
    Execute Command    rm -f /root/robot.token
    Should Be Equal As Integers    ${rc}  0    ${stderr}
    Should Contain    ${stderr}    Signature checked.
    ${sources} =    Execute Command    grep -rl packages.wazuh.com /etc/apt/sources.list.d /etc/yum.repos.d 2>/dev/null
    Should Be Empty    ${sources}
    Wait Until Keyword Succeeds    2 min    10 s    Agent status should be    active

Check if the host name is locked by the agent
    Use the leader
    ${output}  ${rc} =    Execute Command
    ...    api-cli run module/${module_id}/configure-module --data '{"host":"other.ns8-ci.test","lets_encrypt":false,"ldap_domain":"","ldap_admin_group":"","index_unclassified_events":false,"export_url":""}'
    ...    return_rc=True
    Should Not Be Equal As Integers    ${rc}  0
    Should Contain    ${output}    host_locked_by_agents

Check if the agent update keeps the enrollment
    ${agents} =    Run action    list-agents
    Use the install node
    ${output}  ${stderr}  ${rc} =    Execute Command
    ...    bash /root/install-agent.sh --update --version ${agents}[package_version]
    ...    return_rc=True  return_stderr=True
    Should Be Equal As Integers    ${rc}  0    ${stderr}
    Wait Until Keyword Succeeds    2 min    10 s    Agent status should be    active

Check if the agent is hardened and marked
    Use the install node
    ${options} =    Execute Command    cat /var/ossec/etc/local_internal_options.conf
    Should Contain    ${options}    agent.remote_conf=0
    ${config} =    Execute Command    cat /var/ossec/etc/ossec.conf
    Should Match Regexp    ${config}    <active-response>\\s*<disabled>yes</disabled>
    Should Match Regexp    ${config}    <agent-upgrade>\\s*<enabled>no</enabled>
    # The agent reports its configuration at its start, after the update above
    Wait Until Keyword Succeeds    3 min    15 s    Agent setup should be current

Check if the agent reports its uptime
    Use the install node
    ${output} =    Execute Command    /var/ossec/bin/ns8-uptime
    Should Match Regexp    ${output}    ^\\{"ns8_uptime":1,"uptime":\\d+,"boot":"[0-9T:-]+Z"\\}$
    # The agent runs the command at its start, after the update above
    Wait Until Keyword Succeeds    3 min    15 s    Uptime should be indexed

Check if the inventory is indexed once
    Use the install node
    # Both copies of the journal lines are needed: only the custom one carries the application
    Wait Until Keyword Succeeds    3 min    15 s    Agent events should be indexed    custom    ns8-journal
    # Since 5.0.0 the inventory goes to its own state indices, not to the events.
    # The manager answers 503 to the inventory sync until its CVE feed is loaded, then a restart syncs at once
    Wait Until Keyword Succeeds    20 min    30 s    CVE feed should be loaded
    Execute Command    systemctl restart wazuh-agent
    Wait Until Keyword Succeeds    5 min    15 s    Agent inventory should be indexed
    # Both copies are written together, the wait gives a late custom copy the time to show up
    Sleep    30 s
    FOR    ${location}    IN    syscollector    syscheck    rootcheck    wazuh-agent
        ${count} =    Count agent events    custom    ${location}
        Should Be Equal As Integers    ${count}    0
    END

Check if ns8-journal ends when its output is cut
    Use the install node
    # The agent runs ns8-journal too and would move the cursor during the check
    Execute Command    systemctl stop wazuh-agent
    # A first run saves the cursor if the agent never ran the command yet
    Execute Command    /var/ossec/bin/ns8-journal >/dev/null
    ${before} =    Execute Command    cat /var/ossec/var/ns8-journal.cursor
    # More lines than a pipe holds, so journalctl blocks when nobody reads them
    Execute Command    for i in $(seq 1500); do logger -t robot "ns8-journal check line $i"; done
    ${rc} =    Execute Command    timeout 60 sh -c '/var/ossec/bin/ns8-journal | head -c 1 >/dev/null'
    ...    return_rc=True  return_stdout=False
    ${after} =    Execute Command    cat /var/ossec/var/ns8-journal.cursor
    ${left} =    Execute Command    pgrep -f [/]var/ossec/bin/ns8-journal    return_rc=True  return_stdout=False
    Execute Command    pkill -f [/]var/ossec/bin/ns8-journal; systemctl start wazuh-agent
    Should Not Be Equal As Integers    ${rc}  124
    Should Not Be Equal As Integers    ${left}  0
    Should Be Equal    ${before}    ${after}
    Wait Until Keyword Succeeds    2 min    10 s    Agent status should be    active

Check if the journal lines can be exported
    Use the install node
    # The 1500 lines of the check above, once the agent has sent them
    Wait Until Keyword Succeeds    3 min    15 s    Exported journal lines should be    1500
    ${output}  ${rc} =    Execute Command
    ...    runagent -m ${module_id} export-events --from now-1h --program robot --contains 'ns8-journal check line' --gzip | zcat | wc -l
    ...    return_rc=True
    Should Be Equal As Integers    ${rc}  0
    Should Be Equal As Integers    ${output}  1500
    ${rc} =    Execute Command    runagent -m ${module_id} export-events --from yesterday
    ...    return_rc=True  return_stdout=False
    Should Not Be Equal As Integers    ${rc}  0

Check if the certificates can be issued again
    Run action    renew-certificates
    Use the install node
    ${rc} =    Execute Command    runagent -m ${module_id} systemctl --user is-active wazuh-manager.service
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    # Same certificate authority: the agent reconnects without a new token
    Wait Until Keyword Succeeds    3 min    10 s    Agent status should be    active

Check if a token needs a customer
    ${output} =    Run action that fails    get-enrollment-token    {"max_uses":1}
    Should Contain    ${output}    required
    ${output} =    Run action that fails    get-enrollment-token    {"max_uses":1,"group":"default"}
    Should Contain    ${output}    group

Check if the customer has login zones
    Customer should be listed    robot    1
    Run action    set-customer    {"name":"robot","zones":["@EU","CA"],"recipients":["soc@ns8-ci.test"],"telegram_enabled":true,"telegram_chat_id":"-100456"}
    ${result} =    Run action    list-customers
    ${robot} =    Evaluate    [c for c in $result['customers'] if c['name'] == 'robot'][0]
    Should Be Equal    ${robot}[zones]    ${{ ['@EU', 'CA'] }}
    Should Be Equal    ${robot}[recipients]    ${{ ['soc@ns8-ci.test'] }}
    Should Be Equal    ${robot}[telegram_enabled]    ${True}
    Should Be Equal    ${robot}[telegram_chat_id]    -100456
    Should Contain    ${result}[countries]    FR
    Should Be Equal    ${result}[continents][EU]    Europe
    Use the install node
    ${mode} =    Execute Command    stat -c %a /home/${module_id}/.config/state/customers.json
    Should Be Equal As Strings    ${mode}    600
    # The zones reach the engine as a KVDB the login zone decoder reads
    ${output} =    Execute Command
    ...    runagent -m ${module_id} podman exec wazuh-indexer curl -sk -u 'admin:${ADMIN_PASSWORD}' -H 'Content-Type: application/json' https://localhost:9200/wazuh-threatintel-kvdbs/_search -d '{"query":{"match_phrase":{"document.metadata.title":"ns8-login-zones"}}}'
    Should Contain    ${output}    ,robot,list
    Should Contain    ${output}    ,robot,@EU

Check if the zones of a customer are checked
    Run action that fails    set-customer    {"name":"robot","zones":["XYZ"],"recipients":[]}
    Run action that fails    set-customer    {"name":"robot","zones":["@XX"],"recipients":[]}
    Run action that fails    set-customer    {"name":"robot","zones":[],"recipients":["not-an-address"]}
    Run action that fails    set-customer    {"name":"robot","zones":[],"recipients":[],"telegram_chat_id":"not a chat"}
    ${output} =    Run action that fails    set-customer    {"name":"nobody","zones":["FR"],"recipients":[]}
    Should Contain    ${output}    customer_not_found

Check if the agent can change customer
    ${agents} =    Run action    list-agents
    ${ids} =    Evaluate    [a['id'] for a in $agents['agents'] if a['name'] == '${AGENT_NAME}']
    Set Suite Variable    ${agent_id}    ${ids}[0]
    # A customer that does not exist yet is created on the way
    Run action    set-agent-customer    {"id":"${agent_id}","customer":"robot-moved"}
    Customer of the agent should be    robot-moved
    Customer should be listed    robot-moved    1
    Customer should be listed    robot    0
    Run action that fails    set-agent-customer    {"id":"${agent_id}","customer":"default"}
    # It keeps its key: no new enrollment
    Wait Until Keyword Succeeds    2 min    10 s    Agent status should be    active

Check the pages of the module and take screenshots
    [Tags]    ui
    Import Library    Browser
    New Browser    chromium    headless=True
    New Context    ignoreHTTPSErrors=True    viewport={'width': 1440, 'height': 900}
    Login to cluster-admin
    Open the module page    status    Status
    Take Screenshot    filename=${SCREENSHOTS}/1._Status.png
    Open the module page    agents    Agents
    Wait For Elements State    iframe >>> text="${AGENT_NAME}"    visible    timeout=20s
    Get Text    iframe >>> tbody    contains    robot-moved
    Take Screenshot    filename=${SCREENSHOTS}/2._Agents.png
    # The agent menu offers the move to another customer, the modal opens empty
    Click    iframe >>> tbody tr:has(td:text-is("${AGENT_NAME}")) >> .bx--overflow-menu
    # A closing menu can stay in the page on slow runs, so only the open one is clicked
    Click    iframe >>> .bx--overflow-menu-options--open .bx--overflow-menu-options__btn >> text="Change customer"
    Wait For Elements State    iframe >>> .bx--modal.is-visible >> text=Its customer is now robot-moved    visible    timeout=10s
    Get Property    iframe >>> .bx--modal.is-visible input    value    ==    ${EMPTY}
    Take Screenshot    filename=${SCREENSHOTS}/3._Change_customer.png
    Click    iframe >>> .bx--modal.is-visible button >> text="Cancel"
    Click    iframe >>> text="Enrollment"
    Wait For Elements State    iframe >>> button >> text="Create a token"    visible    timeout=10s
    Take Screenshot    filename=${SCREENSHOTS}/4._Enrollment.png
    Open the module page    customers    Customers
    Wait For Elements State    iframe >>> tbody >> text="Europe (continent)"    visible    timeout=20s
    Get Text    iframe >>> tbody    contains    soc@ns8-ci.test
    Take Screenshot    filename=${SCREENSHOTS}/5._Customers.png
    # The customer with zones opens with them, and the picker offers the continents first
    # Exact name: robot-moved also holds robot
    Click    iframe >>> tbody tr:has(td:text-is("robot")) >> .bx--overflow-menu
    # A closing menu can stay in the page on slow runs, so only the open one is clicked
    Click    iframe >>> .bx--overflow-menu-options--open .bx--overflow-menu-options__btn >> text="Edit"
    Wait For Elements State    iframe >>> .bx--modal.is-visible .bx--tag >> text="Canada (CA)"    visible    timeout=10s
    Take Screenshot    filename=${SCREENSHOTS}/6._Edit_customer.png
    Click    iframe >>> .bx--modal.is-visible button >> text="Cancel"
    Open the module page    settings    Settings
    # The longest page: the whole of it, not only the screen
    Take Screenshot    filename=${SCREENSHOTS}/7._Settings.png    fullPage=True
    Open the module page    about    About
    Take Screenshot    filename=${SCREENSHOTS}/8._About.png
    Close Browser

Check if a failed move leaves no customer behind
    Run action that fails    set-agent-customer    {"id":"999","customer":"robot-typo"}
    Customer should not be listed    robot-typo

Check if a customer with agents cannot be removed
    ${output} =    Run action that fails    remove-customer    {"name":"robot-moved"}
    Should Contain    ${output}    customer_has_agents
    Customer should be listed    robot-moved    1

Check if an empty customer can be removed
    Run action    set-agent-customer    {"id":"${agent_id}","customer":"robot"}
    Customer of the agent should be    robot
    Run action    remove-customer    {"name":"robot-moved"}
    Customer should not be listed    robot-moved
    ${output} =    Run action that fails    remove-customer    {"name":"robot-moved"}
    Should Contain    ${output}    customer_not_found
    # Its settings go with it, the ones of the other customer stay
    ${result} =    Run action    list-customers
    ${robot} =    Evaluate    [c for c in $result['customers'] if c['name'] == 'robot'][0]
    Should Be Equal    ${robot}[zones]    ${{ ['@EU', 'CA'] }}

Check if the agent can be revoked
    ${agents} =    Run action    list-agents
    ${ids} =    Evaluate    [a['id'] for a in $agents['agents'] if a['name'] == '${AGENT_NAME}']
    Run action    remove-agent    {"id":"${ids}[0]"}
    ${agents} =    Run action    list-agents
    ${names} =    Evaluate    [a['name'] for a in $agents['agents']]
    Should Not Contain    ${names}    ${AGENT_NAME}

Check if wazuh is removed correctly
    Use the leader
    ${rc} =    Execute Command    remove-module --no-preserve ${module_id}
    ...    return_rc=True  return_stdout=False
    Should Be Equal As Integers    ${rc}  0
    Use the install node
    ${rc} =    Execute Command    firewall-cmd --list-services | grep -q ${module_id}
    ...    return_rc=True  return_stdout=False
    Should Not Be Equal As Integers    ${rc}  0
    IF    '${SCENARIO}' == 'update'
        Use the leader
        Execute Command    api-cli run remove-repository --data '{"name":"stephdl"}'
    END

Remove the agent from the node
    Use the install node
    Execute Command    systemctl disable --now wazuh-agent; rpm -e wazuh-agent || apt-get purge -y wazuh-agent; rm -rf /var/ossec /root/install-agent.sh
    Execute Command    sed -i '/${TEST_HOST}/d' /etc/hosts
