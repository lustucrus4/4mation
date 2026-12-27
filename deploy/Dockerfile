# Image de 4mation, la même pour l'API, le temps réel et le solveur. Le code, le site et les
# paquets Python y sont figés : un conteneur qui redémarre ne va plus rien chercher sur GitHub.
# deploy/deployer.sh en construit une par version.
FROM python:3.12.16-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp
WORKDIR /app

COPY deploy/paquets.txt ./
RUN pip install --no-cache-dir --root-user-action=ignore -r paquets.txt

COPY api ./api
COPY script ./script
COPY 4mation_dashboard_deploy /site
COPY deploy/demarrer.sh /usr/local/bin/demarrer

RUN useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin quatre \
    && mkdir data && chown quatre data
USER quatre
ENTRYPOINT ["sh", "/usr/local/bin/demarrer"]
