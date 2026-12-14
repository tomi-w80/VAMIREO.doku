#!/usr/bin/env bash
# Probelauf mit Demodaten: Übernahme aus VAMIREO 0.37.5, Prüfung der Sperre in der Quelle, danach
# Sicherung, Neuinstallation mit erstem Konto und Wiederherstellung – alles über die
# Betriebsskripte in scripts/ (HL-301 … HL-308, HL-507, HL-702).
#
#   e2e/uebernahme/probelauf.sh simuliert           Quelle: VAMIREO.doku mit Migrationsstand 0042
#                                                   (gleiches doku-Schema wie 0.37.5; CI)
#   e2e/uebernahme/probelauf.sh echt <VAMIREO-dir>  Quelle: Arbeitskopie von VAMIREO 0.37.5
#
# Voraussetzungen: Abbilder vamireo-doku-api und vamireo-doku-proxy sind gebaut, es läuft noch
# keine Instanz. Ziel ist der Teststapel (compose.test.yaml, Port 8090). Nur synthetische Daten
# (seed-demo); das Protokoll enthält nur Zahlen und Prüfsummen.
# Befehle in einfachen Anführungszeichen laufen bewusst erst im Container:
# shellcheck disable=SC2016
set -euo pipefail
cd "$(dirname "$0")/../.."
HERE=e2e/uebernahme
MODE="${1:-}"

export DOKU_COMPOSE_FILES="compose.yaml compose.test.yaml" DOKU_BUILD=0 DOKU_SERVICES="db api proxy"
export DOKU_BACKUP_DIR="${DOKU_BACKUP_DIR:-$PWD/backups}"
ENV_FILE="${DOKU_ENV_FILE:-.env}"
URL=http://127.0.0.1:8090
SUMMARY="${GITHUB_STEP_SUMMARY:-/dev/null}"
WORK="$(mktemp -d)"
T=(docker compose -f compose.yaml -f compose.test.yaml --env-file "$ENV_FILE")

step() { printf '\n==> %s\n' "$*"; }
fail() { printf 'FEHLER: %s\n' "$*" >&2; exit 1; }
timed() {  # Bezeichnung Befehl … – misst die Dauer für die Zusammenfassung (TA-B06)
  local label="$1" start=$SECONDS; shift
  "$@"
  printf '| %s | %s s |\n' "$label" "$((SECONDS - start))" >> "$WORK/dauer.md"
}

case "$MODE" in
  simuliert)
    # Eigene Netze und eigener Port, damit Quelle und Ziel nebeneinander laufen
    QENV="$WORK/quelle.env"
    cp .env.example "$QENV"
    {
      echo "LH_SECRET_KEY=$(openssl rand -hex 32)"
      echo "POSTGRES_PASSWORD=$(openssl rand -hex 16)"
      echo "DOKU_PORT=8091"
      echo "DOKU_INTERN_SUBNET=172.30.81.0/24"
      echo "DOKU_PROXY_IP=172.30.81.10"
      echo "DOKU_EDGE_SUBNET=172.30.82.0/24"
      echo "UPSTREAM_PROXIES=172.30.82.1"
    } >> "$QENV"
    docker tag vamireo-doku-api quelle-api
    Q=(docker compose -p quelle -f compose.yaml -f compose.test.yaml --env-file "$QENV")
    SOURCE_ARGS=()
    export QUELLE_COMPOSE="${Q[*]}"
    ;;
  echt)
    SRC="$(cd "${2:?Pfad zur Arbeitskopie von VAMIREO 0.37.5 fehlt}" && pwd)"
    if [ ! -f "$SRC/infra/.env" ]; then
      sed -e "s|^LH_SECRET_KEY=.*|LH_SECRET_KEY=$(openssl rand -hex 32)|" \
          -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 16)|" \
          -e "s|^LH_MALWARE_SCAN=.*|LH_MALWARE_SCAN=disabled|" \
          -e "s|^LH_SPEECH=.*|LH_SPEECH=disabled|" "$SRC/infra/example.env" > "$SRC/infra/.env"
      chmod 600 "$SRC/infra/.env"
    fi
    Q=(docker compose --project-directory "$SRC/infra" -f "$SRC/infra/compose.yaml" --env-file "$SRC/infra/.env")
    SOURCE_ARGS=(--quelle "$SRC")
    ;;
  *) sed -n '2,11p' "$0"; exit 2 ;;
