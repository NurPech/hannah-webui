# Changelog

All notable changes are documented here, in the [Keep a Changelog](https://keepachangelog.com/) style, English only.

<!--
    Placeholder for the next version (at the beginning of the line):
    ## **WORK IN PROGRESS**

    ### Added
    - ...

    ### Changed
    - ...

    ### Fixed
    - ...

    ### Removed
    - ...

    Only include the categories actually used. Breaking changes get a
    `**BREAKING:**` prefix within their category. Every entry ends with `Refs #ID`.
-->


## 2.16.1
### Changed
- Settings page: categories moved into a sidebar with a single content column, empty categories are hidden. String lists are edited as chips, and mappings with several keys per target (e.g. `category_words`) are grouped by target. Refs #87
- Own account page: split into the sidebar sections daily use (alarms, wake-up time), voice and account, in a single column. Alarms no longer have a one-time/recurring switch: selecting weekdays makes them recurring, otherwise the date applies. Refs #88

## 2.16.0
### Added
- Wake-up time per user (`night_end`): Hannah ends a user's sleep state automatically at this time, leaving it empty turns the function off. Editable on your own account page and on the user edit page. Refs #85

### Changed
- Raised the pin to `hannah-proto>=5.7.0`. Refs #85

## 2.15.4
### Changed
- The header navigation is grouped by purpose with subtle dividers (desktop only): daily use (Verlauf, Nachrichten), house & hardware (Räume, Gruppen, Satelliten, Geräte, BLE-Tags, Cars) and configuration & admin (Trigger, User, Settings, Logs). "Settings" moved from the middle of the hardware pages to the admin group. Refs #83

## 2.15.3
### Changed
- Boolean settings on `/settings` are shown as a Yes/No toggle switch instead of an "Advanced" raw JSON textarea. Refs #82

## 2.15.2
### Changed
- The components page lists identical entries once with a count (e.g. `×2`) instead of repeating them. The WebUI runs two gunicorn workers that both report themselves to Core, so it used to show up as two identical rows. Entries that differ in version or status stay separate. Refs #80

## 2.15.1
### Changed
- The components page is no longer a menu entry: the WebUI version number at the top left of the header is now the link to it (trust level 10 and up, plain text below, highlighted while on the page). Refs #78
- Raised the pin to `hannah-grpc-lib>=0.13.0`, so the WebUI reports its hostname to Core. Refs #79
- The components page and the update banner show versions without a leading `v` (public versions arrive as tag names like `v0.102.6`, running ones without), so both columns look alike. Display only. Refs #77

## 2.15.0
### Added
- Subtle update banner for admins (trust level 10) on every page when Hannah Core reports a component with an update available. It links to the new components page and is cached for a minute per process, so it never costs a gRPC call per page view and never breaks a page when Core cannot answer. Refs #76
- Components page (`/components`, trust level 10, nav entry "Komponenten") listing every running component instance with its version, the latest public version and the comparison status. A component newer than the public version is shown neutral, without public versions (`latest_available = false`) only the running versions are shown, and a Core that cannot report versions (no `GetComponentVersions`, or only `hannah.v1`) gets a hint instead of an error page. Refs #76

### Changed
- Raised the pins to `hannah-proto>=5.6.0` and `hannah-grpc-lib>=0.12.1` for `GetComponentVersions`. Refs #76

## 2.14.1
### Added
- gunicorn logs the effective TLS state at startup (enabled/disabled, raw `HANNAH_WEBUI_TLS_ENABLED` value, whether a config file is present), so unexpected `[SSL: HTTP_REQUEST]` warnings can be traced to their cause. Refs #73

### Changed
- gunicorn now runs the `gthread` worker class (2 workers x 4 threads) instead of sync workers, so a stalled or half-open connection no longer blocks a whole worker until the 60 s timeout kills it. Refs #72

### Fixed
- Disabled gunicorn's control socket, which failed at container startup with `Permission denied: '/home/appuser'` (the image user has no home directory) and is not used here. Refs #72

## 2.14.0
### Added
- Changed: WebUI names itself and its version in every call to Hannah Core, so Core can tell which version is connected and name it in its notice about outdated components. Requires `hannah-grpc-lib` 0.9 (below 0.10.0) (Refs #397)
- Changed: WebUI tells Hannah Core every 30 seconds that it is running, so Core still knows it when it holds no open connection. Needs a Core that knows the call, an older Core is left alone after one log line. Requires `hannah-grpc-lib` 0.10 (below 0.11.0) (Refs #399)

## 2.13.0
### Changed
- The WebUI now speaks the new `hannah.v2` API to Hannah Core and the log collector. Against a Core that only knows `hannah.v1` it keeps working (calls are translated), but a Core older than `hannah.v1`, which predates the versioned API, is no longer supported. Requires `hannah-proto>=5.2.0` and `hannah-grpc-lib>=0.8.1`. Refs #71
- The trigger editor offers the slots of a device by the identifier the adapter gives them (for ioBroker the state ID) instead of building it from the device ID and a state key. Slots without an identifier cannot be used in triggers and are not listed; states can still be typed in as free text. Triggers compare the raw value of the state, which can differ from the normalized value the device overview shows. Refs #71
- The device overview shows each device with its class (and window/door subtype), whether it is reachable, and its slots with a readable name, identifier, value and whether it can be written. Refs #71

## 2.12.1
### Added
- A footer link to the [Hannah docs](https://hannah-docs.leonie.network) on every page. Refs #60
- The device overview links to the [Smart-Home-Integration docs](https://hannah-docs.leonie.network/manual/smart-home-integration/), which explain canonicalKeys and the `common.custom` override. Refs #60

### Changed
- Moved the Smart-Home-Integration docs link from the Settings page (whose ioBroker category no longer exists) to the device overview, where canonicalKeys are actually shown. Refs #60

## 2.12.0
### Added
- Read-only device overview at trust level 10: every room, device and state with its current value, type and writability, exactly as Hannah Core sees it (not ioBroker directly) — helps debugging cases where the WebUI/Core value has drifted from ioBroker's. Refs #68
- "Chat with Hannah" at `/chat`: a standalone chat window (no WebUI nav/frame, works in its own browser window) that talks to Hannah via the new `SubmitText` RPC. Without connecting it works as a guest, same as any unlinked channel; "Verbinden" logs in via the normal WebUI session once and links the browser to your account through a permanent token stored in its own localStorage (service `webchat`) — no OAuth flow, no expiry, revoke only by deleting the linked account. Refs #70

### Changed
- The satellite display name field no longer shows the device ID as a placeholder, and its submit button is now labeled "Setzen" instead of an icon-only arrow. Refs #69
- Bumped the `hannah-proto` pin to 4.7.1. Refs #68
- The Settings page now links from the ioBroker category to the [Smart-Home-Integration docs](https://hannah-docs.leonie.network/manual/smart-home-integration/), which explain canonicalKeys and the `common.custom` override. Refs #60

## 2.11.0
### Changed
- The WebUI talks to Hannah Core and the log collector over their versioned API `hannah.v1`. With an older Hannah Core or log collector it falls back to the previous API on its own and logs a warning that it should be updated, so the WebUI can be updated first. Refs #67
- Log shipping to the log collector moved from `hannah-logging` to its successor `hannah-grpc-lib` 0.6.0. Refs #67

## 2.10.0
### Added
- Log bundle download for trust level 10: a "Logs" button in the top menu opens a dialog to pick components, include transcripts and metadata (both left out by default) and limit the time range, then downloads the logs as a `tar.gz` archive from the log collector that Hannah announces. The button only shows while Hannah announces a log collector. Refs #66

## 2.9.1
### Added
- The WebUI logs its version at startup, also in the regular installation. Refs #65

### Fixed
- The log shipping added in 2.9.0 now also runs in the regular installation (systemd and Docker). Before, it was only active in the local development server, so no WebUI logs reached the log collector. Refs #65
- Passwords, tokens and keys from the WebUI configuration are now masked before a log line is sent to the log collector. Refs #65
- WebUI logs are no longer marked as metadata. They contain no personal data, so a log export that leaves out metadata keeps them. Refs #65

## 2.9.0
### Added
* Added: WebUI can send its logs to the log collector as well as soon as Hannah reports a log collector. The usual log output stays as it is, and without the setting nothing changes. Since VoiceID's logs are about people, they are marked as metadata, so a log export can leave them out

## 2.8.0
### Added
- Link a Microsoft Entra account in `/me`, analogous to Telegram: OIDC authorization code flow with PKCE via `msal` against a single-tenant app registration, verified by the WebUI itself — Core only receives the ID token's `oid` as a `LinkAccount(service="entra")` (with `oid`/`tid`/`preferred_username`/`name` as provider payload). Configured via `entra_client_id`/`entra_client_secret`/`entra_tenant` (`HANNAH_WEBUI_ENTRA_*` for Docker); redirect URI is `https://<webui-host>/me/entra/callback`. Refs #62
- Link a Telegram account in `/me` via a deep link to the bot instead of the Login Widget: shown whenever Core reports a connected Telegram adapter that supports linking (`GetChannels`); the button fetches a one-time link from Core (`CreateLinkToken`, `https://t.me/<bot>?start=<token>`), the adapter redeems it on `/start`, and `/me` polls until the link shows up. Needs no bot token, domain or TLS on the WebUI side. The Login Widget stays as a fallback while no adapter is connected; a Core without `GetChannels` simply hides the deep link. Refs #63

### Changed
- Requires `hannah-proto>=4.3.0`. Refs #63

## 2.7.3
### Fixed
- Bumped `hannah-proto` to `>=4.2.1` and `grpcio` to `>=1.84.0` — older `grpcio` installs hard-fail at import with a `RuntimeError` from the generated `hannah_pb2_grpc.py` version check, crash-looping the whole service (`gunicorn` exits with status 3 before it can even bind).

## 2.7.2
### Added
- Native TLS termination via a `tls.enabled`/`cert_file`/`key_file` config section (`HANNAH_WEBUI_TLS_ENABLED`/`_CERT_FILE`/`_KEY_FILE` for Docker). With no cert/key given, a self-signed certificate (~500 year validity) is generated on first start and persisted — under `/var/lib/hannah-webui/tls/` for systemd, `/data/tls/` for Docker (new `/data` volume) — so restarts and updates never invalidate a client's trust decision. Required for the Telegram Login Widget flow in `/me`, which needs HTTPS but doesn't validate the certificate's CA chain. Refs #61

### Changed
- systemd unit now starts gunicorn via `--config gunicorn.conf.py` instead of inline `--workers`/`--bind`, unifying it with the Docker startup path so `gunicorn.conf.py` (incl. TLS wiring) applies to both. Refs #61

## 2.7.1
### Changed
- Presence source editor: the `ble_tag` reference is now a dropdown of the user's own BLE tags (from `/ble-tags`, matched by MAC address) instead of a free-text field duplicating that existing user assignment. `iobroker_state` stays free text. Refs #59

## 2.7.0
### Added
- No-Code editor for per-user presence sources (ioBroker state / BLE tag, home/away confidence, enabled toggle), reachable from the user edit page. Refs #59

### Changed
- Bump `hannah-proto` to >=4.1.0 for the new `PresenceSource` CRUD RPCs (`gessinger/voice/hannah#294`). Refs #59

## 2.6.1
### Added
- Trigger-target dropdowns (trigger scope + per-row "Ansage" action) gained a third option "Angesprochener Satellit", sending Core's `__self__` sentinel — resolves at runtime to whichever satellite actually triggered the phrase, alongside the existing "Alle Satelliten"/specific-satellite choices. Refs #58

## 2.6.0
### Fixed
- Trigger scope and the "Ansage" action's destination sent the now-removed `room` field on `CreateTriggerRequest`/`UpdateTriggerRequest`, broken against the already-installed `hannah-proto` 4.0.0. Both now use the renamed `target` field and address a satellite instead of a room — trigger editor dropdowns list satellites, not rooms. Refs #57

## 2.5.2
### Fixed
- Trigger overview page rendered `set_presence` actions as a blank "Setze &nbsp;=&nbsp;" line instead of the resident and status, since it only knew the `say`/`set_state` action shapes. Now shows e.g. "Setze Anwesenheit von Leonie = Schläft". Refs #56

## 2.5.1
### Fixed
- CI: `normalize-manifest` pinned `quay.io/skopeo/stable:latest` to a digest that quay.io later garbage-collected under that mutable tag, breaking every tagged pipeline ("image ... not found"). Switched to the immutable `v1.22.2-immutable` tag, which quay.io publishes specifically so digest-pinning tools like Renovate don't hit this. Refs #55

## 2.5.0
### Added
- "Anwesenheit setzen" action type in the trigger "Dann"-builder: sets a resident's presence state (home/away/asleep/awake) via the new `set_presence` action key — no gRPC change, just a new key in the existing JSON action list. Refs #54

## 2.4.0
### Added
- "Lerne meine Stimme" action on `/me`: starts Core's guided voice-enrollment dialog on a chosen (connected) satellite via the new `StartVoiceEnrollment` RPC (`hannah-proto` 3.9.0). Self-enrollment needs no trust level; enrolling another user is additive and requires trust level 10. Refs #52

## 2.3.4
### Fixed
- Wrong login credentials (unknown username, or wrong password for a known user) now show the normal "Ungültige Zugangsdaten." message again instead of the "Hannah Core nicht erreichbar" error page — Core now rejects both cases with a gRPC-level `UNAUTHENTICATED` status instead of `resp.found=False`, and `HannahClient.login()` didn't account for that. Refs #51

## 2.3.3
### Changed
- Settings and User pages are more compact and visually consistent: Settings now lays out its category cards in a two-column grid (was a single full-width column) with a tightened typographic hierarchy (uppercase category label, bold setting name); the User table merges its two separate action columns into one right-aligned "Aktionen" column and shows trust-level as a pill badge instead of a bare number.

## 2.3.2
### Added
- `docker-compose.example.yml` alongside the existing `docker run` example in the README. Refs #50

## 2.3.1
### Changed
- README now covers the full feature set, a pages/permissions table, and configuration/deployment in more depth; added `docs/usage.md` with a per-page usage walkthrough. Refs #49

## 2.3.0
### Added
- New "Nachrichten" page: a personal, passive message mailbox (hannah#234) with a bidirectional reply flow (hannah#237) — list own messages (sender name or "System" for `sender_user_id=0`, source, timestamp), reply inline (only for user-sent messages, not system notifications), send a new message to any other user, and delete individually. Nav shows a badge with the pending count. Requires `hannah-proto>=3.7.1`. Note: the sender currently gets no copy of their own sent message (Core-side, may be added later), so this is an inbox view, not a full two-sided chat transcript. Refs #48

## 2.2.1
### Fixed
- The Activity Log page's pagination only had a "Ältere anzeigen" (older) link — no way back to newer entries except the browser's back button. Adds a "Vorherige Einträge" link, tracking visited cursors as a breadcrumb stack in the query string (`ListActivityLogRequest` only exposes a forward `before_id` cursor, no reverse one). Refs #47

## 2.2.0
### Added
- New "Verlauf" (Activity Log) page, listing every user's own logged interactions (transcript, resolved channel, intent, answer text) with cursor-based pagination and inline audio playback for entries that have it — `StreamActivityAudio`'s raw PCM is buffered server-side and served as `audio/wav`. Trust-level-10 users additionally get a filter to view another user's log. Requires `hannah-proto>=3.4.0`. Refs #46

## 2.1.1
### Fixed
- `connect()` now correctly chains `ProtocolVersionClientInterceptor` and the new `CompatVersionSyncClientInterceptor` (per-message `x-compat-version` check, `hannah-proto>=3.3.0`) via `grpc.intercept_channel()` — the previous attempt passed `interceptors=` as a keyword (invalid signature) and used the `grpc.aio` (async) interceptor variant, incompatible with this repo's synchronous gRPC client. Refs #45

## 2.1.0
### Changed
- The header status dot next to the "Hannah" logo now turns red on the "Core nicht erreichbar" error page instead of always showing green regardless of actual reachability. Refs #44

## 2.0.0
### Changed
- **BREAKING:** Groups now reference satellites directly instead of rooms (`hannah-proto>=2.0.1`, `Group.satellites` replaces `Group.rooms`, `SetGroupSatellites` replaces `SetGroupRooms`). The group edit form lists satellites to assign instead of rooms; the room→groups badge on `/rooms` is now derived from which room each group's satellites currently sit in. Refs #43

## 1.16.2
### Changed
- Bumped `hannah-proto` pin to `>=1.0.2`. Refs #42

## 1.16.1
### Changed
- Tailwind CSS is now built locally (standalone CLI, purged/minified) instead of loaded from the Play CDN — no outbound-internet dependency to render, and fits the PWA's self-contained goal better. Built fresh on every CI run (`build-tailwind` job) and passed as a build artifact to `container-build`/`upload`; not committed. Refs #41

### Fixed
- Two spots built Tailwind classes dynamically from a variable (`bg-{{ color }}-500/10` in `_macros.html`'s `pill()` macro and `base.html`'s flash-message styling) — invisible under the Play CDN's DOM-scanning JIT, but would've silently lost all color styling under the new static build, which only generates classes it finds as complete literal strings in the source. Refs #41

## 1.16.0
### Added
- PWA support: the WebUI is now installable (Add to Home Screen / desktop install) via a web app manifest, generated icon set, and a minimal service worker that only satisfies installability criteria — no offline caching, since the app is a thin client over live gRPC data from Core. Refs #40

## 1.15.1
### Changed
- Satellites page's FollowUp toggle now uses the same "An"/"Aus" pill-button pattern as the alarm enable toggle instead of a native checkbox. Refs #39
- Weekday pickers (alarm creation, trigger "Tage" condition) restyled from plain checkboxes to selectable pill chips; trigger weekday labels unified to the abbreviated form (`Mo`, `Di`, …) already used for alarms. Refs #39

## 1.15.0
### Added
- Satellites page now has a "FollowUp" toggle per satellite, controlling whether the mic reopens after a Smalltalk answer instead of waiting for wake-word/PTT again. Refs #38

### Changed
- Bumped `hannah-proto` pin to `>=0.5.4` for the new `Satellite.smalltalk_followup_listen` field and `SetSatelliteSmalltalkFollowup` RPC. Refs #38

## 1.14.0
### Added
- Satellites page now shows firmware version and an "Update" button (trust level 10+): the connected/offline status dot turns amber when a newer firmware is available, and the button fires Core's `TriggerFirmwareUpdate` RPC. Refs #37

### Changed
- Bumped `hannah-proto` pin to `>=0.5.3` for the new `Satellite.firmware_version`/`update_available`/`new_version` fields and `TriggerFirmwareUpdate` RPC. Refs #37

## 1.13.6
### Fixed
- `deploy/install.sh` was tracked in git without the executable bit — `curl | bash` worked regardless, but running the extracted script directly (e.g. `--uninstall`) failed with `Permission denied`.

## 1.13.5
### Fixed
- `deploy/install.sh` no longer hard-fails when `UPDATE_SERVER_TOKEN` is unset, same fix as Core.

### Added
- `deploy/install.sh` now checks it's running as root before attempting any privileged operation, instead of failing partway through with a confusing permission error

## 1.13.4
### Changed
- Trigger editor's "Wenn" label and a new hint under the days picker now explain that a time condition acts as an additional AND-gate over the rest of the (still OR-connected) "Wenn" group — previously implied everything was plain OR, which pointed users toward the "Und" block instead of just adding a second "Wenn" row. Refs #36

## 1.13.3
### Fixed
- "Und" condition on a trigger's time-type "Wenn" row was silently dropped instead of being sent to Core — `_attach_also_unless()` only attached it to conditions with a `state` key. Core now evaluates `also` for time conditions too (time acts as an additional AND-gate), so the webui no longer needs the restriction. Refs #35

## 1.13.2
### Fixed
- Trigger list showed a blank pill for phrase-only conditions (the former Routinen, e.g. `nachtlicht`/`gute_nacht`/`regenbogen`) — the pill template only handled `time`/`state`, not `phrase`. Now shows the quoted phrase, and a condition with no label at all no longer renders an empty pill. Refs #34

## 1.13.1
* Changed: CI now uses the shared `test-changelog` component from `hannah-components` instead of its own inline job — same discipline, now covers any source change instead of the previous fixed file pattern
* Changed: CI now uses the shared `upload-base`/`upload-notes` components from `hannah-components` instead of its own inline `upload` job's notes-upload block
* Changed: Trigger-Editor's "Dann"-Geräte-Dropdown blendet States aus, die laut `DeviceInfo.state_writable` (neu in `hannah-proto>=0.5.2`) nicht beschreibbar sind — z.B. Fenster-/Tür-/Temperatursensoren, die ohnehin nicht gesetzt werden können. "Wenn"/"Und"/"Außer wenn" zeigen weiterhin alle States, da nicht-schreibbare Sensoren dort als Bedingung sinnvoll sind. Refs #32

## 1.13.0
* **Breaking:** Routinen-Verwaltung (`/routines`) entfernt — Routinen und Trigger waren zwei separate Systeme mit stark überlappendem Aktionsmodell (siehe `gessinger/voice/hannah#139`). Core hat Routinen zugunsten eines neuen Trigger-Bedingungstyps `phrase` (Sprachphrase, Substring-Match) aufgelöst und die `GetRoutines`/`CreateRoutine`/`UpdateRoutine`/`DeleteRoutine`-RPCs entfernt. Bestehende Routinen migriert Core serverseitig in Trigger — kein WebUI-seitiger Migrationsschritt nötig. Refs #28
* Added: Trigger-Editor's "Wenn"-Zeilen bekommen einen dritten Bedingungstyp "Phrase" neben "Zustand"/"Uhrzeit" — deckt ab, was vorher die Routinen-Verwaltung konnte (gesprochener Text löst den Trigger aus, Actions/Und/Außer-wenn funktionieren unverändert mit). Refs #28
* Changed: Trigger-Editor's "Dann"-Zeilen bekommen die gleiche No-Code-Behandlung wie #16 — "Gerät setzen"-Aktionen nutzen jetzt die Geräte-Dropdown-Kette (Auslöser + typgefiltertes Wert-Widget, Freitext-Fallback) statt State-ID/Wert-Freitext, "Ansage"-Aktionen bekommen einen Raum-Dropdown (`GetRooms`) statt Freitext-Raum. Der Trigger-weite "Raum"-Dropdown (unten im Editor) wurde aus Konsistenzgründen ebenfalls auf denselben Dropdown umgestellt. "Dann"-Zeilen zeigen jetzt außerdem nur die zum gewählten Aktions-Typ passenden Felder (analog #29). Formularfeldnamen/Parsing unverändert. Refs #30

## 1.12.1
* Changed: Trigger-Editor's "Wenn"-Zeilen zeigen jetzt nur noch die Felder, die zum gewählten Typ passen — Geräte-Auslöser/Vergleich/Wert bei "Zustand", Uhrzeit/Tage bei "Uhrzeit" — statt immer alle gleichzeitig. Refs #29

## 1.12.0
* Added: Trigger-Editor's "Wenn"/"Und"/"Außer wenn"-Zustandsbedingungen bekommen eine Dropdown-Kette (Gerät → Vergleich → Wert) statt einer freien ioBroker-State-ID — Vergleichsoperatoren und Werteingabe passen sich clientseitig an den Typ des gewählten States an (Boolean → An/Aus, Numeric → Zahl + größer/kleiner, Enum/Color → Dropdown aus den erlaubten Werten). Der bisherige Freitext-Modus bleibt pro Zeile per Toggle erhalten (Fallback für States, die zu keinem bekannten Gerät gehören) und ist weiterhin das, was tatsächlich gespeichert wird — keine Änderung am `when`/`also`/`unless`-JSON-Format. Braucht `hannah-proto>=0.4.0` (`StateType`/`EnumValues` in `shared.proto`, `DeviceInfo.state_types`/`state_enum_values` in `device_control_menu.proto`). Refs #16

## 1.11.1
* Changed: proto stubs now come from the published [`hannah-proto`](https://pypi.org/project/hannah-proto/) package instead of the git-submodule/local-codegen pattern — `.gitmodules`, `proto/` submodule, `hannah_webui/proto/*` generated stubs and `scripts/gen_proto.sh` removed; imports moved from `hannah_webui.proto` to `hannah_proto`. Refs #27

## 1.11.0
* Changed: bumped `proto` submodule to v0.3.0 (adds the `PROTO_VERSION` file/CI gate upstream; no `.proto` schema changes). `gen_proto.sh` now also copies `proto/PROTO_VERSION` into `gen/hannah/PROTO_VERSION` for embedding (#4)
* Added: gRPC client interceptor attaches the current `PROTO_VERSION` as `x-proto-version` metadata on every outgoing call to Hannah, so a protocol version mismatch can be rejected at runtime (#4)

## 1.10.1
* Fix: on the Cars card, "Bearbeiten"/"Löschen" sat top-right next to the title and looked stranded whenever the home address wrapped to multiple lines, growing the card below them. Moved into their own footer row below the owner pills, with a divider — stays put regardless of text length. Refs #26

## 1.10.0
* Internal: `app.py` (1059 lines, every route as a nested function inside `create_app`) split into Flask Blueprints — one module per route group under `hannah_webui/blueprints/` (`auth`, `me`, `rooms`, `groups`, `satellites`, `settings`, `ble_tags`, `cars`, `routines`, `triggers`, `users`), plus `extensions.py` (`TRUST_LEVELS`, `login_required`/`trust_level_required`, `current_app`-based `hannah` access instead of closure capture) and `route_helpers.py` (the No-Code parsing/formatting helpers). `app.py` is now 93 lines. No user-visible change — endpoint names changed internally (e.g. `rooms` → `rooms.rooms`), all templates updated accordingly. Refs #10

## 1.9.4
* Changed: `proto/*.proto` replaced with a git submodule pointing to [hannah-proto](https://dev.kernstock.net/gessinger/voice/hannah-proto) (pinned to a release tag), instead of a manually synced copy. `scripts/gen_proto.sh` needs no path change — `proto/` is now the submodule itself, same location as before. Added `tests/test_proto_reexport.py`, a regression test walking every scope-split `*_pb2` module and asserting nothing is missing from `hannah_pb2` (Refs #24)

## 1.9.3
* Fix `scripts/gen_proto.sh` after Core split `hannah.proto` into multiple scope files (`proto/*.proto` synced from `gessinger/voice/hannah#44`): two quoting bugs left the glob unexpanded and broke stub generation entirely. Also ports Core's `hannah/proto/__init__.py` re-export patch to `hannah_webui/proto/__init__.py`, so `hannah_pb2.Car`/`hannah_pb2.User`/etc. keep working even though those messages now live in `control_pb2`/`user_registry_pb2`/etc. — no call sites in `app.py`/`grpc_client.py` needed to change. Refs #23

## 1.9.2
* Cars get their own `name` field instead of showing the technical `topic_prefix` (e.g. `javascript/0/virtualDevice/Auto/Leonie/Auto1`) as the card title — display name now on top, `topic_prefix` as a small mono line below. New name field in `car_edit.html` and the "New Car" form. Requires Core's new `Car.name` field (`proto/hannah.proto` synced, `gessinger/voice/hannah#123`). Refs #22

## 1.9.1
* Settings bekommen typspezifische No-Code-Editoren statt eines rohen JSON-Textareas: der Render-Typ wird rein clientseitig aus der Form des JSON-decodierten Werts abgeleitet (kein neues Core-Feld) — ein String wird zum Text-Editor mit echten Zeilenumbrüchen (behebt das kaputte `\n`-Escaping bei `llm.system_prompt`), eine Liste von Strings zum Zeilen-Builder (`nlu.*`), ein Objekt mit String-Values zum Key-Value-Grid (`iobroker.state_names`). Alles andere fällt weiterhin auf das rohe JSON-Textarea zurück ("Erweitert"). Refs #21

## 1.9.0
* Responsive Design (Teil 1): `/rooms`, `/users` und `/ble-tags` zeigen auf Mobile jetzt gestapelte Karten statt der breiten Tabelle (`hidden sm:table` / `sm:hidden` Dual-View, kein JS). `/groups` und `/cars` waren als Card-Grid bereits responsive. Satelliten/Routinen/Trigger/Settings folgen in eigenen Tickets. Refs #19
* Responsive Design (Teil 2): `/satellites` bekommt das gleiche Dual-View — letzte verbliebene Tabelle mit mehreren Inline-Forms pro Zeile (Anzeigename, Raum, Besitzer). Routinen, Trigger und Settings sind bereits Card-basiert und brauchen aktuell keine Anpassung. Refs #20

## 1.8.1
* Friendly error pages instead of Flask's default 500: an unreachable Hannah Core (`grpc.RpcError`) now renders a dark-theme "Core nicht erreichbar" page (503), unknown routes get a themed 404, and any other unhandled exception gets a generic 500 page instead of a raw traceback/default error text. Also fixes `HannahClient.login()` swallowing `grpc.RpcError` into a misleading "Ungültige Zugangsdaten" — Core being down now shows the "not reachable" page instead of looking like a wrong password. Refs #18

## 1.8.0
* Fix: the alarm creation form on `/me` (#13) offered an "Alle" (all satellites) option for the satellite dropdown — Core's `CreateAlarm` RPC requires a concrete `satellite_id` and rejects that. Dropdown is now required with no empty option; `create_alarm()` also validates server-side since the browser's `required` isn't the only line of defense. Refs #15
* BLE-Tags and Cars get their own admin pages (`/ble-tags`, `/cars`) instead of the generic Settings JSON-textarea, backed by Core's new dedicated models (Core #115): `GetBleTags`/`CreateBleTag`/`UpdateBleTag`/`DeleteBleTag` and `GetCars`/`CreateCar`/`UpdateCar`/`DeleteCar`. BLE-Tags are a single-page row list (MAC/label/owner); Cars are a card list + a dedicated edit page for the owner checkboxes (`owner_user_ids` is a list). Both admin-only (trust level 10), same as Settings. **Breaking (internal only):** `CreateSetting`/`DeleteSetting` were removed from Core along with this — the generic "create a new setting" and "delete a setting" UI in `/settings` is gone, since `ble.tags`/`cars` were the only settings ever created/deleted that way; the remaining settings (`nlu`, `iobroker.state_names`, `llm.system_prompt`) are always pre-seeded. Refs #12

## 1.7.1
* The WebUI now knows its own version: CI stamps a `VERSION` file at build time (both the Docker image and the systemd tarball, next to `main.py`) instead of committing it to git history — `release.js` bumps the changelog before the tag exists, so it can't be the source of truth. New `/version` JSON endpoint and a small version badge next to the "Hannah" logo in the header; local dev without a CI-stamped file shows "dev". Refs #14

## 1.7.0
* CI: new `test:changelog` job fails MR pipelines that touch `hannah_webui/`, `proto/`, or the deploy/entrypoint files without also touching `CHANGELOG.md` — enforces git workflow rule 2 (CLAUDE.md) instead of relying on remembering it.
* Alarm/Wecker management: `/me` now has a third card listing the logged-in user's own alarms (time, weekdays or one-off date, label, satellite, enable/disable toggle, delete) plus a form to create new ones (one-off vs. recurring), backed by the new `GetAlarms`/`CreateAlarm`/`UpdateAlarm`/`DeleteAlarm` RPCs (Core #4). Personal data scoped to `session['user_id']` like the rest of `/me` — no trust-level gate, no new nav entry. Refs #13

## 1.6.2
* Fix: `oauth.telegram.org`'s link-based auth flow (introduced in 1.6.1) appends the signed result as a URL fragment (`#tgAuthResult=...`), not a query string — fragments never reach the server, so every Telegram (re-)linking failed with "ungültige oder abgelaufene Signatur." `/me` now has a small inline script that decodes the fragment client-side and forwards it to the callback as a proper query string. Refs #11

## 1.6.1
* Fix: the Telegram Login Widget's `data-auth-url` rendered as `http://` instead of `https://` in production (gunicorn behind a TLS-terminating reverse proxy, no `ProxyFix`/`X-Forwarded-Proto` handling) — Telegram silently rejects non-HTTPS auth-urls for public domains, so linking looked like it worked but never actually called back. Forces `https` explicitly on that one URL now. Refs #9
* `/me`'s password-change and linked-accounts cards moved into a two-column grid instead of full-width stacked cards; password inputs no longer stretch edge to edge. Replaced the default Telegram Login Widget (a cross-origin iframe with no color control) with Telegram's link-based auth flow (`oauth.telegram.org/auth`) so the trigger button can be styled to match the dark theme. Refs #7

## 1.6.0
* Account linking: `/me` now has a "Verknüpfte Konten" section to link/unlink a Telegram account via the [Telegram Login Widget](https://core.telegram.org/widgets/login). The WebUI verifies the HMAC signature itself (new `telegram_bot_token`/`telegram_bot_username` config) and only reports the already-verified `account_id` to Core via `LinkAccount` — replaces the insecure bot-side `/verknuepfen <name>` trust model (gessinger/voice/hannah#70) for Telegram. Refs #7

## 1.5.0
* New `/me` page replaces the old index page as the logged-in landing page: greeting plus self-service password change (`/me/password`), no trust-level gate — only affects the logged-in user's own account. `/` now redirects to `/me`. First step towards hosting account-linking (Telegram/OAuth) there too. Refs #8

## 1.4.0
* Role-based access control: pages and actions are now gated by the logged-in user's `trust_level`. Regular users (trust ≥ 5) see Index, Rooms, Routines and Triggers (editing routines/triggers requires trust ≥ 7); everything else (Groups, Settings, Users, satellite ownership/deletion) requires trust ≥ 10 ("Admin"). Nav links and list/detail action buttons are hidden client-side to match; enforcement itself is server-side via a new `trust_level_required` decorator. Refs #6
* Satellites: regular users (trust ≥ 5) can now open the Satellites page, but only see satellites they own and can only reassign the room — deleting a satellite or changing its owner still requires trust ≥ 10. `SetSatelliteRoom`/`SetSatelliteDisplayName`/`SetSatelliteOwner`/`DeleteSatellite` now send a `requestor_id`, validated against ownership/trust-level by Core. Refs #6

## 1.3.1
* Adjust page width for better alignment

## 1.3.0
* Satellite management: delete a satellite from the database — new "Löschen" button (with confirmation dialog) in `satellites.html`, backed by the new `DeleteSatellite` RPC. Flash message on success/failure. Refs #5

## 1.2.0
* Satellite management: assign a satellite to a Person (User) as its owner, independent of its room — new "Besitzer" dropdown in `satellites.html`, backed by the new `SetSatelliteOwner` RPC (Core #31). Refs #4

## 1.1.1
* Delete links (`Löschen`) in `groups.html`, `routines.html`, `triggers.html` and `users.html` are now red by default instead of only on hover, for better visibility.
* Trigger editor: the "Tage" field of a "Wenn"-row (Uhrzeit type) is now a checkbox group (Montag–Sonntag) instead of a comma-separated text input — easier and more reliable on mobile. Form contract unchanged (still submits `when_days` as a comma-joined string via a small JS sync), no backend changes. Refs #3

## 1.1.0
* Redesigned `base.html` and `settings.html` with a dark-theme Tailwind look (CDN, no build step) instead of Bootstrap 5, modeled on the Hannah Update Server UI. First template migrated as part of the broader redesign; remaining templates still use Bootstrap until migrated. Refs #1
* Redesigned `rooms.html` with the same dark-theme Tailwind look. Refs #1
* Redesigned `satellites.html` with the same dark-theme Tailwind look. Refs #1
* Redesigned `groups.html` and `group_edit.html` with the same dark-theme Tailwind look. Refs #1
* Redesigned `login.html` and `index.html` with the same dark-theme Tailwind look. Refs #1
* Redesigned `users.html`, `user_create.html` and `user_edit.html` with the same dark-theme Tailwind look. Refs #1
* Redesigned `routines.html`, `routine_edit.html`, `triggers.html` and `trigger_edit.html` with the same dark-theme Tailwind look — last templates of the redesign. Refs #1
* Extracted the pill/badge markup into a `pill()` Jinja macro (`_macros.html`), used by `rooms.html`, `groups.html`, `users.html`, `routines.html` and `triggers.html` instead of copy-pasted markup. Closes #1

## 1.0.0
* Extracted from the Hannah monorepo (`gessinger/voice/hannah`, directory `webui/`) into its own repository — no functional changes. History before this point (the WebUI service skeleton from #27 through v0.46.1) lives in the monorepo's `CHANGELOG.md`. Refs gessinger/voice/hannah#106
* Added: Docker image build (Kaniko, multi-arch amd64/arm64) pushed to this repo's own Container Registry, as an alternative deployment path alongside the existing systemd/`install.sh` flow. No auto-update for the container path — versioning happens via the image tag. Refs gessinger/voice/hannah#105
