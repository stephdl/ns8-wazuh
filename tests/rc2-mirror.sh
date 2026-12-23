#!/bin/bash

#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

# Serve the Wazuh 5.0.0-rc2 images again, so that release 1.3.4 installs on a test node.
# Docker Hub deleted the rc2 tags, but still gives the images by digest. A registry on the
# loopback address puts the tags back. Podman asks it first, then Docker Hub.
#
#   rc2-mirror.sh up      before the install of 1.3.4
#   rc2-mirror.sh down    after it

set -e

conf=/etc/containers/registries.conf.d/900-rc2-mirror.conf
registry=127.0.0.1:5000

case "$1" in
up)
    podman run -d --replace --name rc2-mirror -p "${registry}:5000" docker.io/library/registry:2.8.3
    while read -r name digest; do
        image="docker.io/wazuh/${name}@${digest}"
        podman pull -q "${image}" </dev/null
        podman push -q --tls-verify=false "${image}" "${registry}/wazuh/${name}:5.0.0-rc2" </dev/null
        podman rmi "${image}" </dev/null
    done <<'IMAGES'
wazuh-manager sha256:a20c0323016f757543293dab8adaf8ac0ba497301b070ce8e253436b7d3b5d28
wazuh-indexer sha256:ee3950aeb755eca4042cdbc701562de8c5307f0d37f0ebea147f0d6ca5c8e4b5
wazuh-dashboard sha256:277f74ecc206f135ad220d62f606e4611cd72f116e96efb54ccc88e6ca7022f9
IMAGES
    cat > "${conf}" <<CONF
[[registry]]
prefix = "docker.io/wazuh"
location = "docker.io/wazuh"
[[registry.mirror]]
location = "${registry}/wazuh"
insecure = true
CONF
    ;;
down)
    rm -f "${conf}"
    podman rm -f -v rc2-mirror
    ;;
*)
    echo "Usage: $0 up|down" >&2
    exit 1
    ;;
esac
