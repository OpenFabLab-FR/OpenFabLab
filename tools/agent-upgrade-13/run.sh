#!/bin/bash
# Local tooling only. Do not validly expose the Docker socket to the web app.
set +x
set -euo pipefail
umask 077
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
refuse(){ printf 'AGENT_TRANSITION_REFUSED=%s\n' "$1"; exit 1; }
[[ $(id -u) = 0 && $(uname -s) = Linux ]] || refuse LOCAL_LINUX_ADMINISTRATOR_REQUIRED
[[ $# = 1 || $# = 2 ]] || refuse INVALID_INVOCATION
action=$1
confirm=()
case "$action:$#" in
  check:1|prepare:1) ;;
  activate:2) [[ $2 = SWITCH-AGENT-1.3 ]] || refuse EXPLICIT_AGENT_AUTHORIZATION_REQUIRED; confirm=(--confirm "$2");;
  apply:2) [[ $2 = PREPARE-228-TO-229 ]] || refuse EXPLICIT_AGENT_AUTHORIZATION_REQUIRED; confirm=(--confirm "$2");;
  rollback:2) [[ $2 = RESTORE-AGENT-1.2 ]] || refuse EXPLICIT_AGENT_AUTHORIZATION_REQUIRED; confirm=(--confirm "$2");;
  stable-227:2) [[ $2 = UPGRADE-AGENT-1.3-FROM-2.27 ]] || refuse EXPLICIT_AGENT_AUTHORIZATION_REQUIRED; confirm=(--confirm "$2");;
  stable-227-rollback:2) [[ $2 = RESTORE-AGENT-1.2 ]] || refuse EXPLICIT_AGENT_AUTHORIZATION_REQUIRED; confirm=(--confirm "$2");;
  *) refuse INVALID_INVOCATION;;
esac
kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ -d $kit/payload && -f $kit/payload.json && -f $kit/controller.py && -f $kit/SHA256SUMS ]] || refuse VERIFIED_KIT_REQUIRED
[[ $(stat -c '%u' "$kit") = 0 ]] || refuse UNSAFE_KIT_DIRECTORY
(cd "$kit" && sha256sum -c SHA256SUMS >/dev/null) || refuse KIT_CHECKSUM_MISMATCH
docker_cli=$(command -v docker || printf /var/packages/ContainerManager/target/usr/bin/docker)
[[ -x $docker_cli && -S /var/run/docker.sock ]] || refuse LOCAL_DOCKER_UNAVAILABLE
docker_local(){ env -i PATH="$PATH" "$docker_cli" --host unix:///var/run/docker.sock "$@"; }
agent=openfablab-updater-agent
old_image=$(docker_local inspect --type container -f '{{.Image}}' "$agent" 2>/dev/null) || refuse EXISTING_AGENT_MISSING
[[ $old_image =~ ^sha256:[0-9a-f]{64}$ ]] || refuse EXISTING_AGENT_IMAGE_NOT_PINNED
policy=$(docker_local inspect --type container -f '{{index .Config.Cmd 3}}' "$agent" 2>/dev/null) || refuse EXISTING_POLICY_PATH_UNKNOWN
[[ $policy =~ ^/[A-Za-z0-9_./@-]+/policy\.json$ && $(readlink -f -- "$policy") = "$policy" && -f $policy ]] || refuse EXISTING_POLICY_PATH_UNKNOWN
inspected=$(docker_local inspect --type container -f '{{range .Mounts}}{{println .Source .Destination .Type}}{{end}}' "$agent" 2>/dev/null) || refuse EXISTING_MOUNTS_UNKNOWN
declare -a mounts=()
seen_policy=0
while read -r source target kind; do
    [[ -n $source ]] || continue
    [[ $source =~ ^/[A-Za-z0-9_./@-]+$ && $source = "$target" && $kind = bind ]] || refuse EXISTING_MOUNT_UNEXPECTED
    if [[ $source = /var/run/docker.sock ]]; then continue; fi
    [[ $(readlink -f -- "$source") = "$source" ]] || refuse EXISTING_MOUNT_UNEXPECTED
    [[ -d $source && $source != / ]] || refuse EXISTING_MOUNT_UNEXPECTED
    if [[ $source = "${policy%/policy.json}" ]]; then seen_policy=1; fi
    mounts+=(--mount "type=bind,source=$source,target=$source,readonly")
done <<< "$inspected"
[[ $seen_policy = 1 && ${#mounts[@]} = 12 ]] || refuse EXISTING_MOUNTS_UNKNOWN
docker_local run --rm -i --network none --read-only --cap-drop ALL --cap-add DAC_OVERRIDE --security-opt no-new-privileges \
    --tmpfs /tmp:rw,nosuid,nodev --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock \
    --mount "type=bind,source=$kit,target=/transition,readonly" "${mounts[@]}" \
    --entrypoint python "$old_image" -B /transition/controller.py "$action" --policy "$policy" --old-image "$old_image" "${confirm[@]}"
