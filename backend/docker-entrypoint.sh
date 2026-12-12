#!/bin/sh
set -eu
echo "Datenbankmigration wird ausgeführt ..."
alembic upgrade head
exec "$@"
