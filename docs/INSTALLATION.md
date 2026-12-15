# Installation von VAMIREO.doku hinter nginx

Diese Anleitung richtet VAMIREO.doku als **eigenständige Anwendung** unter eigener Domain ein. TLS
beendet der vorhandene **nginx der Einrichtung**; dahinter läuft VAMIREO.doku mit Docker Compose
und genau einem Port (HL-501 bis HL-509). VAMIREO (mit VAMIREO.erp) kann auf demselben Host
weiterlaufen: eigener Projektname `vamireo-doku`, eigene Netze, Volumes und ein anderer Port.

> **Testdaten:** Bis Version 1.0.0 nur **synthetische** Klientendaten verwenden
> (z. B. „Monika Meyer“, Kundennummer `0815`). Vor echten Daten muss die
> [Checkliste vor echten Daten](#checkliste-vor-echten-daten) erledigt sein; was noch offen ist,
> steht in `docs/ENTWICKLUNGSPLAN.md` unter „Offen“.

Platzhalter in dieser Anleitung – durch eure Werte ersetzen:

| Platzhalter | Bedeutung | Beispiel |
|---|---|---|
| `DOMAIN` | Adresse von VAMIREO.doku | `doku.vamireo.meine-lebenshilfe.cloud` |
| `HOST-IP` | feste IP-Adresse des Docker-Hosts | `192.168.10.20` |

## 1. Voraussetzungen

| Einstellung | Wert |
|---|---|
| Betriebssystem | Debian 12 oder Ubuntu Server 24.04 LTS, mit Docker Engine und Compose-Plugin |
| CPU | **4 vCPU** (Spracherkennung rechnet auf der CPU) |
| RAM | **8 GB** nur für VAMIREO.doku (Virenscanner ca. 1,5 GB, Spracherkennung ca. 1–2 GB). Läuft VAMIREO auf demselben Host weiter, entsprechend mehr. |
| Festplatte | 40 GB frei |
| DNS | `DOMAIN` als **A-Record** auf die Adresse des nginx – **kein CNAME** (für die spätere Kerberos-Anmeldung, Abschnitt 15) |
| Zertifikat | gültiges TLS-Zertifikat für `DOMAIN` im nginx |

Ausgehend braucht der Host: Paketquellen, GitHub (Code), PyPI und npm (beim Bauen),
`database.clamav.net` (Virensignaturen) und – nur beim Bauen – `huggingface.co` samt
Download-Servern `*.hf.co` (Sprachmodell, ADR 0005). Zur Laufzeit gehen ausgehende Verbindungen
nur von `api` und `worker` über das eigene Netz `egress` (SMTP, AD, WhatsApp falls eingeschaltet).

## 2. Code holen (fester Versionsstand)

Das Repository ist privat. Für den Server einen **Deploy Key** (nur Lesen) verwenden:

```bash
ssh-keygen -t ed25519 -N "" -f /root/.ssh/vamireo_doku_deploy -C "vamireo-doku-server"
cat /root/.ssh/vamireo_doku_deploy.pub
```

Den Schlüssel auf GitHub eintragen: Repository `tomi-w80/VAMIREO.doku` → *Settings → Deploy keys →
Add deploy key* (ohne Schreibrecht). Dann in `/root/.ssh/config` ergänzen:

```
Host github-vamireo-doku
  HostName github.com
  User git
  IdentityFile /root/.ssh/vamireo_doku_deploy
```

```bash
mkdir -p /docker && git clone github-vamireo-doku:tomi-w80/VAMIREO.doku.git /docker/vamireo-doku
cd /docker/vamireo-doku && git tag -l 'v*'
git checkout vX.Y.Z
```

Installiert wird immer ein **Release-Tag** (`vX.Y.Z`), nie ein beliebiger Zwischenstand –
`git tag -l 'v*'` zeigt die vorhandenen, für `vX.Y.Z` den neuesten einsetzen. Tags heißen immer
mit vorangestelltem `v` (HL-007): `scripts/update` (Abschnitt 8) nimmt nur Tags in dieser Form an.

## 3. Konfiguration

```bash
cd /docker/vamireo-doku
scripts/install --url https://DOMAIN --nur-konfiguration
nano .env
```

`scripts/install` legt `.env` aus `.env.example` an (nur für root lesbar), trägt die Adresse ein
und erzeugt Sitzungsschlüssel und Datenbankpasswort. Außerdem erzeugt es die Passphrase für die
Sicherungen in `secrets/backup-passphrase` (Abschnitt 9). Vorhandene Dateien überschreibt es nie.
Mit `--nur-konfiguration` startet es noch nichts, damit `.env` vorher geprüft werden kann.
Benötigt werden auf dem Server `docker` mit Compose-Plugin, `openssl` und `gpg`.

In `.env` setzen bzw. prüfen:

| Variable | Wert | Hinweis |
|---|---|---|
| `LH_PUBLIC_URL` | `https://DOMAIN` | **die einzige Stelle mit der Domain** (HL-505): Links in E-Mails und erlaubte Herkunft für ändernde Anfragen |
| `LH_ENVIRONMENT` | `production` | aktiviert die Sicherheitsprüfungen beim Start |
| `LH_ENABLE_API_DOCS` | `false` | |
| `LH_COOKIE_SECURE` | `true` | Zugriff nur über HTTPS |
| `LH_MALWARE_SCAN` | `clamav` | Pflicht im Betrieb |
| `LH_SPEECH` | `whisper` | Spracherfassung über den eigenen Server; `disabled` schaltet sie ab |
| `DOKU_BIND` | `127.0.0.1` | nginx auf demselben Host; läuft er auf einem anderen Rechner: `HOST-IP` und den Port per Firewall nur für den nginx freigeben |
| `DOKU_PORT` | `8090` | der einzige veröffentlichte Port (HL-502); VAMIREO nutzt 8080 |
| `UPSTREAM_PROXIES` | `172.30.72.1` | Adresse, unter der der nginx im Proxy-Container ankommt: bei nginx auf demselben Host das Gateway des Netzes `edge`, sonst die IP des nginx |
| `DOKU_INTERN_SUBNET`, `DOKU_PROXY_IP`, `DOKU_EDGE_SUBNET` | Standard lassen | nur ändern, wenn die Netze mit vorhandenen kollidieren |

**Netze prüfen, wenn VAMIREO oder andere Anwendungen schon auf dem Host laufen:** Docker vergibt
Netzen ohne feste Adresse automatisch ein freies Netz aus 172.17.0.0/16 bis 172.31.0.0/16. Belegt
eine andere Anwendung bereits 172.30.0.0/16, bricht der Start mit „Pool overlaps with other one on
this address space“ ab. Die belegten Netze zeigt:

```bash
docker network inspect $(docker network ls -q) --format '{{.Name}} {{range .IPAM.Config}}{{.Subnet}} {{end}}'
```

Dann in `.env` zwei freie /24-Netze eintragen und `DOKU_PROXY_IP` (eine Adresse im internen Netz)
sowie `UPSTREAM_PROXIES` (das Gateway des Netzes `edge`, also die `.1`) passend ändern.

Die API startet im Betrieb **nicht**, wenn Geheimnisse Platzhalter sind, die Virenprüfung aus
oder `LH_COOKIE_SECURE=false` ist. `.env` enthält die Zugangsdaten der Datenbank – nie ins Git,
aber **mitsichern**.

## 4. Starten

```bash
cd /docker/vamireo-doku
scripts/install
```

Das Skript baut die Images, startet alle Dienste und wartet, bis sie bereit sind. Der erste Start
dauert einige Minuten: Images bauen, Datenbank anlegen (Grundmigration), Virensignaturen laden.
Bis `clamav` „healthy“ ist, lehnt VAMIREO.doku Datei-Uploads ab – das ist gewollt.

Vor dem Start prüft das Skript `.env` und die Anmeldung an der Datenbank (**Startprüfung**). Bei
einem Fehler startet es nichts und nennt die Ursache, z. B. `LH_MAIL: „enable“ ist nicht erlaubt.
Erlaubt: disabled, smtp oder memory.` Passwörter und Schlüssel erscheinen dabei nie. Die API
prüft `.env` bei jedem Start ebenso; die Meldung steht dann in
`docker compose --env-file .env logs api`.

**Änderungen an `.env` übernehmen:** `scripts/install` erneut aufrufen (ohne Angaben). `.env` bleibt
unverändert, nur Container mit geänderten Einstellungen werden neu erzeugt; Daten bleiben erhalten.

**„Die Datenbank lehnt das Passwort aus .env ab“:** Die Datenbank behält das Passwort vom ersten
Start (`POSTGRES_PASSWORD`). Wurde `.env` danach neu angelegt oder das Passwort geändert, passt es
nicht mehr. Das frühere Passwort wieder eintragen – oder, **nur bei einer Probeinstallation ohne
Daten**, mit `scripts/uninstall --alles --ja` und `scripts/install` neu beginnen.

Kurztest auf dem Host:

```bash
curl -s http://127.0.0.1:8090/api/health/ready
```

## 5. Ersten Administrator anlegen

Bei der Inbetriebnahme mit leerer Datenbank (vorgesehen, Abschnitt 16.1) ist dies das erste
Konto. **Nur bei einer Übernahme aus VAMIREO (Abschnitt 16.2) entfällt der Schritt:** Dann kommen
alle Konten mit ihren Passwörtern mit, und die Übernahme setzt eine Datenbank ohne doku-Daten voraus.

```bash
scripts/create-admin vorname.nachname --name "Vorname Nachname"
```

Das Konto erhält nur die Rolle **Systemadministration** (TA-A04). Das Skript zeigt ein
**Startpasswort** einmal an (`Startpasswort (wird nur jetzt angezeigt): …`); es steht nirgends sonst.
Bei der ersten Anmeldung vergibt die Person ein eigenes Passwort und richtet die
**Zwei-Faktor-Anmeldung** mit einer Authenticator-App ein (HL-401). Wer auch fachlich arbeitet,
bekommt dafür ein zweites Konto, das die Systemadministration unter sys → Benutzer anlegt.

## 6. nginx der Einrichtung eintragen

Der nginx beendet TLS und leitet an den Proxy-Container weiter. Damit Anmeldesperre und Protokoll
die echte Client-Adresse sehen, setzt er `X-Forwarded-For`. Der Proxy-Container glaubt diesem
Header nur von `UPSTREAM_PROXIES`, die API nur vom Proxy-Container (HL-504).

**Sicherheits-Header nur an einer Stelle (HL-503):** `Content-Security-Policy`,
`Permissions-Policy`, `X-Frame-Options`, `X-Content-Type-Options` und `Referrer-Policy` setzt der
Proxy-Container – im nginx der Einrichtung **nicht** noch einmal setzen. **HSTS** setzt nur der
nginx der Einrichtung, weil nur er HTTPS spricht; der Proxy-Container sendet kein HSTS.

Beispielkonfiguration (`/etc/nginx/sites-available/vamireo-doku`). Sie wurde mit nginx 1.27 vor
VAMIREO.doku 0.1.0 geprüft: HSTS und CSP kommen je genau einmal an, ein vom Browser gefälschter
`X-Forwarded-For` umgeht die Anmeldesperre nicht.

```nginx
server {
    listen 80;
    server_name DOMAIN;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name DOMAIN;

    ssl_certificate     /etc/ssl/DOMAIN/fullchain.pem;
    ssl_certificate_key /etc/ssl/DOMAIN/privkey.pem;

    # HSTS nur hier (HL-503); alle übrigen Sicherheits-Header setzt VAMIREO.doku selbst
    add_header Strict-Transport-Security "max-age=31536000" always;

    # Anhänge und Dokumente bis 25 MB, Fotos bis 10 MB, Diktate – 30 MB lassen Luft
    client_max_body_size 30m;

    location / {
        proxy_pass http://127.0.0.1:8090;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        # ERSETZT einen vom Browser mitgeschickten Header – die Anmeldesperre bleibt wirksam
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        # Spracherkennung und PDF-Berichte brauchen bis zu 120 s
        proxy_read_timeout 180s;
        proxy_send_timeout 180s;
        # nichts zwischenspeichern – sonst sehen Benutzer nach Updates die alte Oberfläche
        proxy_cache off;
    }
}
```

Läuft der nginx auf einem anderen Rechner (eigene VM oder eigener Server), siehe **6.1**. Steht vor
dem nginx noch ein weiterer Proxy, dort bzw. im nginx `real_ip` einrichten.

Danach:

```bash
nginx -t && systemctl reload nginx
curl -sI https://DOMAIN/ | grep -i -E 'strict-transport|content-security'
```

Beide Header müssen **genau einmal** erscheinen. Dann im Browser `https://DOMAIN` aufrufen und mit
dem Admin-Konto anmelden.

### 6.1 nginx auf einem eigenen Server

Beispiel: nginx auf `192.0.2.2`, VAMIREO.doku auf `192.0.2.3` (eigene Adressen einsetzen). Mit der
Standardeinstellung `DOKU_BIND=127.0.0.1` ist VAMIREO.doku nur auf seinem eigenen Server erreichbar –
der nginx bekommt dann **502 Bad Gateway**.

1. In `.env` von VAMIREO.doku:

   ```
   DOKU_BIND=192.0.2.3
   UPSTREAM_PROXIES=192.0.2.2
   ```

   `UPSTREAM_PROXIES` ist die Adresse des nginx: Nur von ihm übernimmt VAMIREO.doku die echte
   Client-Adresse (`X-Forwarded-For`) für Anmeldesperre und Protokoll. Danach `scripts/install`.
2. Vom nginx-Server aus prüfen: `curl -s http://192.0.2.3:8090/api/health/ready` ergibt
   `{"status":"ok"}`.
3. Im nginx `proxy_pass http://192.0.2.3:8090;` eintragen, sonst wie oben; `nginx -t` und neu laden.
4. **Port 8090 nur für den nginx freigeben** – sonst ist die Anwendung im Netz am nginx vorbei ohne
   TLS erreichbar. Docker umgeht dabei `ufw`; zwei Wege:
   - **Firewall der Virtualisierung** (z. B. Proxmox-Firewall der VM): eingehend TCP 8090 nur von
     `192.0.2.2`. Einfach und dauerhaft.
   - **Auf dem Server von VAMIREO.doku** in der Docker-Kette `DOCKER-USER`:

     ```bash
     iptables -I DOCKER-USER -p tcp -m conntrack --ctorigdstport 8090 ! --ctorigsrc 192.0.2.2 -j DROP
     ```

     Wichtig ist `--ctorigsrc` (Absender der **Verbindung**). Eine Regel mit `! -s 192.0.2.2`
     verwirft auch die Antworten der Anwendung – die Oberfläche ist dann nicht mehr erreichbar.
     Kontrolle mit `iptables -L DOCKER-USER -n -v --line-numbers`, eine falsche Regel löschen mit
     `iptables -D DOCKER-USER <Nummer>`. Die Regel gilt bis zum Neustart; dauerhaft z. B. mit
     `iptables-persistent`.

   Prüfen: Von einem anderen Rechner im Netz läuft `curl -m 5 http://192.0.2.3:8090/` ins Leere,
   vom nginx-Server aus klappt Schritt 2 weiterhin.
5. Nach der ersten Anmeldung im Audit-Protokoll prüfen: Dort steht die Adresse des Arbeitsplatzes,
   nicht die des nginx. Sonst stimmt `UPSTREAM_PROXIES` nicht.

## 7. Erste Einrichtung in VAMIREO.doku

Mit dem Konto der Systemadministration (Abschnitt 5):

1. **sys → Organisation:** Name und Logo, Impressum und Datenschutzerklärung.
2. **sys → Anbindungen:** Verzeichnisdienst (Abschnitt 13), Windows-Anmeldung (Abschnitt 15) und
   E-Mail-Versand (Abschnitt 12), soweit genutzt; jeweils mit dem Verbindungstest bzw. einer Testmail.
3. **sys → Einstellungen:** Links zu anderen VAMIREO-Anwendungen (z. B. VAMIREO mit VAMIREO.erp).
4. **sys → Rollen & Rechte:** Startwerte prüfen.
5. **sys → Benutzer:** Konten für die fachliche Arbeit anlegen oder AD-Konten nach der ersten
   Anmeldung Rollen geben. Mindestens ein Konto mit **Organisationsadministration** – getrennt vom
   Konto der Systemadministration (HL-402).

Mit dem Konto der Organisationsadministration, im Reiter **VAMIREO.doku** (die Systemadministration
sieht diesen Reiter nicht, HL-402):

6. **VAMIREO.doku → Kataloge → Fachbereiche**, danach **Klienten & Gruppen → Gruppen &
   Zuordnungen:** Gruppen und Zuordnungen der Mitarbeitenden.
7. **Klienten:** per CSV importieren oder einzeln anlegen. Bis alle Punkte der
   [Checkliste vor echten Daten](#checkliste-vor-echten-daten) erledigt sind, nur **synthetische**
   Testklienten.

Nach einer Übernahme aus VAMIREO (Abschnitt 16.2) sind Organisation, Kataloge, Gruppen, Benutzer
und Klienten schon vorhanden; dann nur prüfen.

## 8. Updates und Rollback

```bash
cd /docker/vamireo-doku
scripts/update vX.Y.Z
```

Das Skript erstellt zuerst eine Sicherung (Abschnitt 9), holt dann den Tag, baut die Images neu und
startet die Dienste. Es bricht ab, wenn die Arbeitskopie lokale Änderungen hat. Die Datenbank wird
beim Start automatisch migriert. Danach unter *Software-Info* prüfen, dass **Version Oberfläche**
und **Version Server** übereinstimmen.

**Update aus 0.5.2 oder älter:** Bis 0.5.2 legte `scripts/update` die geänderten Programmdateien
nur für root lesbar an. Ab 0.5.3 setzen die Images die Rechte selbst, das Update auf 0.5.3 läuft
deshalb normal durch. Startet die API nach einem früheren Update nicht mehr und zeigt
`docker compose --env-file .env logs api` „docker-entrypoint.sh: Permission denied“, die Rechte
der Programmdateien richtigstellen und neu starten (`.env`, `secrets/`, `backups/` und `certs/`
bleiben dabei unverändert):

```bash
chmod -R a+rX backend frontend stt docs assets scripts VERSION CHANGELOG.md README.md
git status --short      # muss leer bleiben
scripts/install
```

**Rollback:** alten Tag auschecken **und** die Sicherung von vor dem Update wiederherstellen:

```bash
git checkout vALT
scripts/restore backups/vamireo-doku-…-vALT.tar.gpg
```

## 9. Datensicherung und Wiederherstellung

**Sichern:**

```bash
cd /docker/vamireo-doku
scripts/backup                 # Standardordner backups/, sonst: scripts/backup /pfad/zum/ordner
```

Eine Sicherung ist **eine** Datei `vamireo-doku-<Zeitpunkt>-v<Version>.tar.gpg` mit einer
Prüfsummendatei `.sha256` daneben. Sie enthält die Datenbank (`pg_dump`) und die gesamte
Dateiablage (Volume `vamireo-doku_files`: Profilfotos, Unterschriftsbilder, Anhänge, Dokumente der
Klientenakte, Organisationslogo). Sie ist mit GnuPG (AES-256) verschlüsselt (ADR 0016); der
Schlüssel ist die Passphrase in `secrets/backup-passphrase`. Am Ende zeigt das Skript Größe, Anzahl
der Dateien, Migrationsstand und Dauer – keine Inhalte.

**Nicht in der Sicherung** und deshalb getrennt aufzubewahren (z. B. im Passwort-Tresor der
Einrichtung):
- `secrets/backup-passphrase` – **ohne sie ist keine Wiederherstellung möglich**,
- `.env` – lässt sich notfalls mit `scripts/install --nur-konfiguration` neu erzeugen; dann
  `LH_PUBLIC_URL` und geänderte Werte wieder eintragen. **Achtung:** Mit `LH_SECRET_KEY` sind die
  Schlüssel der Zwei-Faktor-Anmeldung verschlüsselt. Ein neuer `LH_SECRET_KEY` macht sie
  unlesbar; dann muss jede betroffene Person sie nach `scripts/reset-2fa benutzername` neu
  einrichten. `.env` deshalb mit aufbewahren.

Die Sicherungen gehören zusätzlich auf ein System außerhalb der VM (TA-B06). Eine tägliche
Sicherung per cron, Ausgabe nur Dateiname, Zahlen und Dauer:

```
15 2 * * * cd /docker/vamireo-doku && scripts/backup >> /var/log/vamireo-doku-backup.log 2>&1
```

Alte Sicherungen löscht das Skript nicht; die Aufbewahrungsdauer legt der Betrieb fest.

**Wiederherstellen:**

```bash
scripts/restore backups/vamireo-doku-<Zeitpunkt>-v<Version>.tar.gpg
```

Das Skript prüft Prüfsumme, Passphrase und Inhalt der Sicherung und fragt dann nach dem Wort
`WIEDERHERSTELLEN`. Danach ersetzt es Datenbank **und** Dateiablage vollständig, startet die
Dienste und zeigt Version, Migrationsstand, Anzahl der Dateien und Dauer. Eine Sicherung einer
älteren Version lässt sich in eine neuere einspielen (die Datenbank wird beim Start migriert);
eine Sicherung einer **neueren** Version lehnt das Skript ab.

Die Wiederherstellung wird in der CI bei jeder Änderung geprüft (Job `probelauf`). Zusätzlich
mindestens einmal vor dem Echtbetrieb und danach regelmäßig auf einer Test-VM wiederherstellen und
die Dauer notieren.

**Deinstallieren:** `scripts/uninstall` hält alle Dienste an und entfernt die Container.
`scripts/uninstall --alles` löscht nach Eingabe von `LÖSCHEN` zusätzlich Datenbank und Dateiablage.
`.env`, `secrets/` und `backups/` bleiben in beiden Fällen erhalten.

Die Volumes heißen `vamireo-doku_db-data`, `vamireo-doku_files` und `vamireo-doku_clamav-db` und
sind damit von denen von VAMIREO (`vamireo_…`) getrennt.

## 10. Netze und Dienste

| Dienst | Netze | Zweck |
|---|---|---|
| `proxy` | `edge`, `intern` | nginx mit der Oberfläche; einziger veröffentlichter Port |
| `api` | `intern`, `egress` | Anwendung; führt beim Start die Datenbankmigration aus |
| `worker` | `intern`, `egress` | E-Mail-Warteschlange, Abgleich mit dem AD |
| `db` | `intern` | PostgreSQL 17, ohne Port nach außen |
| `clamav` | `intern`, `updates` | Virenprüfung, Signatur-Updates |
| `stt` | `intern` | Spracherkennung, ohne Internetzugang |

`intern` ist ein internes Netz ohne Internetzugang.

## 11. Mitteilungen per WhatsApp einrichten (optional)

Ohne diese Schritte bleibt der Versand aus (`LH_WHATSAPP=disabled`); Telefonnummern mit Zwecken
lassen sich trotzdem pflegen. Die Bezeichnungen in den Oberflächen von Meta können abweichen.

**Bei Meta (einmalig):**
1. Im Unternehmenskonto ein **WhatsApp-Business-Konto** mit einer eigenen Rufnummer einrichten.
   Die Nummer darf nicht gleichzeitig in der normalen WhatsApp-App genutzt werden.
2. Unter developers.facebook.com eine **App** mit dem Produkt „WhatsApp“ anlegen und mit dem
   WhatsApp-Business-Konto verbinden. Dort steht die **Phone number ID** der Rufnummer.
3. In den Unternehmenseinstellungen einen **Systembenutzer** anlegen und für die App ein
   **dauerhaftes Zugriffstoken** mit den Rechten `whatsapp_business_messaging` und
   `whatsapp_business_management` erzeugen.
4. In den App-Einstellungen („Allgemeines“) das **App-Geheimnis** ablesen.
5. Im **WhatsApp Manager** die gewünschten **Nachrichtenvorlagen** anlegen (Sprache Deutsch,
   Kategorie passend zum Inhalt) und die Freigabe abwarten. Beispiel:
   Name `fahrdienst_ausfall`, Text „Information der Lebenshilfe: Der Fahrdienst fällt heute wegen
   {{1}} aus.“

**Auf dem Server** in `.env`:

| Variable | Wert |
|---|---|
| `LH_WHATSAPP` | `cloud` |
| `LH_WHATSAPP_API_URL` | `https://graph.facebook.com/vXX.0` – Version aus der Meta-Entwicklerkonsole |
| `LH_WHATSAPP_PHONE_NUMBER_ID` | Phone number ID aus Schritt 2 |
| `LH_WHATSAPP_TOKEN` | Zugriffstoken aus Schritt 3 (geheim) |
| `LH_WHATSAPP_APP_SECRET` | App-Geheimnis aus Schritt 4 (geheim) |
| `LH_WHATSAPP_VERIFY_TOKEN` | selbst gewähltes langes Kennwort, z. B. `openssl rand -hex 24` |

Danach übernehmen (mit Startprüfung, Abschnitt 4):

```bash
scripts/install
```

**Zustellstatus (Webhook) bei Meta eintragen:** in der App unter WhatsApp → Konfiguration
- Callback-URL: `https://vamireo.example.internal/api/webhooks/whatsapp` (eure öffentliche Adresse)
- Verify-Token: der Wert von `LH_WHATSAPP_VERIFY_TOKEN`
- Feld `messages` abonnieren

Der Reverse Proxy muss diesen einen Pfad aus dem Internet erreichbar machen. Die Firewall muss
ausgehend `graph.facebook.com` erlauben.

**In VAMIREO:**
1. *Kataloge → Nachrichtenvorlagen:* jede freigegebene Vorlage mit **demselben Namen und Text**
   wie bei Meta anlegen und einem Zweck zuordnen.
2. In der Klientenakte unter *Telefonnummern* die Nummern mit Zwecken und WhatsApp-Freigabe
   pflegen; bei Kontaktpersonen Mobilnummer und WhatsApp-Freigabe eintragen und sie beim
   Klienten als Notfallkontakt kennzeichnen.
3. *Mitteilungen:* Empfängerkreis und Vorlage wählen, Empfänger prüfen, senden. Zum ersten Test
   an die eigene Nummer senden.

## 12. E-Mail-Versand einrichten (optional)

VAMIREO.doku verschickt Zugangsdaten, Begrüßungen und den Hinweis auf neue Versionen über den
**Mailserver der Einrichtung** (ADR 0008, ADR 0018). Dafür braucht es ein Postfach oder ein Relay
(nur Versand nötig). Ohne Einrichtung wird nichts verschickt.

**Empfohlen: Einrichtung in der Anwendung.** Melden Sie sich als Systemadministration an und öffnen
Sie **sys → E-Mail-Versand**:

1. **Mailserver:** Name, Verschlüsselung (STARTTLS, meist Port 587, oder SSL/TLS, meist Port 465),
   Benutzername und Passwort des Postfachs, Absenderadresse, optional Absendername und
   Antwortadresse. **E-Mail-Versand eingeschaltet** ankreuzen und **Speichern**. Das Passwort wird
   verschlüsselt gespeichert (mit `LH_SECRET_KEY`) und nie wieder angezeigt.
2. **Testmail:** eine Adresse eingeben (leer = eigene Adresse aus „Mein Profil“) und **Testmail
   senden**.
3. Adressen der Empfänger: Jede Leitung/Administration trägt sie im eigenen Profil ein, oder die
   Systemadministration ergänzt sie im jeweiligen Konto. Sys → Einstellungen zeigt unter „Hinweis auf
   neue Versionen“, wie viele Empfänger noch keine Adresse haben.

Unter **Weitere Einstellungen** stehen der Zertifikatsname, eine eigene Zertifizierungsstelle (PEM)
und das Zeitlimit.

- **Mailserver über IP-Adresse:** Das Zertifikat des Mailservers ist auf einen Namen ausgestellt,
  nicht auf eine IP-Adresse. Tragen Sie dann den Namen aus dem Zertifikat als **Zertifikatsname** ein.
  Den Namen zeigt:
  `openssl s_client -connect 192.0.2.15:587 -starttls smtp </dev/null 2>/dev/null | openssl x509 -noout -subject -ext subjectAltName`
- **Selbst signiertes Zertifikat** (Aussteller = Inhaber, oft `CN=localhost`): Das Zertifikat des
  Mailservers selbst als Zertifizierungsstelle eintragen und den Namen daraus (z. B. `localhost`)
  als Zertifikatsnamen. Abholen mit
  `openssl s_client -connect 192.0.2.15:25 -starttls smtp </dev/null 2>/dev/null | openssl x509 > mail.pem`
  und den Inhalt von `mail.pem` in das Feld kopieren. Die Zertifizierungsstelle lässt sich nur hier
  in der Anwendung eintragen, nicht in `.env`. Ablaufdatum des Zertifikats im Blick behalten
  (`openssl x509 -in mail.pem -noout -dates`); dauerhaft besser ist ein Zertifikat der eigenen
  Zertifizierungsstelle auf den Namen des Mailservers.
- **Eigene Zertifizierungsstelle:** deren Zertifikat im PEM-Format eintragen. Nur wenn das nicht
  geht und nur im eigenen Netz: **Zertifikat prüfen** ausschalten (weiterhin verschlüsselt, aber
  ohne Prüfung, wer am anderen Ende ist).
- Der Server von VAMIREO.doku muss den Mailserver auf dem gewählten Port erreichen (Firewall).

**Alternativ in `.env`:** Solange in sys → E-Mail-Versand nichts gespeichert ist, gelten die Werte
aus `.env`. Mit dem ersten Speichern in der Anwendung gelten nur noch die dort eingetragenen Werte;
ein Passwort aus `.env` wird dabei übernommen, wenn Sie das Feld leer lassen.

```
LH_MAIL=smtp
LH_SMTP_HOST=mail.example.org
LH_SMTP_PORT=587
LH_SMTP_SECURITY=starttls
LH_SMTP_USER=vamireo@example.org
LH_SMTP_PASSWORD=…
LH_SMTP_TLS_NAME=            # nur bei Zugriff über IP-Adresse
LH_SMTP_TLS_VERIFY=true
LH_MAIL_FROM=VAMIREO.doku <vamireo-doku@example.org>
LH_PUBLIC_URL=https://doku.example.org
```

Danach übernehmen: `scripts/install` (mit Startprüfung, Abschnitt 4). Das Passwort gehört nur in diese Datei,
nicht in einen Chat oder ins Repository.

**Wichtig:** Wird `LH_SECRET_KEY` geändert, lässt sich das in der Anwendung gespeicherte
Mailpasswort nicht mehr lesen. sys → E-Mail-Versand weist darauf hin; geben Sie das Passwort dann
neu ein.

Schlägt die Testmail fehl, nennt die Meldung die Ursache: Zertifikat, Anmeldung, Absenderadresse
(viele Mailserver erlauben nur die Adresse des angemeldeten Postfachs), Port/Verschlüsselung,
Zeitüberschreitung oder Namensauflösung.

**Texte anpassen:** Unter sys → E-Mail-Versand → **Vorlagen** lassen sich Betreff und Text jeder
E-Mail ändern, mit Vorschau. **Standardtext verwenden** stellt den mitgelieferten Text wieder her.

Mit eingerichtetem Versand erhalten **neue Benutzer** ihre Zugangsdaten (Adresse, Benutzername,
Startpasswort, Rollen) automatisch per E-Mail. Damit die Adresse in der E-Mail stimmt, sollte
`LH_PUBLIC_URL` gesetzt sein. Ohne Versand wird das Konto trotzdem angelegt; die Zugangsdaten
übergeben Sie dann persönlich.

Der Hinweis geht beim **ersten Start einer neuen Version** einmalig hinaus. Wird der Versand
erst später eingeschaltet, kommt der nächste Hinweis mit dem nächsten Update. Abschalten lässt er
sich unter **sys → Einstellungen → Hinweis auf neue Versionen**.

**Warteschlange und Worker:** Den Hinweis auf eine neue Version stellt VAMIREO.doku in die
E-Mail-Warteschlange; der Dienst `worker` verschickt ihn und wiederholt bei vorübergehenden
Störungen. Prüfen, ob er läuft:

```bash
docker compose --env-file .env ps worker
```

Unter **sys → E-Mail-Versand → Versandprotokoll** steht, wann der Worker zuletzt gelaufen ist, an
wen welche Aufträge gingen und welche fehlgeschlagen sind oder zur Prüfung stehen (Handbuch,
Kapitel „E-Mail-Versand“). Zugangsdaten
neuer Konten gehen sofort hinaus, nicht über die Warteschlange.

## 13. Anmeldung über das Active Directory einrichten (optional)

Mitglieder einer AD-Gruppe melden sich mit ihrem Windows-Konto an; Rollen und Rechte werden in
VAMIREO vergeben (ADR 0011). VAMIREO.doku liest nur und ändert nichts im AD. Die Verbindung ist immer
verschlüsselt (LDAPS) mit geprüftem Zertifikat – unverschlüsselt ist nicht möglich.

Beispielwerte unten: Domäne `wfb-weddersleben.local`, Domänencontroller `AD01`, Gruppe
`grp_vamireo_benutzer`, Dienstkonto `vamireo`.

### 13.1 Im Active Directory

1. Gruppe `grp_vamireo_benutzer` anlegen und die künftigen Benutzer aufnehmen (Untergruppen zählen mit).
2. Dienstkonto `vamireo` als **normales Domänenkonto ohne Administrationsrechte** anlegen.
   Leserechte im AD hat jedes Domänenkonto bereits. Passwortablauf mit der IT abstimmen – läuft es
   ab, kann sich niemand mehr per AD anmelden (lokale Konten gehen weiter).

### 13.2 LDAPS am Domänencontroller (Port 636)

LDAPS braucht ein Zertifikat am Domänencontroller. Prüfen vom Server von VAMIREO.doku aus:

```bash
openssl s_client -connect ad01.wfb-weddersleben.local:636 -servername ad01.wfb-weddersleben.local </dev/null 2>/dev/null | openssl x509 -noout -subject -enddate
```

Erscheint kein Zertifikat, ist LDAPS nicht eingeschaltet. **Ohne eigene Zertifizierungsstelle**
genügt ein selbst ausgestelltes Zertifikat – Abstimmung mit der IT, Ausführung als Administrator
in PowerShell **auf AD01**:

```powershell
$cert = New-SelfSignedCertificate -DnsName "ad01.wfb-weddersleben.local","ad01" -CertStoreLocation Cert:\LocalMachine\My -NotAfter (Get-Date).AddYears(5)
```

```powershell
Export-Certificate -Cert $cert -FilePath C:\ad01.cer
```

```powershell
Import-Certificate -FilePath C:\ad01.cer -CertStoreLocation Cert:\LocalMachine\Root
```

Danach AD01 neu starten (oder den Dienst „Active Directory-Domänendienste“), damit LDAPS das
Zertifikat verwendet. Langfristig ist eine eigene Zertifizierungsstelle (AD CS) die sauberere Lösung;
VAMIREO funktioniert mit beidem. Das Zertifikat läuft nach 5 Jahren ab – rechtzeitig erneuern.

### 13.3 Zertifikat auf dem Server von VAMIREO.doku ablegen

Die Datei `C:\ad01.cer` (nur der **öffentliche** Teil) auf den Server von VAMIREO.doku kopieren und umwandeln:

```bash
cd /docker/vamireo-doku && openssl x509 -inform der -in ad01.cer -out certs/ad01.pem
```

`certs/` ist der Ordner **im Installationsverzeichnis** (hier `/docker/vamireo-doku/certs/`). Er wird
nur lesbar in den Container eingebunden (`/etc/vamireo/certs/`) und ist von Git ausgenommen. In
`LH_LDAP_CA_FILE` steht der Pfad **im Container**, nicht der auf dem Server. Bei einer eigenen
Zertifizierungsstelle stattdessen deren Stammzertifikat ablegen. Was der Container sieht:

```bash
docker compose --env-file .env exec api ls -l /etc/vamireo/certs/
```

Meldet der Verbindungstest „Die Zertifikatsdatei … wurde nicht gefunden oder ist nicht lesbar“,
liegt die Datei meist am falschen Ort oder der Name in `LH_LDAP_CA_FILE` weicht ab (Groß- und
Kleinschreibung, Endung). Rechte `644` genügen.

### 13.4 Netz

- Firewall: VM von VAMIREO.doku → AD01, **TCP 636**.
- Der Name `ad01.wfb-weddersleben.local` muss im Container auflösbar sein:

```bash
docker compose --env-file .env exec api python -c "import socket; print(socket.gethostbyname('ad01.wfb-weddersleben.local'))"
```

  Klappt das nicht, in `LH_LDAP_HOST` die IP-Adresse und in `LH_LDAP_TLS_NAME` den Namen aus dem
  Zertifikat eintragen.

### 13.5 Konfiguration in `.env`

```bash
LH_LDAP=ad
LH_LDAP_HOST=ad01.wfb-weddersleben.local
LH_LDAP_PORT=636
LH_LDAP_SECURITY=ldaps
LH_LDAP_CA_FILE=/etc/vamireo/certs/ad01.pem
LH_LDAP_BIND_USER=vamireo@wfb-weddersleben.local
LH_LDAP_BIND_PASSWORD=<Passwort des Dienstkontos – nur hier>
LH_LDAP_BASE_DN=DC=wfb-weddersleben,DC=local
LH_LDAP_GROUP=grp_vamireo_benutzer
```

Übernehmen (mit Startprüfung, Abschnitt 4):

```bash
scripts/install
```

### 13.6 In VAMIREO.doku

1. Einmalig die Rolle **Verzeichnisadministration** vergeben (nur auf dem Server möglich, AUTH-006):

```bash
docker compose --env-file .env exec api python -m app.cli grant-directory-admin vorname.nachname
```

2. *sys → Organisation & Benutzer → Active Directory* → **Verbindung testen**. Die Meldung
   nennt die Ursache, falls etwas fehlt (Zertifikat, Erreichbarkeit, Dienstkonto, Gruppe).
3. Dort Mitglieder auswählen und **übernehmen** – mit Rollen oder „wie Benutzer X“. Ist der
   E-Mail-Versand eingerichtet (§12), erhalten sie eine Begrüßung mit Adresse, Anmeldename, Rollen
   und Gruppen (ohne Passwort).
4. Bestehende lokale Konten derselben Personen unter *Benutzer → Bearbeiten → Auf AD umstellen*;
   Rollen, Gruppen und Verlauf bleiben erhalten.
5. Das lokale Administrationskonto **behalten** – es ist der Notfallzugang, wenn das AD nicht
   erreichbar ist.

Wer sich zum ersten Mal per AD anmeldet und noch nicht übernommen wurde, bekommt ein Konto **ohne
Rollen** und sieht einen Hinweis, sich an die Administration zu wenden. Wird jemand aus der Gruppe
entfernt oder im AD deaktiviert, endet die Sitzung spätestens nach 15 Minuten; nach **30 Tagen**
außerhalb der Gruppe wird das Konto auch in VAMIREO.doku gesperrt (`LH_LDAP_INACTIVE_DAYS`). Der Abgleich
läuft alle 6 Stunden (`LH_LDAP_SYNC_HOURS`) und lässt sich auf der Seite „Active Directory“ von Hand
starten. Ein gesperrtes Konto entsperrt die Systemadministration unter „Benutzer“.

Das Dienstkonto ist ein normales Domänenkonto ohne weitere Rechte; sein Passwort läuft nicht ab.

## 14. Domain wechseln

Die Domain steht nur in `LH_PUBLIC_URL` (HL-505); Code und Images enthalten keine feste Adresse.
Bei einem Wechsel:

1. DNS: neuen **A-Record** anlegen (kein CNAME).
2. nginx: `server_name` und Zertifikat für die neue Domain.
3. `.env`: `LH_PUBLIC_URL=https://NEUE-DOMAIN`, dann `scripts/install` (startet mit der neuen Adresse neu).
4. Windows-Anmeldung (falls eingerichtet): neuer SPN `HTTP/NEUE-DOMAIN`, neue Keytab und
   `LH_KERBEROS_SERVICE_PRINCIPAL` anpassen, Browser-Freigabe ändern (Abschnitt 15).
5. Benutzer: Die App ist an die Adresse gebunden. **Vorher** alle Geräte die noch nicht
   übertragenen Schnelldokumentationen senden lassen (App mit Verbindung öffnen, angemeldet sein),
   danach die App unter der neuen Adresse neu installieren.

## 15. Windows-Anmeldung über Kerberos einrichten (optional, Terminalserver)

Auf dem Terminalserver und auf Rechnern der Domäne meldet VAMIREO.doku die Person mit ihrer
Windows-Anmeldung an, ohne erneute Passworteingabe (HL-403, ADR 0020). Geprüft wird nur Kerberos
mit AES; NTLM wird abgewiesen. Auf Smartphones, Tablets und Geräten außerhalb der Domäne bleibt die
Anmeldung mit Benutzername und Passwort.

**Voraussetzungen:**

- Die Anmeldung über das Active Directory ist eingerichtet (Abschnitt 13). Die Windows-Anmeldung
  ersetzt nur die Passworteingabe; Konto, Zugangsgruppe und Rollen kommen weiter aus Abschnitt 13.
- Ein Konto mit der Rolle **Verzeichnisadministration** (Abschnitt 13.6). Nur dieses Konto sieht in
  Sys den Bereich **Windows-Anmeldung**; die Systemadministration allein reicht nicht.

**Werte in diesem Abschnitt.** Die Befehle unten enthalten Platzhalter in spitzen Klammern. Jeden
Platzhalter durch den eigenen Wert ersetzen, die Klammern entfallen. Nie wörtlich übernehmen: Eine
Keytab mit einem Platzhalter im Namen ist unbrauchbar und muss neu erzeugt werden.

| Platzhalter | Bedeutung | So findet man ihn | Beispiel |
|---|---|---|---|
| `<ADRESSE>` | Adresse von VAMIREO.doku, wie `DOMAIN` in Abschnitt 1 | `LH_PUBLIC_URL` in `.env`, ohne `https://` | `doku.vamireo.meine-lebenshilfe.cloud` |
| `<BEREICH>` | Kerberos-Bereich = DNS-Name der Domäne in **Großbuchstaben** | auf einem Domänen-PC `echo %USERDNSDOMAIN%` | `WFB-WEDDERSLEBEN.LOCAL` |
| `<DIENSTKONTO>` | eigenes Dienstkonto für VAMIREO.doku | wird in 15.2 angelegt | `vamireo-doku-http` |
| `<DC>` | ein Domänencontroller | `nltest /dsgetdc:<BEREICH>` | `ad01.wfb-weddersleben.local` |

### 15.1 DNS

`<ADRESSE>` als **A-Record** eintragen, **kein CNAME**: Browser bilden den Dienstnamen aus dem
aufgelösten Namen. Bei einem CNAME fragt der Browser ein Ticket für den falschen Namen an.
Prüfen auf dem Terminalserver – es darf keine Zeile „Aliases“ erscheinen:

```powershell
nslookup <ADRESSE>
```

### 15.2 Im Active Directory (IT, als Domänen-Administration)

1. Das Dienstkonto `<DIENSTKONTO>` als **normales Domänenkonto ohne weitere Rechte** anlegen. In den
   Kontoeigenschaften „Kennwort läuft nie ab“ und „Dieses Konto unterstützt
   Kerberos-AES-256-Bit-Verschlüsselung“ ankreuzen.
2. Den Dienstprinzipal (SPN) eintragen, in PowerShell. Am Ende muss „Aktualisiertes Objekt“ stehen:

```powershell
setspn -S HTTP/<ADRESSE> <DIENSTKONTO>
```

3. Die Keytab **nur mit AES** erzeugen. `ktpass` setzt dabei ein neues Passwort für das
   Dienstkonto (Eingabe bei `/pass *`) und erhöht die Schlüsselversion:

```powershell
ktpass /out C:\vamireo-doku.keytab /princ HTTP/<ADRESSE>@<BEREICH> /mapuser <DIENSTKONTO> /crypto AES256-SHA1 /ptype KRB5_NT_PRINCIPAL /pass *
```

`ktpass` **nur einmal** ausführen. Jeder weitere Lauf macht die vorher erzeugte Keytab ungültig; dann
gilt nur die zuletzt erzeugte Datei. Die aktuelle Schlüsselversion zeigt:

```powershell
Get-ADUser <DIENSTKONTO> -Properties msDS-KeyVersionNumber,userPrincipalName | Format-List
```

Die Keytab ist ein **Geheimnis** wie ein Passwort: Wer sie hat, kann sich als VAMIREO.doku
ausgeben. Sie gehört nie ins Git, nicht in die Datenbank und nicht in E-Mails. Nach dem Kopieren auf
den Server die Datei auf dem Windows-Rechner löschen.

### 15.3 Keytab auf dem Server ablegen

Die Keytab wird **nicht in der Anwendung hochgeladen**; sie liegt nur auf dem Server. Die Datei nach
`secrets/kerberos.keytab` im Verzeichnis von VAMIREO.doku kopieren (ersetzt die leere Datei, die
`scripts/install` angelegt hat):

```bash
cd /docker/vamireo-doku && install -m 644 /root/vamireo-doku.keytab secrets/kerberos.keytab && rm /root/vamireo-doku.keytab
```

Das Verzeichnis `secrets/` ist nur für `root` zugänglich (0700); die Datei selbst ist lesbar, damit
der Benutzer im Container sie über das Docker-Secret lesen kann. Im Container liegt sie nur lesbar
unter `/run/secrets/kerberos.keytab`.

In `.env` den Dienstprinzipal eintragen:

```bash
LH_KERBEROS_SERVICE_PRINCIPAL=HTTP/<ADRESSE>@<BEREICH>
```

Dann API und Worker **neu erzeugen**:

```bash
docker compose --env-file .env up -d --force-recreate api worker
```

> **Wichtig:** Das gilt nach **jedem** Tausch der Keytab und nach jeder Änderung an
> `LH_KERBEROS_SERVICE_PRINCIPAL`. Ein Neustart oder `scripts/install` allein genügt nicht: Der
> laufende Container behält sonst die alte Keytab und die alten Werte.

Kontrolle, was die API sieht (zeigt nur Prinzipal, Schlüsselversion und Verschlüsselung):

```bash
docker compose --env-file .env exec api printenv LH_KERBEROS_SERVICE_PRINCIPAL
```

### 15.4 nginx

Der nginx der Einrichtung reicht die Köpfe `Authorization` und `WWW-Authenticate` ohne weitere
Einstellung durch (Beispiel in Abschnitt 6). Sie dürfen nicht entfernt oder überschrieben werden,
z. B. durch eine vorgeschaltete Basic-Anmeldung.

### 15.5 In VAMIREO.doku

Mit dem Konto der **Verzeichnisadministration** (Abschnitt 13.6): *sys → Anbindungen →
Verzeichnisdienst (LDAP)* → Bereich **Windows-Anmeldung** unter „Active Directory“.

1. **Kerberos-Bereich** `<BEREICH>` eintragen, **Windows-Anmeldung einschalten**, **Speichern**.
2. Unter der Schaltfläche „Speichern“ steht die Überschrift **Keytab** mit einer Tabelle: Prinzipal
   `HTTP/<ADRESSE>@<BEREICH>`, Schlüsselversion (muss `msDS-KeyVersionNumber` aus 15.2 entsprechen)
   und Verschlüsselung `aes256-cts-hmac-sha1-96`. Das ist **nur eine Anzeige**; Schlüssel werden nie
   angezeigt. Steht dort „Keine Keytab hinterlegt“, fehlt die Datei oder der Container wurde nicht
   neu erzeugt (15.3).
3. Der **Zustand** muss „eingeschaltet und nutzbar“ lauten. Sonst nennt der gelbe Kasten
   „Hinweise zur Einrichtung“, was fehlt.
4. **Automatisch anmelden** ist voreingestellt: Die Anmeldeseite versucht die Windows-Anmeldung
   beim Öffnen. Ausgeschaltet bleibt nur die Schaltfläche „Mit Windows-Anmeldung anmelden“. Für die
   erste Erprobung empfiehlt sich „aus“: Dann zählt nur der Klick als Versuch (15.8).

### 15.6 Browser auf Terminalserver und Domänen-PCs

Browser senden das Ticket nur an freigegebene Adressen. Die Freigabe verteilt die IT per
Gruppenrichtlinie für den Terminalserver und die Domänen-PCs (Administrationshandbuch, Kapitel B5):

| Browser | Richtlinie (Computerkonfiguration → Administrative Vorlagen …) | Wert |
|---|---|---|
| Microsoft Edge | … → Microsoft Edge → HTTP-Authentifizierung → „Liste zulässiger Authentifizierungsserver“ (`AuthServerAllowlist`) | `<ADRESSE>` |
| Google Chrome | … → Google Chrome → HTTP-Authentifizierung → „Positivliste für Authentifizierungsserver“ (`AuthServerAllowlist`) | `<ADRESSE>` |
| alle | … → Windows-Komponenten → Internet Explorer → Internetsystemsteuerung → Sicherheitsseite → „Liste der Site zu Zonenzuweisungen“ | `https://<ADRESSE>` mit Wert `1` (Lokales Intranet) |
| Firefox | Richtlinie `Authentication` → `SPNEGO`, oder `network.negotiate-auth.trusted-uris` | `https://<ADRESSE>` |

Die administrativen Vorlagen für Edge und Chrome stellt Microsoft bzw. Google bereit. Danach auf
dem Terminalserver `gpupdate /force` ausführen und sich ab- und wieder anmelden.

### 15.7 Prüfen

**Auf dem Server (Selbsttest).** VAMIREO.doku holt sich mit der Keytab selbst ein Ticket vom
Domänencontroller und prüft es wie ein Ticket aus dem Browser:

```bash
docker compose --env-file .env exec api python -m app.cli kerberos-test
```

Als Domänencontroller nimmt der Test `LH_LDAP_HOST`, sonst die DNS-Einträge der Domäne; mit
`--kdc <DC>` lässt er sich angeben. Ausgegeben werden nur Prinzipal, Schlüsselversion,
Verschlüsselung und Fehlermeldungen, nie Schlüssel. „Ergebnis: in Ordnung“ heißt: Keytab, Dienstkonto
und Uhrzeit passen. Bei einem Fehler nennt der Test die Ursache (Tabelle in 15.8).

**Am Terminalserver** mit einem Konto aus der Zugangsgruppe (nicht als Administrator)
`https://<ADRESSE>` öffnen: Die Anmeldung geschieht ohne Eingabe. Danach zeigt

```powershell
klist
```

ein Ticket für `HTTP/<ADRESSE>` mit „AES-256-CTS-HMAC-SHA1-96“. Jede Anmeldung steht im
Audit-Protokoll (*sys → System → Audit-Protokoll*) als „auth.login“ mit der Anmeldeart `kerberos`.
Dasselbe auf einem Domänen-PC wiederholen.

### 15.8 Fehlersuche

| Meldung oder Zustand | Ursache und Abhilfe |
|---|---|
| Kein Bereich „Windows-Anmeldung“ in Sys | Dem Konto fehlt die Rolle Verzeichnisadministration (13.6); danach ab- und wieder anmelden. |
| „Keine Keytab hinterlegt“ | Datei fehlt in `secrets/` oder Container nicht neu erzeugt (15.3). |
| Anmeldeseite ohne Schaltfläche „Mit Windows-Anmeldung anmelden“ | Nicht eingeschaltet oder nicht nutzbar: Hinweise in Sys lesen (15.5). |
| „Dieser Rechner hat keine Windows-Anmeldung mitgeschickt“ | Browser-Freigabe fehlt (15.6), Rechner nicht in der Domäne oder Adresse ist ein CNAME (15.1). |
| „Zu viele Fehlversuche“ | Anmeldebremse, siehe unten. |
| Hinweis „nur RC4- oder DES-Schlüssel“ | Keytab mit `/crypto AES256-SHA1` neu erzeugen (15.2). |

Bei „Die Windows-Anmeldung hat nicht geklappt“ steht im Audit-Protokoll unter `auth.login_failed`
der Grund (`reason`) und bei `invalid_ticket` zusätzlich die Ursache (`cause`):

| `reason` / `cause` | Bedeutung und Abhilfe |
|---|---|
| `invalid_ticket` / `no_matching_key` | Kein passender Schlüssel: Prinzipal oder Schlüsselversion der Keytab stimmen nicht. `LH_KERBEROS_SERVICE_PRINCIPAL`, SPN und Keytab vergleichen; ist `ktpass` danach noch einmal gelaufen, die zuletzt erzeugte Keytab ablegen (15.3). |
| `invalid_ticket` / `wrong_kvno` | Schlüsselversion passt nicht zum Dienstkonto im AD – wie oben. |
| `invalid_ticket` / `wrong_enctype` | Das Ticket ist nicht mit AES verschlüsselt: Haken „AES-256“ am Dienstkonto setzen (15.2), dann `klist purge` am Terminalserver. |
| `invalid_ticket` / `wrong_key` | Schlüssel der Keytab passt nicht zum Dienstkonto – Keytab neu erzeugen. |
| `invalid_ticket` / `clock_skew` | Uhrzeit des Servers weicht mehr als 5 Minuten ab (Zeitzonen spielen keine Rolle). |
| `invalid_ticket` / `other` | Selbsttest ausführen (15.7). |
| `foreign_realm` | Falscher Kerberos-Bereich in Sys (15.5). |
| `not_in_group` | Person ist nicht in der VAMIREO-Gruppe (13). |
| `ntlm_not_allowed` | SPN fehlt oder ist doppelt (`setspn -X`); der Browser ist auf NTLM ausgewichen. |

Ein veraltetes Ticket am Terminalserver löscht `klist purge`; danach den Browser neu öffnen.

Wer weiter suchen muss, kann die Keytab auch ohne VAMIREO.doku gegen das AD prüfen (Paket
`krb5-user` auf dem Server, danach wieder entfernen). „Authenticated to Kerberos v5“ heißt, die
Keytab passt:

```bash
printf '[libdefaults]\n default_realm = <BEREICH>\n[realms]\n <BEREICH> = {\n  kdc = <DC>\n }\n' > /root/krb5-test.conf
```

```bash
KRB5_CONFIG=/root/krb5-test.conf kinit -V -k -t secrets/kerberos.keytab HTTP/<ADRESSE>@<BEREICH> && kdestroy
```

**Anmeldebremse.** Fehlgeschlagene Windows-Anmeldungen zählen **je Person**: Nach 5 Fehlversuchen
in 15 Minuten ist die Windows-Anmeldung für diese Person 15 Minuten gesperrt, die übrigen Personen am
selben Terminalserver können sich weiter anmelden. Fehlversuche, bei denen die Person nicht
feststeht (z. B. ein Ticket, das die Keytab nicht lesen kann), zählen je Adresse mit einer höheren
Grenze von 100. Ein Neustart der API (`docker compose --env-file .env restart api`) hebt alle
Sperren sofort auf. Die Anmeldung mit Benutzername und Passwort ist davon nicht betroffen.

Das lokale Administrationskonto mit Zwei-Faktor-Anmeldung bleibt immer nutzbar; über die
Windows-Anmeldung angemeldete Konten erhalten keine Sys-Rechte.

## 16. Inbetriebnahme und Umstellung von VAMIREO (HL-701)

VAMIREO.doku löst den Bereich doku im VAMIREO-Gesamtsystem ab; VAMIREO.erp und VAMIREO.project
laufen dort unverändert weiter. **Vorgesehen ist, die Probeinstallation weiterzuverwenden und nur
die Fachdaten zu entfernen** (16.4, Nr. 77); Einstellungen und Konten bleiben dabei erhalten.
Alternativ ein Start mit leerer Datenbank (16.1, Nr. 75) oder die Übernahme der Testdaten (16.2).
In jedem Fall wird doku danach in VAMIREO gesperrt (16.3). Das Abnahmeprotokoll steht in `docs/ABNAHME.md`.

### 16.1 Inbetriebnahme mit leerer Datenbank

- [ ] **1. Ziel bereit:** VAMIREO.doku ist nach den Abschnitten 1–4 und 6 installiert und mit
      Demodaten abgenommen (`docs/ABNAHME.md` Teil 1 und 2; Demodaten laden siehe dort). Danach
      **leer** neu installieren:

  ```bash
  cd /docker/vamireo-doku
  scripts/uninstall --alles --ja
  scripts/install --url https://DOMAIN
  ```

  `--alles` löscht Datenbank und Dateien der Probeinstallation; `.env`, `secrets/` und `backups/`
  bleiben erhalten. Sicherungen aus der Probezeit enthalten Demodaten und werden nicht
  zurückgespielt.
- [ ] **2. Erstes Konto** nach Abschnitt 5 (`scripts/create-admin`), anmelden, eigenes Passwort und
      Zwei-Faktor-Anmeldung einrichten.
- [ ] **3. Einrichtung** nach Abschnitt 7: Organisation, Anbindungen, Rechte, Konten, Fachbereiche,
      Gruppen. Klienten erst nach der Checkliste vor echten Daten.
- [ ] **4. Erste Sicherung:** `scripts/backup`; Ablage außerhalb der VM prüfen (Abschnitt 9).
- [ ] **5. Ankündigung:** Termin, neue Adresse und Ende der doku-Nutzung in VAMIREO an die
      Anwender. Einträge in VAMIREO – auch noch nicht gesendete Offline-Einträge – sind Pilotdaten und
      ziehen **nicht** mit um.
- [ ] **6. Freigabe** durch die Projektleitung (`docs/ABNAHME.md` Teil 3).
- [ ] **7. Anwender:** App unter der neuen Adresse installieren und anmelden
      (Benutzerhandbuch Kapitel 5).
- [ ] **8. Sperre in VAMIREO** nach Abschnitt 16.3.

### 16.2 Übernahme der Testdaten aus VAMIREO (nur bei Bedarf)

Nur wenn die Testdaten doch übernommen werden sollen (Nr. 75). Die doku-Daten aus dem
VAMIREO-Gesamtsystem (Version **0.37.5**, Migrationsstand `0042`) werden einmalig übernommen
(HL-301 … HL-308). ERP und project bleiben dort unverändert. Ablauf als Checkliste (HL-701,
Variante B):

- [ ] **1. Ziel bereit:** VAMIREO.doku ist nach den Abschnitten 1–4 und 6 installiert, mit
      Demodaten abgenommen und danach **leer** neu installiert (`scripts/uninstall --alles`,
      `scripts/install`). Kein Administratorkonto anlegen.
- [ ] **2. Offline-Einträge senden:** Alle Geräte mit der Offline-Schnelldokumentation übertragen
      ihre noch nicht gesendeten Einträge an VAMIREO (App mit Verbindung öffnen, angemeldet sein).
      Der Offline-Speicher gehört zur alten Adresse und zieht nicht mit um.
- [ ] **3. Nutzung beenden:** Das Ende der doku-Nutzung in VAMIREO ist angekündigt; ab jetzt wird
      dort nichts mehr dokumentiert.
- [ ] **4. Ausfuhr** auf dem Server von VAMIREO. Dafür wird dort eine Arbeitskopie von
      VAMIREO.doku gebraucht (nur für das Skript; auf demselben Host ist es die des Ziels):

  ```bash
  cd /docker/vamireo-doku
  scripts/export-from-vamireo --quelle /docker/vamireo --ziel /root/uebergabe.tar.gpg
  ```

  `--quelle` ist das Verzeichnis von VAMIREO mit `infra/compose.yaml` und `infra/.env`. Das Skript
  ändert an VAMIREO nichts: Es liest per `pg_dump --data-only` die Tabellen aus
  `scripts/uebernahme-tabellen.txt` samt `alembic_version` sowie die Dateiordner `photos`,
  `attachments`, `signatures` und `organization`. Daraus entsteht eine verschlüsselte
  Übergabedatei mit `.sha256` daneben; der unverschlüsselte Zwischenstand wird gelöscht.
  Verschlüsselt wird mit `secrets/backup-passphrase` dieser Arbeitskopie (fehlt sie, wird sie
  erzeugt) oder mit `--passphrase-file DATEI`.
  Läuft das Ziel auf einem **anderen** Server: Übergabedatei und `.sha256` dorthin kopieren
  (z. B. `scp`), die Passphrase **getrennt** davon übertragen und im Ziel mit `--passphrase-file`
  angeben.
- [ ] **5. Einspielen** im Ziel:

  ```bash
  cd /docker/vamireo-doku
  scripts/import-from-vamireo /root/uebergabe.tar.gpg
  ```

  Das Skript prüft Prüfsumme und Passphrase. Die Anwendung prüft den Migrationsstand `0042`, die
  Zeilenzahlen und Prüfsummen aus der Ausfuhr und dass das Ziel noch keine doku-Daten hat. Dann
  spielt sie alles in **einer** Transaktion ein. Bei jeder Abweichung bricht sie ab, und im Ziel
  bleibt nichts zurück. Nicht übernommen werden Anmeldesitzungen, die E-Mail-Warteschlange, ERP-
  und project-Rollen und -Rechte sowie Protokolleinträge, die mit `erp.` oder `project.` beginnen.
  Fehlen der Quelle Rechte, die es erst in VAMIREO.doku gibt, bekommen die Rollen dafür die
  Startwerte.
- [ ] **6. Protokoll prüfen:** `protokolle/uebernahme-<Zeitpunkt>.txt` enthält nur Zahlen und
      Prüfsummen und endet mit „Ergebnis: ohne Abweichung übernommen“. Die Übergabedatei ist danach
      gelöscht; das Protokoll vermerkt es (HL-308). Mit `--behalten` bleibt sie erhalten.
      Das Protokoll aufbewahren (Abnahme, HL-306).
- [ ] **7. Stichprobe** durch die Projektleitung im Ziel: Anmeldung mit bisherigem Passwort,
      Klienten, Dokumentationen, Anhänge, Unterschriften. Danach Freigabe.
- [ ] **8. Erste Sicherung:** `scripts/backup`.
- [ ] **9. Anwender:** App unter der neuen Adresse installieren und neu anmelden.
- [ ] **10. Sperre in VAMIREO** nach Abschnitt 16.3.

Den gleichen Ablauf mit Demodaten prüft die CI bei jeder Änderung (`e2e/uebernahme/probelauf.sh`).

### 16.3 Sperre von doku in VAMIREO (HL-702)

In VAMIREO wird **kein Code geändert** und keine neue Version eingespielt; der ERP-Pilot läuft dort
ungestört weiter.

1. **Vorher die Fachbereiche in VAMIREO fertig pflegen:** Das Recht dazu hat dort nur die
   Organisationsadministration, eine doku-Rolle. VAMIREO.erp nutzt die Fachbereiche bei den
   Standorten. Spätere Änderungen brauchen die vorübergehende Vergabe dieser Rolle.
2. In VAMIREO unter **sys → Benutzer** allen Konten die doku-Rollen entziehen: Betreuungskraft,
   Leitung, Organisationsadministration, Prüfung/Revision. ERP- und project-Rollen bleiben. Über die
   Oberfläche entzogen, steht jede Änderung im Audit-Protokoll von VAMIREO.
3. Prüfen, nur lesend, auf dem Server von VAMIREO (mit einer Arbeitskopie von VAMIREO.doku):

   ```bash
   cd /docker/vamireo-doku
   scripts/check-vamireo-sperre --quelle /docker/vamireo
   ```

   Ausgegeben werden nur Anzahlen je Rolle. Das Ergebnis muss lauten „doku ist in VAMIREO gesperrt“
   (Rückgabe 0); sonst nennt das Skript, wie viele doku-Rollen noch vergeben sind (Rückgabe 1).
4. Ohne doku-Rolle blendet VAMIREO den Reiter doku aus und lehnt alle doku-Endpunkte ab. Neue
   AD-Konten erhalten in VAMIREO bei der ersten Anmeldung keine Rollen. **doku-Rollen in VAMIREO
   ab jetzt nicht mehr vergeben;** `create-admin` von VAMIREO vergibt die
   Organisationsadministration – danach erneut prüfen.
5. Die Pilotdaten bleiben bis nach dem ERP-Pilot in VAMIREO. Eine eigene Version von VAMIREO
   entfernt dann doku und löscht die Daten mit Löschnachweis (HL-702).

### 16.4 Probeinstallation weiterverwenden: Fachdaten entfernen (vorgesehen, Nr. 77)

Statt neu zu installieren, bleiben Datenbank und Einstellungen der Probeinstallation erhalten;
entfernt werden nur Klientendaten und Demokonten (Administrationshandbuch Kapitel B15).

- [ ] **1. Abnahme Teil 1 und 2** sind erledigt (`docs/ABNAHME.md`), Version mindestens 0.5.5.
- [ ] **2. Vorschau:** Das Skript zeigt zuerst, was entfernt würde, und fragt dann nach. Ohne
      Eingabe von `LÖSCHEN` ändert es nichts:

  ```bash
  cd /docker/vamireo-doku
  scripts/fachdaten-entfernen
  ```

  Nach der Bestätigung legt es mit `scripts/backup` eine Sicherung an und entfernt dann die
  Daten in einer Transaktion. Sind gerade Anfragen auf den betroffenen Tabellen offen, wartet es
  höchstens 60 Sekunden und bricht sonst ohne Änderung ab; dann in einer ruhigen Zeit erneut
  starten. Die Sicherung enthält Demodaten und wird nicht zurückgespielt.
- [ ] **3. Prüfen:** In VAMIREO.doku gibt es keine Klienten mehr; die Demokonten melden sich nicht
      mehr an; Einstellungen, eigene Konten, Fachbereiche und Gruppen sind unverändert. Im
      Audit-Protokoll steht `fachdaten.removed`.
- [ ] **4. Nicht benötigte Gruppen und Fachbereiche** aus den Demodaten unter
      VAMIREO.doku → Kataloge löschen oder umbenennen.
- [ ] **5. Weiter mit 16.1 ab Schritt 4:** erste Sicherung, Ankündigung, Freigabe, App, Sperre
      in VAMIREO (16.3).

## Checkliste vor echten Daten

Version **1.0.0** wird erst freigegeben und echte Klientendaten erst erfasst, wenn alle Punkte
erledigt sind:

- [x] Abnahme nach `docs/ABNAHME.md` vollständig (Grundausstattung nach TA §15, manuelle Prüfungen) – **erledigt**, Freigabe durch die Projektleitung am 15.12.2026
- [x] Sicherung mit Verschlüsselung (`scripts/backup`, vorhanden seit 0.2.0) und **Ablage außerhalb der VM** eingerichtet; **Wiederherstellung auf dem Server real getestet** (TECH-004) – bestanden bei der Abnahme (M8); Speicherort und Wiederherstellungsziele laut Projektleitung geklärt (Nr. 6) – **erledigt**
- [x] Zwei-Faktor-Anmeldung für privilegierte Zugänge (AUTH-008): Pflicht für die Systemadministration seit 0.3.0; für die Organisationsadministration und andere fachliche Rollen freiwillig (Nr. 76, entschieden 13.12.2026) – **erledigt**
- [x] Risikoanalyse, DSFA-Prüfung, Verzeichnis der Verarbeitungstätigkeiten, TOM, unabhängiger Sicherheitstest (SEC-006) – **erledigt** laut Projektleitung (15.12.2026); die Unterlagen liegen nicht im Repository
- [x] Offene Fragen Nr. 1–8 entschieden (`docs/OFFENE_ENTSCHEIDUNGEN.md`), insbesondere Aufbewahrungs-/Löschfristen und Pilotumfang – **erledigt** laut Projektleitung (15.12.2026); der Inhalt der Entscheidungen Nr. 1–4 und 6–8 ist dort noch nachzutragen
- [x] Lasttest mit synthetischen Daten (NFR-001) – **bestanden** mit 1.0.0: 50 Nutzer, 10.000 Klienten, p95 aller zentralen Ansichten höchstens 0,4 s (Testreport 1.0.0, `tools/lasttest.py`)
- [x] Rollen- und Rechtemodell mit dem Datenschutzbeauftragten abgestimmt (SEC-001) – **erledigt**
