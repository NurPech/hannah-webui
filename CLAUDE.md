# Hannah WebUI — Projekt-Kontext

## Überblick

Flask-Verwaltungsoberfläche für [Hannah](https://dev.kernstock.net/gessinger/voice/hannah) — Räume/Gruppen-, Satelliten-, User-, Settings- und Trigger-Verwaltung. Spricht ausschließlich per gRPC mit Hannah Core, kein direkter DB-/Dateizugriff — Core bleibt alleiniger Owner aller Daten.

**Historie:** ursprünglich In-Process-Teil von Hannah Core (`hannah/webui.py`), dann eigener Service `webui/` im Hannah-Monorepo (#27), seit 2026-06-28 eigenständiges Repo (#106 im Monorepo). Architektur-Hintergrund zu Hannah Core/Protokoll/Satelliten: siehe `CLAUDE.md` im Hannah-Monorepo (`gessinger/voice/hannah`).

**Eigenständig, kein Submodule-Link zum Monorepo.** Proto-Stubs kommen seit #27 (v1.11.1) aus dem veröffentlichten [`hannah-proto`](https://pypi.org/project/hannah-proto/) PyPI-Paket (`requirements.txt: hannah-proto>=X.Y.Z`), seit #71 in der API-Generation `hannah.v2` importiert als `from hannah_proto.v2 import hannah_pb2` (gegen einen Core, der nur `hannah.v1` kann, übersetzt `hannah-grpc-lib` die Aufrufe) — kein Git-Submodule, kein lokaler Codegen mehr in diesem Repo (`.gitmodules`, `proto/`-Submodule, `hannah_webui/proto/*`-generierte Stubs und `scripts/gen_proto.sh` wurden dabei entfernt). Eine neue Proto-Version aufnehmen heißt nur noch: Versions-Pin in `requirements.txt` bumpen, `pip install -U hannah-proto` im venv. Das Proto ist nach Scope in mehrere Dateien gesplittet (`gessinger/voice/hannah#44`; `hannah.proto` enthält nur noch den Service, Messages liegen in `control.proto`/`user_registry.proto`/`shared.proto`/etc.) — der Re-Export-Shim, der Message-Typen der Scope-Module zurück auf `hannah_pb2` patcht (damit `hannah_pb2.Car`/`hannah_pb2.User`/etc. weiter funktionieren), lebt jetzt im `hannah-proto`-Paket selbst, nicht mehr in diesem Repo.

---

## Repository-Struktur

```
hannah-webui/
├── hannah_webui/
│   ├── app.py            ← Flask-App-Factory (create_app): Error-Handler, Context-Processor, /version, registriert alle Blueprints
│   ├── extensions.py     ← TRUST_LEVELS, login_required/trust_level_required, get_hannah()/get_telegram_config() (current_app-basiert, kein Closure-Capture — vermeidet zirkuläre Importe mit den Blueprints)
│   ├── route_helpers.py  ← No-Code-Parsing/Formatting-Helfer (Zeilen-Builder für Trigger/Settings), reine Funktionen ohne App-Kontext
│   ├── blueprints/        ← ein Modul je Routen-Gruppe: auth, me, rooms, groups, satellites, settings, ble_tags, cars, triggers, users (#10)
│   ├── grpc_client.py    ← HannahClient — synchroner gRPC-Client (kein grpc.aio, Flask ist synchron)
│   ├── config.py         ← Config-Loader: config.yaml ODER Env-Vars (12-factor, für Container-Deploy)
│   └── templates/         ← Jinja2-Templates (ein File pro Seite, bewusst keine Single-File/Vanilla-JS-Architektur)
├── scripts/
│   ├── copy_public.py
│   └── release.js
├── tests/                 ← pytest + FakeHannahClient (In-Memory-Stand-in, keine echte Core/kein Netzwerk nötig)
├── deploy/
│   ├── hannah-webui.service
│   └── install.sh         ← lädt Releases vom Hannah Update Server (Channel webui-stable)
├── Dockerfile / .dockerignore / gunicorn.conf.py   ← Container-Deployment
├── main.py                ← Flask-Dev-Server-Entrypoint (lokale Entwicklung)
├── wsgi.py                ← gunicorn-Entrypoint (Produktion)
└── config.example.yaml
```

---

## Architektur

**Flask-App-Factory** (`hannah_webui/app.py`): `create_app(hannah: HannahClient, secret_key: str)` erzeugt die Flask-App, hängt `hannah` als `app.extensions["hannah"]` ein (Blueprints holen sich das über `extensions.get_hannah()`, nicht per Closure), registriert Error-Handler/Context-Processor/`/version` und alle Blueprints aus `hannah_webui/blueprints/` (#10 — vorher ein 1000+-Zeilen-`app.py` mit allen Routen als verschachtelte Funktionen). Session-basiertes Login gegen Core's `Login`-RPC. Alle Admin-/Personal-Seiten sind No-Code-Editoren (Zeilen-Builder-Pattern statt JSON-Textarea) für:

| Blueprint | Route | Funktion |
|---|---|---|
| `auth` | `/login`, `/logout` | Auth |
| `me` | `/`, `/me`, `/me/password`, `/me/night-end`, `/me/telegram/callback`, `/me/telegram/unlink`, `/me/telegram/link`, `/me/linked-accounts`, `/me/entra/login`, `/me/entra/callback`, `/me/entra/unlink`, `/me/alarms/*` | Self-Service-Startseite (ersetzt die alte Index-Page): Begrüßung, eigenes Passwort ändern, Aufwachzeit (`night_end`, auch unter `/users/<id>/edit`), Telegram-Konto verknüpfen/trennen, Wecker — kein Trust-Level-Gate, wirkt nur auf die eigene `session["user_id"]`. `/` redirected dorthin. Telegram-Verknüpfung läuft über das [Login Widget](https://core.telegram.org/widgets/login); die WebUI verifiziert die HMAC-Signatur selbst (eigener `telegram_bot_token`/`telegram_bot_username` in der Config) und meldet Core nur die bereits verifizierte `account_id` per `LinkAccount` — Core/TelegramAdapter bekommen die Rohdaten nie zu Gesicht. Bevorzugter Weg seit #63: Deep-Link zum Bot — meldet Core per `GetChannels` einen verbundenen Telegram-Adapter mit `supports_link`, holt die WebUI per `CreateLinkToken` einen Einmal-Link (`t.me/<bot>?start=<token>`), der Adapter löst ihn beim `/start` ein, `/me` pollt `/me/linked-accounts` bis zur Verknüpfung. Kein Bot-Token/Domain/TLS nötig; das Widget bleibt Fallback ohne verbundenen Adapter. Analog Microsoft Entra (#62): OIDC Auth Code Flow + PKCE via `msal` gegen eine Single-Tenant-App-Registration (`entra_client_id`/`entra_client_secret`/`entra_tenant`), Redirect-URI per `url_for(..., _scheme="https")` abgeleitet; Core bekommt nur die `oid` als `LinkAccount(service="entra")` — Lookup-Key für `aadObjectId` im Teams-Adapter. |
| `rooms` | `/rooms` | Read-only Liste |
| `groups` | `/groups`, `/groups/create`, `/groups/<id>/edit`, `/groups/<id>/delete` | Gruppen-CRUD |
| `satellites` | `/satellites`, `/satellites/<id>/room`, `/satellites/<id>/name`, `/satellites/<id>/owner`, `/satellites/<id>/followup`, `/satellites/<id>/update-firmware`, `/satellites/<id>/delete` | Satelliten-Zuordnung (Raum, Anzeigename, FollowUp-Listening-Toggle) ab Trust-Level 5, dort nur für den eigenen (`owner_user_id`) Satelliten sichtbar; ab Trust-Level 10 alle Satelliten plus Besitzer-Zuweisung, Firmware-Update-Anstoß und Löschen (`DeleteSatellite`-RPC) |
| `settings` | `/settings`, `.../update` | Render-Typ pro Setting wird aus der Form des JSON-decodierten Werts abgeleitet (String → Text-Editor mit echten Zeilenumbrüchen, Liste → Zeilen-Builder, Objekt → Key-Value-Grid, alles andere → rohes JSON als "Erweitert", siehe #21) |
| `ble_tags` | `/ble-tags`, `.../create`, `.../<id>/edit`, `.../<id>/delete` | BLE-Tag-CRUD |
| `cars` | `/cars`, `.../create`, `.../<id>/edit`, `.../<id>/delete` | Car-CRUD inkl. Owner-Zuweisung |
| `triggers` | `/triggers`, `/triggers/new`, `/triggers/create`, `/triggers/<id>/edit`, `/triggers/<id>/delete` | Wenn/Und/Außer-wenn/Dann-Builder; Wenn-Bedingungstyp `state`/`time`/`phrase` (Sprachphrase-Substring-Match, seit #28 — löste die vorherige separate Routinen-Verwaltung ab, siehe `gessinger/voice/hannah#139`); `ask`/`on_response_json`/`cancel_when` bleiben rohes JSON ("Erweitert") |
| `users` | `/users`, `/users/create`, `/users/<id>/edit`, `/users/<id>/delete`, `.../link-resident`, `.../unlink-resident` | User-CRUD + Resident-Verknüpfung |
| `activity_log` | `/activity-log`, `/activity-log/<id>/audio` | Eigener Interaktionsverlauf (Transkript, aufgelöster Kanal, Intent, Antworttext) mit Cursor-Pagination (vor/zurück) und inline Audio-Wiedergabe (`StreamActivityAudio`, PCM wird serverseitig gepuffert und als `audio/wav` ausgeliefert) — kein Trust-Level-Gate für die eigene Sicht; ab Trust-Level 10 zusätzlich ein Filter, um den Verlauf eines anderen Users einzusehen |
| `messages` | `/messages`, `/messages/send`, `/messages/<id>/reply`, `/messages/<id>/delete` | Passive Nutzer-zu-Nutzer-Mailbox mit Antwort-Flow (nur bei echtem Absender, nicht bei System-Nachrichten mit `sender_user_id=0`) — kein Trust-Level-Gate. Nav-Badge zeigt die Anzahl offener Nachrichten (`inject_pending_messages_count`-Context-Processor in `app.py`, degradiert bei gRPC-Fehler auf 0 statt die Seite crashen zu lassen) |

**gRPC-Client** (`hannah_webui/grpc_client.py`, `HannahClient`): synchroner Wrapper um die generierten Stubs — `login`, `get_rooms`, `get_groups`/`create_group`/`update_group`/`delete_group`/`set_group_satellites`, `get_satellites`/`set_satellite_room`/`set_satellite_display_name`/`set_satellite_owner`/`set_satellite_followup`/`trigger_firmware_update`/`delete_satellite`, `get_devices`, `get_settings`/`update_setting`, `get_users`/`get_residents`/`create_user`/`update_user`/`delete_user`/`set_trust_level`/`set_system_messages`/`link_account`/`unlink_account`, `get_channels`/`create_link_token`, `get_triggers`/`create_trigger`/`update_trigger`/`delete_trigger`, `get_alarms`/`create_alarm`/`update_alarm`/`delete_alarm`, `get_ble_tags`/`create_ble_tag`/`update_ble_tag`/`delete_ble_tag`, `get_cars`/`create_car`/`update_car`/`delete_car`, `list_activity_log`/`stream_activity_audio`, `list_messages`/`create_message`/`delete_message`.

**Tests** (`tests/`): `FakeHannahClient` ersetzt `HannahClient` durch einen In-Memory-Stand-in mit echten `hannah_pb2`-Messages — kein Netzwerk, keine echte Hannah Core nötig.

---

## Deployment

Zwei unabhängige Wege, **kein Auto-Update beim Container-Pfad**:

1. **systemd** (`deploy/install.sh` + `deploy/hannah-webui.service`) — lädt Releases vom [Hannah Update Server](https://hannah-update.sgessinger.de) (Channel `webui-stable`), Python-venv, gunicorn als User `hannah` (siehe Deploy-Konventionen im Monorepo — alle Services laufen als gemeinsamer User `hannah`). Bind-Adresse/Worker-Anzahl steht in der `.service`-Unit, nicht in `config.yaml` (gunicorn bindet den Socket vor dem WSGI-App-Import). `install.sh` ist nur für Erst-Install/manuelle Reinstalls — im laufenden Betrieb hält AutoDeploy (`hannah-autodeploy`, generischer Update-Agent für alle Hannah-Komponenten, siehe Monorepo) die Installation automatisch aktuell: pollt den Update Server auf Channel `webui-stable`, tauscht bei neuer Version die Dateien, führt den `post_install`-Hook (`pip install -r requirements.txt`) aus und restartet `hannah-webui.service`.
2. **Docker** — Multi-Arch-Image (amd64/arm64, Kaniko-Build in der CI) auf quay.io (`quay.io/m1kad0/hannah-webui`), getaggt mit Versionsnummer + `latest` (beides erst nach dem Promote, siehe unten). Die eigene GitLab Container Registry wird für Release-Images nicht mehr befüllt. Konfiguration ausschließlich per Env-Vars (`HANNAH_WEBUI_HOST`/`PORT`/`SECRET_KEY`/`GRPC_HOST`/`GRPC_PORT`), da kein `config.yaml` im Image liegt.

**Gestaffelte Releases (hannah#489):** Ein Tag veröffentlicht nichts für Dritte. Der Tarball geht in den privaten Kind-Channel `webui-stable-rc` (der AutoDeploy der eigenen Systeme folgt diesem Channel), das Image zusätzlich als `<v>-rc-<arch>` und Manifest-Liste `<v>-rc` nach quay.io — ohne `latest`; `guard-staged-tags` verhindert, dass ein vorhandener `-rc`-Tag überschrieben wird. Hat sich die Version bewährt, startet der manuelle Job `promote:webui` die zentrale Promote-Pipeline in `gessinger/voice/hannah-release-hub`: sie verschiebt exakt das Gebaute (gleiche sha256 / gleicher Image-Digest) in den öffentlichen Channel `webui-stable` sowie auf `<v>` und `latest` bei quay.io und spielt danach den manuellen Job `sync:public` (öffentlicher Mirror). Es wird nichts neu gebaut.

`secret_key` muss über alle gunicorn-Worker und Neustarts hinweg stabil sein, sonst zufälliger Logout (siehe CHANGELOG, war ein Produktionsbug in der Monorepo-Phase).

---

## CI/CD-Pipeline (`.gitlab-ci.yml`)

```
test → container-build → upload → release → sync → promote
```

- **test** — pytest gegen `FakeHannahClient`
- **test:changelog** — nur in MR-Pipelines: bricht ab, wenn `hannah_webui/`, `proto/`, `main.py`, `wsgi.py`, `gunicorn.conf.py`, `config.example.yaml`, `deploy/` oder `Dockerfile` geändert wurden, aber `CHANGELOG.md` nicht — erzwingt Git-Workflow-Regel 2 (weiter unten)
- **container-build** — `.build-container` (Kaniko) als Matrix-Template für `build-container:amd64`/`:arm64`, dann `merge-manifests` (multi-arch Manifest). Läuft auf jedem Tag — **keine Change-Detection nötig**, jeder Commit in diesem Repo ist per Definition eine WebUI-Änderung (genau das war der Grund für die Extraktion aus dem Monorepo, siehe #105/#106 dort)
- **upload** — Tarball zum Update Server (Channel `webui-stable`) + Release-Notes aus `CHANGELOG.md`
- **release** — GitLab Release mit Changelog-Auszug
- **sync** — `sync:public`, manuell (wird vom Promote gestartet)
- **promote** — `promote:webui`, manueller Bridge-Job zur zentralen Promote-Pipeline im Release-Hub

Versionsstand: Fresh Start bei `v1.0.0` (keine Fortführung der Monorepo-Versionsnummer `v0.46.1`, bewusste Entscheidung).

---

## Git-Workflow

Eigenständiges Repo, eigener Issue-Tracker (GitLab-Projekt `gessinger/voice/hannah-webui`) — **nicht** mehr Projekt 319 (das Hannah-Monorepo).

1. **Nie direkt auf `master` arbeiten.** Immer zuerst einen Feature-Branch anlegen.
2. **`CHANGELOG.md` parallel zu jeder Änderung pflegen**, in der `## **WORK IN PROGRESS**`-Sektion. Einträge grundsätzlich auf Englisch (Projektsprache) — Regel 2 galt schon vorher, wurde ab ~1.12.0 aber nicht mehr befolgt (Deutsch schlich sich ein), siehe #33. Format seit v1.13.1 im [Keep-a-Changelog](https://keepachangelog.com)-Stil: pro Kategorie eine Unterüberschrift (`### Added` / `### Changed` / `### Fixed` / `### Removed`, nur tatsächlich genutzte Kategorien), Einträge darunter als Bullet ohne Inline-Präfix. Breaking Changes: `**BREAKING:**`-Präfix am Zeilenanfang, in der inhaltlich passenden Kategorie (meist Changed/Removed). Jeder Eintrag endet mit `Refs #ID`. Ältere Releases (≤1.13.1) folgen noch dem alten Format (flache Liste, `Category: ...`-Präfix, teils Deutsch) — nicht rückwirkend umschreiben.
3. **Commits nur auf explizite Anfrage**, nie unaufgefordert.
4. **Pushen, wenn:** Arbeit abgeschlossen ist, eine Pause eingelegt wird, oder Arbeit gesichert werden soll.
5. **Landung auf `master` ausschließlich über Merge Request.** Nie direkt mergen.
6. **Für jede funktionale Änderung muss ein Work Item existieren** (GitLab Issue in diesem Projekt) — proaktiv vor Beginn der Umsetzung anlegen.
7. **Commit Messages referenzieren das Work Item** mit `Refs #ID`; **MR-Beschreibungen schließen es** mit `Closes #ID`.
8. Bezüge zum Monorepo (z.B. der Extraktions-Issue #106) per vollqualifizierter Referenz: `gessinger/voice/hannah#106`.

**Release-Tool:** `node scripts/release.js <major|minor|patch> [--dry-run] [--yes]` — automatisiert Versions-Bump anhand der `## **WORK IN PROGRESS**`-Sektion in `CHANGELOG.md`, Tag, Push, GitLab-API-Aufrufe (Projekt wird aus der Git-Remote-URL abgeleitet). Generisches Tool, nicht webui-spezifisch.

---

## Status

Aktueller Stand: siehe `CHANGELOG.md`. Offene Bugs/Features: GitLab Issues in diesem Projekt — nicht hier duplizieren.

---

## Bekannte Probleme & Workarounds

- **gunicorn ≥ 26 hat den `eventlet`-Worker entfernt** (`SUPPORTED_WORKERS` enthält ihn nicht mehr, eventlet selbst ist upstream deprecated). Falls async Worker mal nötig werden: `gevent`/`gevent_wsgi`/`gevent_pywsgi` sind noch unterstützt, `eventlet` nicht. Aktuell laufen sync-Worker — kein konkreter Bedarf für async identifiziert (keine SSE/Streaming-Seiten, kleiner Nutzerkreis).
- **Proto-Sync:** Stubs kommen aus dem `hannah-proto`-PyPI-Paket (seit #27/v1.11.1, siehe Überblick oben) — neue Proto-Version holen ist nur noch ein Versions-Bump in `requirements.txt` + `pip install -U hannah-proto`. Kein Submodule, kein lokaler Codegen, kein Re-Export-Shim mehr in diesem Repo zu pflegen.
