#!/bin/sh
# Cerveau sur le serveur : installer, couper (retour à l'ancienne échelle), rallumer.
# À lancer SUR le VPS, dans le dossier du docker-compose. Les fichiers vivent dans le volume
# 4mation-data (/app/data/cerveau dans le conteneur 4mation-api).
#
#   sh cerveau.sh install cerveau_gen_017_20261215.tar.gz   # installe (garde l'ancien en .prec)
#   sh cerveau.sh off        # retour arrière en une commande : l'API reprend les 6 niveaux
#   sh cerveau.sh on         # rallume le cerveau coupé
#   sh cerveau.sh prec       # revient au paquet installé avant le dernier `install`
set -eu
C=4mation-api
D=/app/data
run() { docker exec "$C" sh -c "$1"; }
case "${1:-}" in
  install)
    [ -f "${2:-}" ] || { echo "paquet introuvable : ${2:-}"; exit 1; }
    docker cp "$2" "$C:$D/cerveau_nouveau.tar.gz"
    run "set -e; rm -rf $D/cerveau_nouveau; mkdir $D/cerveau_nouveau; tar -xzf $D/cerveau_nouveau.tar.gz -C $D/cerveau_nouveau; rm $D/cerveau_nouveau.tar.gz; \
         rm -rf $D/cerveau.prec; [ -d $D/cerveau ] && mv $D/cerveau $D/cerveau.prec || true; rm -rf $D/cerveau.off; mv $D/cerveau_nouveau $D/cerveau"
    ;;
  off)  run "[ -d $D/cerveau ] && mv $D/cerveau $D/cerveau.off" ;;
  on)   run "[ -d $D/cerveau.off ] && mv $D/cerveau.off $D/cerveau" ;;
  prec) run "[ -d $D/cerveau.prec ] && rm -rf $D/cerveau && mv $D/cerveau.prec $D/cerveau" ;;
  *) echo "usage : sh cerveau.sh install <paquet.tar.gz> | off | on | prec"; exit 1 ;;
esac
docker restart "$C" >/dev/null && echo "API redémarrée ($1)."