esac

cleanup() {
  "${Q[@]}" down -v >/dev/null 2>&1 || true
  [ "$MODE" != simuliert ] || docker rmi quelle-api >/dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

q_psql() { "${Q[@]}" exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -q -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@"' sh "$@"; }

step "Quelle ($MODE) starten und mit Demodaten befüllen"
if [ "$MODE" = echt ] && [ "${QUELLE_BUILD:-1}" != 0 ]; then
  "${Q[@]}" up -d --build --wait --wait-timeout 600 db api
else
  "${Q[@]}" up -d --no-build --wait --wait-timeout 600 db api
fi
"${Q[@]}" exec -T api python -m app.cli seed-demo > /dev/null
"${Q[@]}" exec -T api python - anhang < "$HERE/probelauf.py"
q_psql < "$HERE/quelle_erp.sql"
[ "$MODE" != simuliert ] || q_psql -c "UPDATE alembic_version SET version_num = '0042'"

step "Ziel installieren"
timed "Installation" scripts/install --url "$URL"

step "Ausfuhr aus der Quelle (HL-302)"
timed "Ausfuhr" scripts/export-from-vamireo "${SOURCE_ARGS[@]}" --ziel "$WORK/uebergabe.tar.gpg"
mkdir "$WORK/kopie"
cp "$WORK/uebergabe.tar.gpg" "$WORK/uebergabe.tar.gpg.sha256" "$WORK/kopie/"

step "Übernahme ins Ziel (HL-303 … HL-306)"
timed "Übernahme" scripts/import-from-vamireo "$WORK/uebergabe.tar.gpg"
[ ! -e "$WORK/uebergabe.tar.gpg" ] || fail "Übergabedatei wurde nicht gelöscht (HL-308)."

step "Prüfung nach der Übernahme (HL-307)"
"${T[@]}" exec -T api python - pruefen < "$HERE/probelauf.py"

step "Zweite Übernahme in ein befülltes Ziel wird abgewiesen"
if scripts/import-from-vamireo "$WORK/kopie/uebergabe.tar.gpg"; then
  fail "zweite Übernahme wurde nicht abgewiesen."
fi
[ -e "$WORK/kopie/uebergabe.tar.gpg" ] || fail "Übergabedatei nach Abbruch gelöscht."

step "Sperre von doku in der Quelle prüfen (HL-702)"
set +e
scripts/check-vamireo-sperre "${SOURCE_ARGS[@]}"
rc=$?
set -e
[ "$rc" -eq 1 ] || fail "Prüfung der Sperre meldet vor dem Entzug der Rollen $rc statt 1."
# Entzug der doku-Rollen wie unter sys → Benutzer; ERP- und project-Rollen bleiben
other_roles="SELECT count(*) FROM user_roles WHERE role NOT IN ('staff', 'lead', 'org_admin', 'auditor')"
before="$(q_psql -tA -c "$other_roles")"
q_psql -c "DELETE FROM user_roles WHERE role IN ('staff', 'lead', 'org_admin', 'auditor')"
scripts/check-vamireo-sperre "${SOURCE_ARGS[@]}" || fail "Sperre wird trotz entzogener Rollen nicht erkannt."
[ "$(q_psql -tA -c "$other_roles")" = "$before" ] || fail "Andere Rollen in der Quelle wurden verändert."

step "Sicherung (HL-507)"
timed "Sicherung" scripts/backup
# shellcheck disable=SC2012  # Dateinamen erzeugt scripts/backup selbst
backup="$(ls -t "$DOKU_BACKUP_DIR"/*.tar.gpg | head -1)"

step "Neuinstallation ohne Daten, dann Wiederherstellung"
scripts/uninstall --alles --ja
scripts/install --url "$URL"
# Inbetriebnahme mit leerer Datenbank (Nr. 75): erstes Konto anlegen
timed "Erstes Konto" scripts/create-admin probe.admin --name "Probe Administration" > /dev/null
[ "$("${T[@]}" exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tA -c "SELECT count(*) FROM users"')" = 1 ] \
  || fail "Leere Installation hat nicht genau ein Konto."

step "Startprüfung meldet Fehler in .env verständlich (HL-507)"
cp "$ENV_FILE" "$WORK/env.richtig"
# Falsches Datenbank-Passwort: Die Datenbank behält das Passwort vom ersten Start
sed -i 's/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=probelaufFalsch4711/' "$ENV_FILE"
if scripts/install > "$WORK/start.log" 2>&1; then
  fail "Installation mit falschem Datenbank-Passwort wurde nicht abgebrochen."
fi
grep -q "lehnt das Passwort aus .env ab" "$WORK/start.log" \
  || { cat "$WORK/start.log"; fail "Keine verständliche Meldung zum Datenbank-Passwort."; }
! grep -q "probelaufFalsch4711" "$WORK/start.log" || fail "Passwort erscheint in der Ausgabe."
# Unerlaubter Auswahlwert
cp "$WORK/env.richtig" "$ENV_FILE"
sed -i 's/^LH_MAIL=.*/LH_MAIL=enable/' "$ENV_FILE"
if scripts/install > "$WORK/start.log" 2>&1; then
  fail "Installation mit LH_MAIL=enable wurde nicht abgebrochen."
fi
grep -q 'LH_MAIL: „enable“ ist nicht erlaubt' "$WORK/start.log" \
  || { cat "$WORK/start.log"; fail "Keine verständliche Meldung zu LH_MAIL."; }
cp "$WORK/env.richtig" "$ENV_FILE"
scripts/install > /dev/null

timed "Wiederherstellung" scripts/restore "$backup" --ja
"${T[@]}" exec -T api python - pruefen < "$HERE/probelauf.py"

step "Update legt neue Dateien für die Container lesbar an (0.5.3)"
# lib.sh setzt umask 077; bis 0.5.2 holte scripts/update den neuen Stand damit nur für root
# lesbar, und die API startete nicht mehr. Geprüft mit einem Update auf einen eigens angelegten
# Stand, in dem sich eine ausführbare und eine normale Datei ändern. Nur in der CI, weil dafür
# vorübergehend ein Commit und ein Tag entstehen und die Arbeitskopie sauber sein muss.
if [ "${CI:-}" = true ]; then
  alt="$(git rev-parse HEAD)"
  tag=v99.0.0-probelauf
  idx="$WORK/index"
  GIT_INDEX_FILE="$idx" git read-tree HEAD
  for f in backend/docker-entrypoint.sh README.md; do
    blob="$( { cat "$f"; echo "# Probelauf Update"; } | git hash-object -w --stdin)"
    GIT_INDEX_FILE="$idx" git update-index --cacheinfo "$(git ls-files -s "$f" | cut -d' ' -f1),$blob,$f"
  done
  neu="$(GIT_AUTHOR_NAME=Probelauf GIT_AUTHOR_EMAIL=probelauf@example.invalid \
    GIT_COMMITTER_NAME=Probelauf GIT_COMMITTER_EMAIL=probelauf@example.invalid \
    git commit-tree "$(GIT_INDEX_FILE="$idx" git write-tree)" -p "$alt" -m "Probelauf: Update")"
  git tag "$tag" "$neu"
  if ! scripts/update "$tag" --ohne-sicherung > "$WORK/update.log" 2>&1; then
    cat "$WORK/update.log"; fail "Update auf einen neuen Stand ist gescheitert."
  fi
  rechte="$(stat -c '%a' backend/docker-entrypoint.sh README.md | tr '\n' ' ')"
  git checkout --quiet "$alt"
  git tag -d "$tag" > /dev/null
  [ "$rechte" = "755 644 " ] || fail "Update legt Dateien mit den Rechten $rechte an (erwartet: 755 644)."
else
  echo "übersprungen – nur in der CI"
fi

{
  echo "### Probelauf Übernahme und Sicherung ($MODE)"
  echo
  echo "| Schritt | Dauer |"
  echo "|---|---|"
  cat "$WORK/dauer.md"
  echo
  echo "Sicherung: $(du -h "$backup" | cut -f1)"
} | tee -a "$SUMMARY"
step "Probelauf ohne Fehler beendet."
