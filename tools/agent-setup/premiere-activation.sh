#!/bin/bash
# Single interactive session. No automatic discovery of trusted programs or checksums.
set +x
set -euo pipefail
umask 077
export PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
[[ $# = 0 && -t 0 && -t 1 && "$(id -u)" = 0 && "$(uname -s)" = Linux ]] ||
    { echo "Terminal local administrateur Linux requis. Pour DSM sans terminal, voir README.md."; exit 1; }
kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
echo "Première activation uniquement · OpenFabLab 2.42 déjà démarré, sans agent"
echo "Indiquer les chemins absolus, locaux et canoniques. Ne saisir aucun secret."
read -r -p "ZIP OpenFabLab-2.42.zip : " archive
read -r -p "SHA-256 vérifié séparément : " digest
read -r -p "Dossier de compose.yaml : " project
read -r -p "Dossier hôte des sauvegardes : " backups
read -r -p "Dossier agent privé (state et shared déjà créés) : " agent
read -r -p "Binaire Docker : " docker_cli
read -r -p "Binaire Docker Compose : " compose_cli
read -r -p "Identifiant approuvé de l’image en cours (sha256:…) : " image
step() {
    local mode=$1
    shift
    /bin/bash "$kit/activate.sh" "$archive" "$project" "$backups" "$agent" \
      "$docker_cli" "$compose_cli" "$image" "$mode" "$digest" 2.42 "$@"
}
step --check
read -r -p "Après vérification du rapport, saisir PREPARER pour construire l’agent : " answer
[[ "$answer" = PREPARER ]] || { echo "Arrêt avant construction."; exit 1; }
step --prepare
echo "Après lecture du rapport, contrôler la sauvegarde et prévoir une interruption du service."
read -r -p "Pour autoriser cette activation, recopier AUTHORIZE-LOCAL-AGENT-2.42 : " answer
[[ "$answer" = AUTHORIZE-LOCAL-AGENT-2.42 ]] || { echo "Arrêt avant activation."; exit 1; }
step --install --confirm "$answer"
echo "Vérifier le reçu de succès puis Réglages → Système et sauvegardes → Mises à jour."
