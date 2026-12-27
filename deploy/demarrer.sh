#!/bin/sh
# Point d'entrée de l'image 4mation : le premier mot choisit le service (docker-compose.vps.yml).
set -eu
umask 027
cd /app

case "${1:-}" in
  api)
    python -c "from api.services.postgres import is_configured, init_schema; import sys; sys.exit(0 if (not is_configured() or init_schema()) else 1)"
    [ -f "$TABLEBASE_DB_PATH" ] || python script/solver/seed_initial_tablebase.py --db "$TABLEBASE_DB_PATH"
    exec gunicorn -c api/gunicorn_config.py --bind 0.0.0.0:8097 api.app:app
    ;;
  temps-reel)
    exec python api/realtime_server.py --host 0.0.0.0 --port 8098
    ;;
  file)
    exec python script/solver/work_queue_filler.py \
      --db "$TABLEBASE_DB_PATH" --max-empty 12 --batch 5000 --sleep 0 --min-pending 10000
    ;;
  solveur)
    while true; do
      echo "Workers solveur — $(date -u +%Y-%m-%dT%H:%M:%SZ)"
      python script/solver/distributed_worker.py \
        --api-url "$SOLVER_API_URL" \
        --workers "$SOLVER_WORKERS" \
        --claim-batch "$SOLVER_CLAIM_BATCH" \
        --solve-threads "$SOLVER_SOLVE_THREADS" \
        --position-timeout 30 \
      || echo "Worker arrêté — redémarrage dans 2 s"
      sleep 2
    done
    ;;
  *)
    exec "$@"
    ;;
esac
