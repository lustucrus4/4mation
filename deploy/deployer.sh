#!/bin/sh
# Met 4mation à jour sur le serveur : construit une image à partir de GitHub, remplace les
# conteneurs, puis le site. Si l'API ne répond pas ensuite, la version d'avant revient toute seule.
#
#   sh deployer.sh              la dernière version de master
#   sh deployer.sh <version>    une branche, une étiquette, ou un commit donné en entier
#   sh deployer.sh retour       la version d'avant
#
# À installer à côté de docker-compose.yml et de .env.
set -eu
umask 022  # les fichiers copiés dans l'image et le site doivent rester lisibles par tous
cd "$(dirname "$(readlink -f "$0")")"

depot=https://github.com/lustucrus4/4mation.git
site=/var/www/4mation
version=${1:-master}

image_existe() { docker image inspect "$1" >/dev/null 2>&1; }

# Le site est dans l'image : il change en même temps que l'API, et revient avec elle.
publier_site() {
  rm -rf "$site.nouveau"
  mkdir -p "$site.nouveau"
  docker run --rm --network none --entrypoint tar 4mation:production -C /site -cf - . |
    tar -xf - -C "$site.nouveau" --no-same-owner
  [ -s "$site.nouveau/index.html" ]
  rm -rf "$site.avant"
  [ ! -d "$site" ] || mv "$site" "$site.avant"
  mv "$site.nouveau" "$site"
}

demarres() { docker compose ps -aq | sort | xargs docker inspect -f '{{.State.StartedAt}}'; }

# L'API et le temps réel répondent avant trois minutes, puis tiennent vingt secondes sans redémarrer.
# Jusqu'au 29/12/2026, /api/health comptait toutes les positions de la base : « retour » vers une version
# d'avant peut encore demander vingt secondes par réponse.
repond() {
  limite=$(($(date +%s) + 180))
  until curl -fsS -m 60 -o /dev/null http://127.0.0.1:8097/api/health 2>/dev/null &&
        curl -fsS -m 5 -o /dev/null 'http://127.0.0.1:8098/socket.io/?EIO=4&transport=polling' 2>/dev/null; do
    [ "$(date +%s)" -lt "$limite" ] || return 1
    sleep 2
  done
  depuis=$(demarres)
  sleep 20
  [ "$(demarres)" = "$depuis" ]
}

mettre_en_service() { docker compose up -d --remove-orphans; }

if [ "$version" = retour ]; then
  image_existe 4mation:precedente || { echo "Aucune image d'avant sur ce serveur." >&2; exit 1; }
  docker tag 4mation:production 4mation:abandonnee
  docker tag 4mation:precedente 4mation:production
  mettre_en_service
  repond || { echo "La version d'avant ne répond pas non plus." >&2; exit 1; }
  publier_site
  echo "Version d'avant remise en service."
  exit
fi

[ -d source/.git ] || git init -q source
git -C source fetch -q --depth 1 "$depot" "$version"
git -C source checkout -q --force --detach FETCH_HEAD
commit=$(git -C source rev-parse --short=7 HEAD)

echo "Construction de l'image du commit $commit"
docker build -q -t "4mation:$commit" -f source/deploy/Dockerfile \
  --label "org.opencontainers.image.revision=$commit" source

nouvelle=$(docker image inspect -f '{{.Id}}' "4mation:$commit")
if image_existe 4mation:production &&
   [ "$(docker image inspect -f '{{.Id}}' 4mation:production)" != "$nouvelle" ]; then
  docker tag 4mation:production 4mation:precedente
fi
docker tag "4mation:$commit" 4mation:production
mettre_en_service

if ! repond; then
  echo "La version $commit ne répond pas. Derniers messages :" >&2
  docker compose logs --no-color --tail 15 >&2 || true
  if image_existe 4mation:precedente; then
    docker tag 4mation:precedente 4mation:production
    mettre_en_service
    echo "La version d'avant est revenue." >&2
  fi
  exit 1
fi
publier_site

# Ne reste que l'image en service et celle d'avant.
avant=$(docker image inspect -f '{{.Id}}' 4mation:precedente 2>/dev/null || true)
# Un conteneur jamais démarré retient l'image d'avant : le nettoyage de nuit du serveur (docker image
# prune) l'effacerait sinon, et « retour » ne trouverait plus rien.
docker rm 4mation-avant >/dev/null 2>&1 || true
[ -z "$avant" ] || docker create --name 4mation-avant 4mation:precedente true >/dev/null
docker image ls 4mation --no-trunc --format '{{.ID}} {{.Tag}}' | while read -r id etiquette; do
  if [ "$id" != "$nouvelle" ] && [ "$id" != "$avant" ]; then
    docker rmi "4mation:$etiquette" >/dev/null || true
  fi
done
echo "4mation est au commit $commit."
