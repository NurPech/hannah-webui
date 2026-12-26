class TestLogin:
    def test_protected_route_redirects_to_login(self, client):
        resp = client.get("/rooms")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]

    def test_login_success_redirects_to_me(self, client):
        resp = client.post("/login", data={"username": "claude", "password": "claude"})
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/me")

    def test_login_failure_shows_error(self, client):
        resp = client.post("/login", data={"username": "claude", "password": "wrong"})
        assert resp.status_code == 200
        assert "Ungültige Zugangsdaten" in resp.get_data(as_text=True)


import hashlib
import hmac as hmac_mod
import time

from tests.conftest import TELEGRAM_BOT_TOKEN


def _sign_telegram_data(data, bot_token=TELEGRAM_BOT_TOKEN):
    data = dict(data)
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret_key = hashlib.sha256(bot_token.encode()).digest()
    data["hash"] = hmac_mod.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    return data


class TestTelegramAuthVerification:
    def test_valid_signature_accepted(self):
        from hannah_webui.route_helpers import _verify_telegram_auth
        data = _sign_telegram_data({"id": "123", "first_name": "Claude", "auth_date": str(int(time.time()))})
        assert _verify_telegram_auth(data, TELEGRAM_BOT_TOKEN) is True

    def test_tampered_payload_rejected(self):
        from hannah_webui.route_helpers import _verify_telegram_auth
        data = _sign_telegram_data({"id": "123", "first_name": "Claude", "auth_date": str(int(time.time()))})
        data["id"] = "999"
        assert _verify_telegram_auth(data, TELEGRAM_BOT_TOKEN) is False

    def test_expired_auth_date_rejected(self):
        from hannah_webui.route_helpers import _verify_telegram_auth
        data = _sign_telegram_data({"id": "123", "first_name": "Claude", "auth_date": "1000000000"})
        assert _verify_telegram_auth(data, TELEGRAM_BOT_TOKEN) is False

    def test_wrong_bot_token_rejected(self):
        from hannah_webui.route_helpers import _verify_telegram_auth
        data = _sign_telegram_data({"id": "123", "first_name": "Claude", "auth_date": str(int(time.time()))})
        assert _verify_telegram_auth(data, "other-secret") is False


class TestTelegramLinking:
    def test_callback_with_invalid_hash_shows_error(self, telegram_client):
        resp = telegram_client.get("/me/telegram/callback?id=123&first_name=Claude&auth_date=1&hash=bogus")
        body = telegram_client.get(resp.headers["Location"]).get_data(as_text=True)
        assert "ungültige oder abgelaufene Signatur" in body

    def test_callback_with_valid_hash_links_account(self, telegram_client):
        data = _sign_telegram_data({"id": "555", "first_name": "Claude", "auth_date": str(int(time.time()))})
        resp = telegram_client.get("/me/telegram/callback", query_string=data)
        assert resp.status_code == 302
        body = telegram_client.get("/me").get_data(as_text=True)
        assert "Trennen" in body
        assert "telegram-widget.js" not in body

    def test_login_link_uses_https_return_to_me_page(self, telegram_client):
        """Telegram silently rejects non-HTTPS return_to urls on public domains — this must
        hold even though gunicorn itself serves plain HTTP behind a TLS-terminating
        reverse proxy that doesn't forward X-Forwarded-Proto. return_to must point at /me
        (not /me/telegram/callback) because Telegram appends the result as a URL *fragment*,
        which never reaches the server — only a real page with the tgAuthResult-decoding
        script (below) can pick it up client-side."""
        body = telegram_client.get("/me").get_data(as_text=True)
        assert "oauth.telegram.org/auth?" in body
        assert "return_to=https%3A%2F%2Flocalhost%2Fme" in body

    def test_me_page_decodes_tg_auth_result_fragment(self, telegram_client):
        body = telegram_client.get("/me").get_data(as_text=True)
        assert "tgAuthResult" in body
        assert "/me/telegram/callback" in body

    def test_unlink_removes_account(self, telegram_client):
        data = _sign_telegram_data({"id": "555", "first_name": "Claude", "auth_date": str(int(time.time()))})
        telegram_client.get("/me/telegram/callback", query_string=data)

        telegram_client.post("/me/telegram/unlink")
        body = telegram_client.get("/me").get_data(as_text=True)
        assert "Trennen" not in body


class TestTelegramDeepLink:
    @staticmethod
    def _telegram_channel(supports_link=True):
        from hannah_proto.v2 import hannah_pb2
        return hannah_pb2.ChannelInfo(service="telegram", display_name="Telegram", supports_link=supports_link)

    def test_no_adapter_hides_deep_link(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "/me/telegram/link" not in body

    def test_adapter_without_link_support_hides_deep_link(self, logged_in_client, hannah):
        hannah._channels = [self._telegram_channel(supports_link=False)]
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "/me/telegram/link" not in body

    def test_adapter_with_link_support_shows_deep_link(self, logged_in_client, hannah):
        hannah._channels = [self._telegram_channel()]
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "/me/telegram/link" in body

    def test_deep_link_takes_precedence_over_widget(self, telegram_client, hannah):
        hannah._channels = [self._telegram_channel()]
        body = telegram_client.get("/me").get_data(as_text=True)
        assert "/me/telegram/link" in body
        assert "oauth.telegram.org/auth?" not in body

    def test_get_channels_error_degrades_gracefully(self, logged_in_client, hannah, monkeypatch):
        import grpc

        def boom():
            raise grpc.RpcError()
        monkeypatch.setattr(hannah, "get_channels", boom)
        resp = logged_in_client.get("/me")
        assert resp.status_code == 200
        assert "/me/telegram/link" not in resp.get_data(as_text=True)

    def test_link_redirects_to_deep_link(self, logged_in_client, hannah):
        hannah._channels = [self._telegram_channel()]
        resp = logged_in_client.post("/me/telegram/link")
        assert resp.status_code == 302
        assert resp.headers["Location"] == "https://t.me/HannahBot?start=tok123"

    def test_link_without_adapter_shows_error(self, logged_in_client):
        resp = logged_in_client.post("/me/telegram/link")
        body = logged_in_client.get(resp.headers["Location"]).get_data(as_text=True)
        assert "Kein Adapter für telegram verbunden" in body

    def test_linked_accounts_reports_telegram_once_linked(self, logged_in_client, hannah):
        assert logged_in_client.get("/me/linked-accounts").get_json() == {}
        hannah.link_account(1, "telegram", "555")
        assert logged_in_client.get("/me/linked-accounts").get_json() == {"telegram": "555"}


class TestEntraLinking:
    def test_not_configured_shows_hint(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "Microsoft-Entra-Verknüpfung ist auf diesem Server nicht konfiguriert" in body
        assert "/me/entra/login" not in body

    def test_configured_shows_connect_link(self, entra_client):
        body = entra_client.get("/me").get_data(as_text=True)
        assert "/me/entra/login" in body

    def test_login_redirects_to_entra_with_https_callback(self, entra_client, entra_app):
        resp = entra_client.get("/me/entra/login")
        assert resp.status_code == 302
        assert resp.headers["Location"].startswith("https://login.microsoftonline.com/")
        assert entra_app.initiate_kwargs["redirect_uri"] == "https://localhost/me/entra/callback"

    def test_callback_links_oid(self, entra_client, hannah):
        entra_client.get("/me/entra/login")
        resp = entra_client.get("/me/entra/callback?code=x&state=abc")
        assert resp.status_code == 302
        user = next(u for u in hannah.get_users() if u.id == 1)
        assert user.linked_accounts["entra"] == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        body = entra_client.get("/me").get_data(as_text=True)
        assert "Microsoft-Entra-Konto verknüpft" in body
        assert "/me/entra/unlink" in body

    def test_callback_without_pending_flow_fails(self, entra_client, hannah):
        resp = entra_client.get("/me/entra/callback?code=x&state=abc")
        body = entra_client.get(resp.headers["Location"]).get_data(as_text=True)
        assert "keine laufende Anmeldung" in body

    def test_callback_state_mismatch_fails(self, entra_client, entra_app):
        entra_app.error = ValueError("state mismatch")
        entra_client.get("/me/entra/login")
        resp = entra_client.get("/me/entra/callback?code=x&state=evil")
        body = entra_client.get(resp.headers["Location"]).get_data(as_text=True)
        assert "Microsoft-Entra-Verknüpfung fehlgeschlagen" in body
        assert "/me/entra/unlink" not in body

    def test_callback_error_response_fails(self, entra_client, entra_app):
        entra_app.result = {"error": "access_denied"}
        entra_client.get("/me/entra/login")
        resp = entra_client.get("/me/entra/callback?error=access_denied&state=abc")
        body = entra_client.get(resp.headers["Location"]).get_data(as_text=True)
        assert "Microsoft-Entra-Verknüpfung fehlgeschlagen" in body

    def test_callback_foreign_tenant_fails(self, entra_client, entra_app):
        entra_app.result["id_token_claims"]["tid"] = "99999999-0000-0000-0000-000000000000"
        entra_client.get("/me/entra/login")
        resp = entra_client.get("/me/entra/callback?code=x&state=abc")
        body = entra_client.get(resp.headers["Location"]).get_data(as_text=True)
        assert "fremden Tenant" in body

    def test_unlink_removes_account(self, entra_client):
        entra_client.get("/me/entra/login")
        entra_client.get("/me/entra/callback?code=x&state=abc")
        entra_client.post("/me/entra/unlink")
        body = entra_client.get("/me").get_data(as_text=True)
        assert "/me/entra/unlink" not in body


class TestMe:
    def test_me_shows_display_name(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "Hallo" in body

    def test_change_password_success(self, logged_in_client):
        resp = logged_in_client.post("/me/password", data={"password": "newpass123", "password_confirm": "newpass123"})
        assert resp.status_code == 302
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "Passwort geändert" in body

    def test_change_password_mismatch_rejected(self, logged_in_client):
        resp = logged_in_client.post("/me/password", data={"password": "abc12345", "password_confirm": "different"})
        body = logged_in_client.get(resp.headers["Location"]).get_data(as_text=True)
        assert "stimmen nicht überein" in body

    def test_set_and_clear_night_end(self, logged_in_client, hannah):
        logged_in_client.post("/me/night-end", data={"night_end": "07:30"})
        user = next(u for u in hannah.get_users() if u.night_end == "07:30")
        assert user.active
        assert 'value="07:30"' in logged_in_client.get("/me").get_data(as_text=True)
        logged_in_client.post("/me/night-end", data={"night_end": ""})
        assert not any(u.night_end for u in hannah.get_users())

    def test_night_end_hidden_on_legacy_core(self, admin_client, hannah):
        hannah.legacy_core = True
        for url in ("/me", "/users/1/edit"):
            assert 'name="night_end"' not in admin_client.get(url).get_data(as_text=True)


class TestAlarms:
    def test_me_lists_own_seeded_alarm(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "06:30" in body
        assert "Aufstehen" in body

    def test_create_recurring_alarm(self, logged_in_client, hannah):
        resp = logged_in_client.post("/me/alarms/create", data={
            "time": "07:00", "satellite_id": "kueche-esp", "label": "Test",
            "alarm_type": "recurring", "weekdays": ["0", "2"],
        })
        assert resp.status_code == 302
        alarms = hannah.get_alarms(1)
        created = next(a for a in alarms if a.label == "Test")
        assert created.time == "07:00"
        assert list(created.weekdays) == [0, 2]
        assert created.one_shot_date == ""

    def test_create_once_alarm(self, logged_in_client, hannah):
        logged_in_client.post("/me/alarms/create", data={
            "time": "08:00", "satellite_id": "kueche-esp", "alarm_type": "once", "one_shot_date": "2026-07-10",
        })
        alarms = hannah.get_alarms(1)
        created = next(a for a in alarms if a.time == "08:00")
        assert created.one_shot_date == "2026-07-10"
        assert list(created.weekdays) == []

    def test_create_alarm_without_time_is_rejected(self, logged_in_client, hannah):
        logged_in_client.post("/me/alarms/create", data={"satellite_id": "kueche-esp", "alarm_type": "once"})
        assert len(hannah.get_alarms(1)) == 1  # nur der geseedete Alarm, keiner angelegt

    def test_create_alarm_without_satellite_is_rejected(self, logged_in_client, hannah):
        resp = logged_in_client.post(
            "/me/alarms/create", data={"time": "09:00", "alarm_type": "once"}, follow_redirects=True
        )
        assert len(hannah.get_alarms(1)) == 1  # nur der geseedete Alarm, keiner angelegt
        assert "Satellit ist Pflicht" in resp.get_data(as_text=True)

    def test_toggle_alarm(self, logged_in_client, hannah):
        logged_in_client.post("/me/alarms/1/toggle")
        assert hannah._alarms[1]["enabled"] is False

    def test_delete_alarm(self, logged_in_client, hannah):
        logged_in_client.post("/me/alarms/1/delete")
        assert 1 not in hannah._alarms

    def test_cannot_toggle_or_delete_other_users_alarm(self, admin_client, hannah):
        """Alarme sind personenbezogen (user_id) — Alarm 1 gehört user_id 1 (claude),
        admin (user_id 2) darf ihn weder togglen noch löschen."""
        admin_client.post("/me/alarms/1/toggle")
        assert hannah._alarms[1]["enabled"] is True
        admin_client.post("/me/alarms/1/delete")
        assert 1 in hannah._alarms


class TestVoiceEnrollment:
    def test_me_only_lists_connected_satellite(self, logged_in_client):
        # bad-esp (disconnected) still shows up once, in the unfiltered alarm dropdown —
        # the enrollment dropdown's own options carry the same markup, so this counts
        # occurrences of its value= attribute rather than the display name.
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert 'value="kueche-esp"' in body
        assert body.count('value="bad-esp"') == 1

    def test_regular_user_does_not_see_target_user_dropdown(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "target_user_id" not in body

    def test_admin_sees_target_user_dropdown(self, admin_client):
        body = admin_client.get("/me").get_data(as_text=True)
        assert "target_user_id" in body
        assert "Leonie" in body

    def test_self_enrollment_starts_for_own_satellite(self, logged_in_client):
        resp = logged_in_client.post("/me/voice-enrollment/start", data={"satellite_id": "kueche-esp"}, follow_redirects=True)
        assert "enrollment started" in resp.get_data(as_text=True)

    def test_enrollment_without_satellite_is_rejected(self, logged_in_client):
        resp = logged_in_client.post("/me/voice-enrollment/start", data={}, follow_redirects=True)
        assert "Satellit ist Pflicht" in resp.get_data(as_text=True)

    def test_enrollment_on_offline_satellite_fails(self, logged_in_client):
        resp = logged_in_client.post("/me/voice-enrollment/start", data={"satellite_id": "bad-esp"}, follow_redirects=True)
        assert "satellite offline" in resp.get_data(as_text=True)

    def test_regular_user_cannot_enroll_another_user(self, logged_in_client, hannah, monkeypatch):
        """target_user_id must be ignored below the enroll_other_voice trust level, even if
        a request forges the field directly (the dropdown itself is hidden client-side)."""
        calls = []
        monkeypatch.setattr(hannah, "start_voice_enrollment", lambda satellite_id, user_id, requestor_id: (calls.append(user_id), (True, "ok"))[1])
        logged_in_client.post("/me/voice-enrollment/start", data={"satellite_id": "kueche-esp", "target_user_id": "2"})
        assert calls == [1]  # own user_id (1), not the forged 2

    def test_admin_can_enroll_another_user(self, admin_client, hannah, monkeypatch):
        calls = []
        monkeypatch.setattr(hannah, "start_voice_enrollment", lambda satellite_id, user_id, requestor_id: (calls.append((user_id, requestor_id)), (True, "ok"))[1])
        admin_client.post("/me/voice-enrollment/start", data={"satellite_id": "kueche-esp", "target_user_id": "1"})
        assert calls == [(1, 2)]  # user_id=1 (target), requestor_id=2 (admin)


class TestRooms:
    def test_rooms_lists_seeded_rooms_and_group_badge(self, logged_in_client):
        resp = logged_in_client.get("/rooms")
        body = resp.get_data(as_text=True)
        assert "Küche" in body
        assert "Erdgeschoss" in body  # group badge on a room that belongs to it


class TestGroups:
    def test_create_group_then_visible(self, admin_client):
        admin_client.post("/groups/create", data={"display_name": "Obergeschoss"})
        resp = admin_client.get("/groups")
        assert "Obergeschoss" in resp.get_data(as_text=True)

    def test_edit_group_renames_and_sets_satellites(self, admin_client):
        admin_client.post(
            "/groups/erdgeschoss/edit",
            data={"display_name": "EG", "device_ids": "kueche-esp"},
        )
        resp = admin_client.get("/groups")
        body = resp.get_data(as_text=True)
        assert "EG" in body
        assert "Küche01" in body

    def test_delete_group(self, admin_client):
        admin_client.post("/groups/erdgeschoss/delete")
        resp = admin_client.get("/groups")
        # erdgeschoss is the only seeded group, so its removal should hit the empty state.
        # "Erdgeschoss" itself isn't a safe needle here: the create-form placeholder uses it as an example.
        assert "Noch keine Gruppen angelegt" in resp.get_data(as_text=True)


class TestDevices:
    def test_devices_lists_seeded_room_device_and_states(self, admin_client):
        resp = admin_client.get("/devices")
        body = resp.get_data(as_text=True)
        assert "Wohnzimmer" in body
        assert "DeckeSeite" in body
        assert "javascript.0.virtualDevice.Licht.EG.Wohnzimmer.DeckeSeite.on" in body
        assert "Licht" in body and "An/Aus" in body and "Helligkeit" in body
        assert "75 %" in body
        assert "#FF8000" in body

    def test_devices_shows_class_subtype_availability_and_missing_identifier(self, admin_client):
        body = admin_client.get("/devices").get_data(as_text=True)
        assert "Klimagerät" in body
        assert "Kontakt (Fenster)" in body
        assert "nicht erreichbar" in body
        assert "—" in body  # slot without identifier

    def test_devices_requires_trust_level_10(self, logged_in_client):
        resp = logged_in_client.get("/devices", follow_redirects=True)
        assert "Zugriff verweigert" in resp.get_data(as_text=True)

    def test_devices_links_to_smart_home_docs(self, admin_client):
        resp = admin_client.get("/devices")
        body = resp.get_data(as_text=True)
        assert "hannah-docs.leonie.network/manual/smart-home-integration/" in body


class TestChat:
    def test_chat_page_loads_without_login(self, client):
        resp = client.get("/chat")
        assert resp.status_code == 200
        assert "Chat with Hannah" in resp.get_data(as_text=True)

    def test_chat_authorize_requires_login(self, client):
        resp = client.get("/chat/authorize")
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]

    def test_chat_authorize_links_account_and_redirects_with_token(self, logged_in_client, hannah):
        resp = logged_in_client.get("/chat/authorize")
        assert resp.status_code == 302
        assert resp.headers["Location"].startswith("/chat?token=")
        token = resp.headers["Location"].split("token=", 1)[1]
        assert hannah._user_records[1]["linked_accounts"]["webchat"] == token

    def test_chat_send_without_token_is_guest(self, client):
        resp = client.post("/chat/send", json={"text": "Hallo"})
        assert resp.status_code == 200
        assert resp.get_json()["answer"] == "Echo für Gast: Hallo"

    def test_chat_send_with_token_resolves_linked_user(self, logged_in_client):
        auth_resp = logged_in_client.get("/chat/authorize")
        token = auth_resp.headers["Location"].split("token=", 1)[1]
        resp = logged_in_client.post("/chat/send", json={"text": "Hallo", "token": token})
        assert resp.get_json()["answer"] == "Echo für Leonie: Hallo"

    def test_chat_send_requires_text(self, client):
        resp = client.post("/chat/send", json={"text": ""})
        assert resp.status_code == 400


class TestSatellites:
    def test_satellites_lists_seeded_satellite(self, admin_client):
        resp = admin_client.get("/satellites")
        body = resp.get_data(as_text=True)
        assert "kueche-esp" in body
        assert "Küche01" in body

    def test_set_satellite_room(self, logged_in_client, hannah):
        logged_in_client.post("/satellites/kueche-esp/room", data={"room_id": "bad"})
        assert hannah._satellites["kueche-esp"]["room_id"] == "bad"

    def test_set_satellite_display_name(self, logged_in_client, hannah):
        logged_in_client.post("/satellites/kueche-esp/name", data={"display_name": "NeuerName"})
        assert hannah._satellites["kueche-esp"]["display_name"] == "NeuerName"

    def test_set_satellite_owner(self, admin_client, hannah):
        admin_client.post("/satellites/kueche-esp/owner", data={"user_id": "1"})
        assert hannah._satellites["kueche-esp"]["owner_user_id"] == 1

    def test_satellites_shows_owner_options(self, admin_client):
        resp = admin_client.get("/satellites")
        assert "Leonie" in resp.get_data(as_text=True)

    def test_admin_sees_firmware_version(self, admin_client):
        body = admin_client.get("/satellites").get_data(as_text=True)
        assert "1.4.0" in body

    def test_regular_user_does_not_see_firmware_version(self, logged_in_client, hannah):
        hannah._satellites["kueche-esp"]["owner_user_id"] = 1
        body = logged_in_client.get("/satellites").get_data(as_text=True)
        assert "1.4.0" not in body

    def test_admin_sees_update_button_when_update_available(self, admin_client, hannah):
        hannah._satellites["kueche-esp"]["update_available"] = True
        hannah._satellites["kueche-esp"]["new_version"] = "1.5.0"
        body = admin_client.get("/satellites").get_data(as_text=True)
        assert "1.5.0" in body

    def test_trigger_firmware_update(self, admin_client, hannah):
        admin_client.post("/satellites/kueche-esp/update-firmware")
        assert hannah._satellites["kueche-esp"] is not None

    def test_trigger_firmware_update_requires_trust_level_10(self, logged_in_client):
        resp = logged_in_client.post("/satellites/kueche-esp/update-firmware", follow_redirects=True)
        assert "Zugriff verweigert" in resp.get_data(as_text=True)

    def test_set_satellite_followup_enable(self, logged_in_client, hannah):
        logged_in_client.post("/satellites/kueche-esp/followup", data={"enabled": "1"})
        assert hannah._satellites["kueche-esp"]["smalltalk_followup_listen"] is True

    def test_set_satellite_followup_disable(self, logged_in_client, hannah):
        hannah._satellites["kueche-esp"]["smalltalk_followup_listen"] = True
        logged_in_client.post("/satellites/kueche-esp/followup", data={})
        assert hannah._satellites["kueche-esp"]["smalltalk_followup_listen"] is False


class TestSatellitePermissions:
    """Row-level Sichtbarkeit: reguläre User (trust_level 7) sehen nur eigene
    Satelliten, Admins (trust_level 10) sehen alle."""

    def test_regular_user_only_sees_own_satellite(self, logged_in_client, hannah):
        hannah._satellites["kueche-esp"]["owner_user_id"] = 1  # == logged_in_client's session user_id
        hannah._satellites["wz-esp"] = {
            "display_name": "Wohnzimmer01", "room_id": "wohnzimmer", "live_room": "wohnzimmer",
            "last_seen": "", "connected": False, "owner_user_id": 99,
        }
        body = logged_in_client.get("/satellites").get_data(as_text=True)
        assert "kueche-esp" in body
        assert "wz-esp" not in body

    def test_admin_sees_all_satellites(self, admin_client, hannah):
        hannah._satellites["wz-esp"] = {
            "display_name": "Wohnzimmer01", "room_id": "wohnzimmer", "live_room": "wohnzimmer",
            "last_seen": "", "connected": False, "owner_user_id": 99,
        }
        body = admin_client.get("/satellites").get_data(as_text=True)
        assert "kueche-esp" in body
        assert "wz-esp" in body

    def test_regular_user_redirected_from_admin_only_route(self, logged_in_client):
        resp = logged_in_client.get("/users")
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/me")


class TestSettings:
    def test_settings_lists_seeded_category_and_value(self, admin_client):
        resp = admin_client.get("/settings?category=1")
        body = resp.get_data(as_text=True)
        assert "nlu" in body
        assert "turn_on_words" in body
        assert "einschalten" in body


    def test_settings_renders_list_type_as_chips(self, admin_client):
        resp = admin_client.get("/settings?category=1")
        body = resp.get_data(as_text=True)
        assert 'name="list_item" value="an"' in body
        assert 'name="list_item" value="einschalten"' in body

    def test_settings_renders_text_type_with_real_newline(self, admin_client):
        resp = admin_client.get("/settings?category=2")
        body = resp.get_data(as_text=True)
        assert "Du bist Hannah.\nDeine Antworten" in body

    def test_settings_renders_keyvalue_type_as_kv_inputs(self, admin_client):
        resp = admin_client.get("/settings?category=3")
        body = resp.get_data(as_text=True)
        assert 'name="kv_key" value="on"' in body
        assert 'name="kv_value" value="on"' in body

    def test_settings_renders_bool_type_as_checked_toggle(self, admin_client):
        body = admin_client.get("/settings?category=1").get_data(as_text=True)
        assert 'name="bool_value" value="true" checked' in body

    def test_settings_renders_false_bool_as_unchecked_toggle(self, admin_client, hannah):
        hannah._settings[4]["value"] = False
        body = admin_client.get("/settings?category=1").get_data(as_text=True)
        assert 'name="bool_value"' in body
        assert 'name="bool_value" value="true" checked' not in body

    def test_settings_shows_one_category_and_hides_empty_ones(self, admin_client, hannah):
        hannah._categories[4] = "ble"
        body = admin_client.get("/settings?category=2").get_data(as_text=True)
        assert "system_prompt" in body
        assert "turn_on_words" not in body
        assert ">ble</a>" not in body

    def test_settings_groups_mapping_by_shared_target(self, admin_client, hannah):
        hannah._settings[3]["value"] = {"licht": "light", "lampe": "light"}
        body = admin_client.get("/settings?category=3").get_data(as_text=True)
        assert 'name="kv_key" value="lampe"' in body
        assert 'placeholder="Neues Ziel"' in body

    def test_update_setting_returns_to_its_category(self, admin_client):
        resp = admin_client.post("/settings/1/update", data={"value_type": "list", "category": "1"})
        assert resp.headers["Location"].endswith("/settings?category=1")

    def test_update_setting_bool_type_checked(self, admin_client, hannah):
        admin_client.post("/settings/4/update", data={"value_type": "bool", "bool_value": "true"})
        assert hannah._settings[4]["value"] is True

    def test_update_setting_bool_type_unchecked_means_false(self, admin_client, hannah):
        admin_client.post("/settings/4/update", data={"value_type": "bool"})
        assert hannah._settings[4]["value"] is False

    def test_update_setting(self, admin_client, hannah):
        admin_client.post("/settings/1/update", data={"value": '["an"]'})
        assert hannah._settings[1]["value"] == ["an"]

    def test_update_setting_invalid_json_is_rejected(self, admin_client, hannah):
        resp = admin_client.post(
            "/settings/1/update", data={"value": "not json"}, follow_redirects=True
        )
        assert "invalid JSON" in resp.get_data(as_text=True)
        assert hannah._settings[1]["value"] == ["an", "einschalten"]

    def test_update_setting_list_type_drops_blank_rows(self, admin_client, hannah):
        admin_client.post(
            "/settings/1/update",
            data={"value_type": "list", "list_item": ["an", "", "aus", "  "]},
        )
        assert hannah._settings[1]["value"] == ["an", "aus"]

    def test_update_setting_text_type_normalizes_crlf(self, admin_client, hannah):
        admin_client.post(
            "/settings/2/update",
            data={"value_type": "text", "text_value": "Zeile 1\r\nZeile 2"},
        )
        assert hannah._settings[2]["value"] == "Zeile 1\nZeile 2"

    def test_update_setting_keyvalue_type_drops_blank_keys(self, admin_client, hannah):
        admin_client.post(
            "/settings/3/update",
            data={
                "value_type": "keyvalue",
                "kv_key": ["on", "", "level"],
                "kv_value": ["an", "ignored", "stufe"],
            },
        )
        assert hannah._settings[3]["value"] == {"on": "an", "level": "stufe"}


class TestBleTags:
    def test_ble_tags_lists_seeded_tag(self, admin_client):
        resp = admin_client.get("/ble-tags")
        body = resp.get_data(as_text=True)
        assert "aa:bb:cc:dd:ee:ff" in body
        assert "Schlüsselanhänger" in body

    def test_create_ble_tag_then_visible(self, admin_client, hannah):
        admin_client.post("/ble-tags/create", data={"mac_address": "11:22:33:44:55:66", "label": "Auto", "user_id": "1"})
        created = next(t for t in hannah._ble_tags.values() if t["mac_address"] == "11:22:33:44:55:66")
        assert created["label"] == "Auto"
        assert created["user_id"] == 1

    def test_edit_ble_tag(self, admin_client, hannah):
        admin_client.post("/ble-tags/1/edit", data={"mac_address": "aa:bb:cc:dd:ee:ff", "label": "Neu", "user_id": "0"})
        assert hannah._ble_tags[1]["label"] == "Neu"
        assert hannah._ble_tags[1]["user_id"] == 0

    def test_delete_ble_tag(self, admin_client, hannah):
        admin_client.post("/ble-tags/1/delete")
        assert 1 not in hannah._ble_tags

    def test_regular_user_redirected_from_ble_tags(self, logged_in_client):
        resp = logged_in_client.get("/ble-tags")
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/me")


class TestCars:
    def test_cars_lists_seeded_car_and_owner(self, admin_client):
        resp = admin_client.get("/cars")
        body = resp.get_data(as_text=True)
        assert "vwconnect/golf" in body
        assert "Leonie" in body

    def test_cars_shows_name_as_title_and_topic_prefix_as_subline(self, admin_client):
        resp = admin_client.get("/cars")
        body = resp.get_data(as_text=True)
        assert "Golf" in body
        assert "vwconnect/golf" in body

    def test_create_car_then_visible(self, admin_client, hannah):
        admin_client.post("/cars/create", data={"topic_prefix": "vwconnect/id3", "home_address": "Musterweg 2"})
        created = next(c for c in hannah._cars.values() if c["topic_prefix"] == "vwconnect/id3")
        assert created["home_address"] == "Musterweg 2"
        assert created["owner_user_ids"] == []

    def test_create_car_with_name(self, admin_client, hannah):
        admin_client.post("/cars/create", data={
            "topic_prefix": "vwconnect/id4", "home_address": "Musterweg 3", "name": "Auto Leonie",
        })
        created = next(c for c in hannah._cars.values() if c["topic_prefix"] == "vwconnect/id4")
        assert created["name"] == "Auto Leonie"

    def test_edit_car_form_prefills_existing_data(self, admin_client):
        resp = admin_client.get("/cars/1/edit")
        body = resp.get_data(as_text=True)
        assert "vwconnect/golf" in body
        assert 'value="Golf"' in body
        assert 'checked' in body

    def test_save_car_updates_fields_and_owners(self, admin_client, hannah):
        admin_client.post("/cars/1/edit", data={
            "topic_prefix": "vwconnect/golf", "home_address": "Neue Adresse", "name": "Golf GTI", "owner_user_ids": [],
        })
        assert hannah._cars[1]["home_address"] == "Neue Adresse"
        assert hannah._cars[1]["owner_user_ids"] == []
        assert hannah._cars[1]["name"] == "Golf GTI"

    def test_delete_car(self, admin_client, hannah):
        admin_client.post("/cars/1/delete")
        assert 1 not in hannah._cars

    def test_regular_user_redirected_from_cars(self, logged_in_client):
        resp = logged_in_client.get("/cars")
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/me")


class TestTriggers:
    """#101 Teil 2 — No-Code-Trigger-Editor. Seit #28 auch when.phrase (ersetzt die
    frühere separate Routinen-Verwaltung, siehe hannah#139)."""

    def test_triggers_lists_seeded_trigger(self, logged_in_client):
        resp = logged_in_client.get("/triggers")
        body = resp.get_data(as_text=True)
        assert "aussentuer_abend" in body
        assert "23:00" in body

    def test_triggers_list_shows_phrase_condition_pill(self, logged_in_client, hannah):
        """Ehemalige Routine, seit #28 ein Trigger mit reiner Phrasen-Bedingung — die
        Pill in der Übersicht muss die Phrase zeigen statt leer zu bleiben (Bug: die
        Pill-Vorlage kannte nur time/state, nicht phrase)."""
        hannah._triggers["gute_nacht"] = {
            "when": {"phrase": "gute nacht"}, "cancel_when": None, "on_response": [], "actions": [],
            "say": "Gute Nacht.", "ask": "", "rephrase": False, "target": "all", "cooldown": 0, "delay": "",
        }
        resp = logged_in_client.get("/triggers")
        body = resp.get_data(as_text=True)
        assert "gute nacht" in body

    def test_triggers_list_shows_presence_action(self, logged_in_client, hannah):
        """#56 — die Liste kannte nur say/set_state, set_presence fiel auf eine leere
        'Setze  = '-Zeile zurück, weil sie in den else-Zweig lief."""
        hannah._triggers["gute_nacht"] = {
            "when": {"phrase": "gute nacht"}, "cancel_when": None, "on_response": [],
            "actions": [{"set_presence": {"roomie": "leonie", "state": "asleep"}}],
            "say": "", "ask": "", "rephrase": False, "target": "all", "cooldown": 0, "delay": "",
        }
        resp = logged_in_client.get("/triggers")
        body = resp.get_data(as_text=True)
        assert "Setze Anwesenheit von" in body
        assert ">Leonie<" in body
        assert ">Schläft<" in body

    def test_triggers_list_hides_pill_for_condition_without_label(self, logged_in_client, hannah):
        """Eine Bedingung ganz ohne time/phrase/state (z.B. unvollständig gespeichert)
        darf keine leere Pill erzeugen."""
        hannah._triggers["leere-bedingung"] = {
            "when": [{"phrase": "gute nacht"}, {"state": ""}], "cancel_when": None,
            "on_response": [], "actions": [], "say": "Gute Nacht.", "ask": "",
            "rephrase": False, "target": "all", "cooldown": 0, "delay": "",
        }
        resp = logged_in_client.get("/triggers")
        body = resp.get_data(as_text=True)
        card_start = body.index("leere-bedingung")
        next_card = body.find('font-mono font-semibold text-gray-100 mb-1">', card_start + 1)
        card = body[card_start:next_card if next_card != -1 else len(body)]
        assert card.count('rounded bg-gray-800') == 1

    def test_new_trigger_form_renders(self, logged_in_client):
        resp = logged_in_client.get("/triggers/new")
        assert resp.status_code == 200

    def test_new_trigger_form_offers_self_device_target(self, logged_in_client):
        """#58 — "Angesprochener Satellit" (Core: SELF_DEVICE/__self__) muss neben "Alle
        Satelliten" und den konkreten Satelliten in beiden Target-Dropdowns wählbar sein."""
        resp = logged_in_client.get("/triggers/new")
        body = resp.get_data(as_text=True)
        assert '<option value="__self__"' in body

    def test_create_trigger_with_self_device_target(self, logged_in_client, hannah):
        logged_in_client.post("/triggers/create", data=self._create_payload(
            id="selbstgespraech", satellite="__self__", action_target=["__self__"],
        ))
        created = hannah._triggers["selbstgespraech"]
        assert created["target"] == "__self__"
        assert created["actions"] == [{"say": "Fenster offen.", "target": "__self__"}]

    def test_new_trigger_form_hides_non_writable_state_in_action_dropdown(self, logged_in_client):
        """Nicht beschreibbare Slots wie der Fenstersensor fehlen in der Dann-Auswahl, bleiben aber
        in Wenn/Und/Außer-wenn sichtbar."""
        resp = logged_in_client.get("/triggers/new")
        body = resp.get_data(as_text=True)
        # 2 Wenn- + 2 Und- + 2 Außer-wenn-Zeilen zeigen den Slot, die 2 Dann-Zeilen nicht
        # (8 Vorkommen wären es, würde die Action-Dropdown den Sensor nicht ausblenden).
        assert body.count('value="fenster.wz.open"') == 6

    def test_new_trigger_form_offers_slots_by_identifier_and_skips_slots_without_one(self, logged_in_client):
        """#71 — der Zustands-Dropdown bietet Slots über ihren Bezeichner an; ein Slot ohne
        Bezeichner (hier die Temperatur des Klimageräts) ist nicht adressierbar und fehlt."""
        body = logged_in_client.get("/triggers/new").get_data(as_text=True)
        assert 'value="javascript.0.virtualDevice.Licht.EG.Wohnzimmer.DeckeSeite.level"' in body
        assert "Klima – Modus" in body
        assert "Klima – Temperatur" not in body

    def test_new_trigger_form_gives_a_mode_slot_an_enum_widget_with_its_options(self, logged_in_client):
        body = logged_in_client.get("/triggers/new").get_data(as_text=True)
        assert 'value="klima.wz.mode" data-widget="enum"' in body
        assert '"cool": "cool"' in body or '{"cool":"cool"' in body or '"cool":"cool"' in body

    def test_edit_trigger_form_prefills_time_condition(self, logged_in_client):
        resp = logged_in_client.get("/triggers/aussentuer_abend/edit")
        body = resp.get_data(as_text=True)
        assert 'value="23:00"' in body
        assert "mon,tue,wed,thu,fri" in body

    def _create_payload(self, **overrides):
        payload = {
            "id": "Fenster Kalt",
            "when_type": ["state"], "when_state": ["fenster.wz.open"], "when_cmp": ["value"],
            "when_value": ["true"], "when_time": [""], "when_days": [""],
            "also_op": "and", "also_state": [], "also_cmp": [], "also_value": [],
            "unless_state": [], "unless_cmp": [], "unless_value": [],
            "action_type": ["say"], "action_say": ["Fenster offen."], "action_target": ["all"],
            "action_state_id": [""], "action_state_value": [""],
            "satellite": "all", "cooldown": "3600", "delay": "", "ask": "", "on_response_json": "",
        }
        payload.update(overrides)
        return payload

    def test_create_trigger_with_or_when_and_also_and_unless(self, logged_in_client, hannah):
        logged_in_client.post("/triggers/create", data=self._create_payload(
            when_type=["state", "state"], when_state=["fenster.wz.open", "fenster.kueche.open"],
            when_cmp=["value", "value"], when_value=["true", "true"], when_time=["", ""], when_days=["", ""],
            also_op="or", also_state=["a", "b"], also_cmp=["value", "value"], also_value=["true", "true"],
            unless_state=["abwesend"], unless_cmp=["value"], unless_value=["true"],
        ))
        created = hannah._triggers["fenster-kalt"]
        assert len(created["when"]) == 2
        assert created["when"][0]["also"] == {"op": "or", "conditions": [
            {"state": "a", "value": "true"}, {"state": "b", "value": "true"},
        ]}
        assert created["when"][0]["unless"] == [{"state": "abwesend", "value": "true"}]
        assert created["when"][1]["also"] == created["when"][0]["also"]
        assert created["actions"] == [{"say": "Fenster offen.", "target": "all"}]

    def test_create_trigger_with_phrase_condition(self, logged_in_client, hannah):
        """#28 — ersetzt die frühere separate Routinen-Verwaltung (hannah#139)."""
        logged_in_client.post("/triggers/create", data=self._create_payload(
            id="gute-nacht",
            when_type=["phrase"], when_state=[""], when_cmp=["value"], when_value=[""],
            when_time=[""], when_days=[""], when_phrase=["gute nacht"],
        ))
        created = hannah._triggers["gute-nacht"]
        assert created["when"] == [{"phrase": "gute nacht"}]

    def test_edit_trigger_form_prefills_phrase_condition(self, logged_in_client, hannah):
        hannah._triggers["schlafenszeit"] = {
            "when": {"phrase": "schlafenszeit"}, "cancel_when": None, "on_response": [], "actions": [],
            "say": "Gute Nacht.", "ask": "", "rephrase": False, "target": "all", "cooldown": 0, "delay": "",
        }
        resp = logged_in_client.get("/triggers/schlafenszeit/edit")
        body = resp.get_data(as_text=True)
        assert 'value="schlafenszeit"' in body

    def test_create_trigger_with_time_condition_and_state_action(self, logged_in_client, hannah):
        logged_in_client.post("/triggers/create", data=self._create_payload(
            id="zeit-trigger",
            when_type=["time"], when_state=[""], when_cmp=["value"], when_value=[""],
            when_time=["07:00"], when_days=["mon,tue"],
            action_type=["state"], action_say=[""], action_target=[""],
            action_state_id=["javascript.0.virtualDevice.Licht.test"], action_state_value=["true"],
        ))
        created = hannah._triggers["zeit-trigger"]
        assert created["when"] == [{"time": "07:00", "days": ["mon", "tue"]}]
        assert created["actions"] == [{"set_state": {"id": "javascript.0.virtualDevice.Licht.test", "value": "true"}}]

    def test_create_trigger_with_presence_action(self, logged_in_client, hannah):
        """#54 — set_presence ist keine gRPC-Erweiterung, nur ein weiterer Action-Key."""
        logged_in_client.post("/triggers/create", data=self._create_payload(
            id="leonie-schlaeft",
            when_type=["phrase"], when_state=[""], when_cmp=["value"], when_value=[""],
            when_time=[""], when_days=[""], when_phrase=["gute nacht"],
            action_type=["presence"], action_say=[""], action_target=[""],
            action_roomie=["leonie"], action_presence_state=["asleep"],
        ))
        created = hannah._triggers["leonie-schlaeft"]
        assert created["actions"] == [{"set_presence": {"roomie": "leonie", "state": "asleep"}}]

    def test_new_trigger_form_lists_residents_for_presence_action(self, logged_in_client):
        resp = logged_in_client.get("/triggers/new")
        body = resp.get_data(as_text=True)
        assert '<option value="leonie"' in body
        assert '>Leonie<' in body

    def test_edit_trigger_form_prefills_presence_action(self, logged_in_client, hannah):
        hannah._triggers["schlafenszeit"] = {
            "when": {"phrase": "schlafenszeit"}, "cancel_when": None, "on_response": [],
            "actions": [{"set_presence": {"roomie": "leonie", "state": "asleep"}}],
            "say": "", "ask": "", "rephrase": False, "target": "all", "cooldown": 0, "delay": "",
        }
        resp = logged_in_client.get("/triggers/schlafenszeit/edit")
        body = resp.get_data(as_text=True)
        assert 'value="leonie" selected' in body
        assert 'value="asleep" selected' in body

    def test_create_trigger_with_time_condition_and_also(self, logged_in_client, hannah):
        logged_in_client.post("/triggers/create", data=self._create_payload(
            id="katzen-futter",
            when_type=["time"], when_state=[""], when_cmp=["value"], when_value=[""],
            when_time=["10:00"], when_days=["mon,tue,wed,thu,fri"],
            also_state=["cat_feeded"], also_cmp=["value"], also_value=["false"],
        ))
        created = hannah._triggers["katzen-futter"]
        assert created["when"] == [{
            "time": "10:00", "days": ["mon", "tue", "wed", "thu", "fri"],
            "also": [{"state": "cat_feeded", "value": "false"}],
        }]

    def test_update_trigger(self, logged_in_client, hannah):
        logged_in_client.post("/triggers/aussentuer_abend/edit", data=self._create_payload(
            when_type=["time"], when_state=[""], when_cmp=["value"], when_value=[""],
            when_time=["22:00"], when_days=[""], satellite="flur",
        ))
        updated = hannah._triggers["aussentuer_abend"]
        assert updated["when"] == [{"time": "22:00"}]
        assert updated["target"] == "flur"

    def test_delete_trigger(self, logged_in_client, hannah):
        logged_in_client.post("/triggers/aussentuer_abend/delete")
        assert "aussentuer_abend" not in hannah._triggers


class TestUsers:
    def test_users_lists_seeded_user(self, admin_client):
        resp = admin_client.get("/users")
        body = resp.get_data(as_text=True)
        assert "Leonie" in body
        assert "leonie" in body

    def test_create_user_then_visible(self, admin_client):
        admin_client.post("/users/create", data={
            "username": "hannah", "password": "secret", "email": "hannah@example.com",
            "display_name": "Hannah", "type": "roomie",
        })
        resp = admin_client.get("/users")
        assert "Hannah" in resp.get_data(as_text=True)

    def test_create_user_missing_fields_is_rejected(self, admin_client, hannah):
        before = len(hannah._user_records)
        resp = admin_client.post(
            "/users/create", data={"username": "", "password": "", "email": ""}, follow_redirects=True
        )
        assert "Pflicht" in resp.get_data(as_text=True)
        assert len(hannah._user_records) == before

    def test_edit_user_updates_fields(self, admin_client, hannah):
        admin_client.post("/users/1/edit", data={
            "display_name": "Leonie G.", "email": "leonie@neu.example.com", "type": "roomie",
            "is_active": "on", "trust_level": "9", "system_messages": "on", "password": "",
        })
        assert hannah._user_records[1]["display_name"] == "Leonie G."
        assert hannah._user_records[1]["trust_level"] == 9
        assert hannah._user_records[1]["system_messages"] is True

    def test_edit_user_sets_night_end(self, admin_client, hannah):
        admin_client.post("/users/1/edit", data={
            "display_name": "Leonie", "email": "leonie@example.com", "type": "roomie",
            "is_active": "on", "night_end": "06:45",
        })
        assert hannah._user_records[1]["night_end"] == "06:45"
        assert 'value="06:45"' in admin_client.get("/users/1/edit").get_data(as_text=True)

    def test_delete_user(self, admin_client, hannah):
        admin_client.post("/users/1/delete")
        assert 1 not in hannah._user_records

    def test_link_resident(self, admin_client, hannah):
        admin_client.post("/users/1/link-resident", data={"resident_id": "leonie_roomie"})
        assert hannah._user_records[1]["linked_accounts"]["residents"] == "leonie_roomie"

    def test_unlink_resident(self, admin_client, hannah):
        hannah._user_records[1]["linked_accounts"]["residents"] = "leonie_roomie"
        admin_client.post("/users/1/unlink-resident")
        assert "residents" not in hannah._user_records[1]["linked_accounts"]


class TestPresenceSources:
    def test_presence_sources_lists_seeded_source(self, admin_client):
        resp = admin_client.get("/users/1/presence-sources")
        body = resp.get_data(as_text=True)
        assert "aa:bb:cc:dd:ee:ff" in body

    def test_ble_tag_reference_offers_only_this_users_tags(self, admin_client, hannah):
        hannah._ble_tags[2] = {"mac_address": "22:22:22:22:22:22", "label": "Anderer User", "user_id": 2}
        resp = admin_client.get("/users/1/presence-sources")
        body = resp.get_data(as_text=True)
        assert "Schlüsselanhänger" in body
        assert "Anderer User" not in body

    def test_create_presence_source_with_iobroker_state(self, admin_client, hannah):
        admin_client.post("/users/1/presence-sources", data={
            "ps_id": ["", ""],
            "ps_source_type": ["iobroker_state", "iobroker_state"],
            "ps_reference_text": ["cisco-checkpresence.0.presence.leonie.present", ""],
            "ps_reference_ble": ["", ""],
            "ps_home_confidence": ["0.7", "0.8"],
            "ps_away_confidence": ["0.5", "0.8"],
            "ps_enabled_0": "on",
        })
        created = next(s for s in hannah._presence_sources.values()
                       if s["reference"] == "cisco-checkpresence.0.presence.leonie.present")
        assert created["user_id"] == 1
        assert created["source_type"] == "iobroker_state"
        assert created["home_confidence"] == 0.7
        assert created["enabled"] is True

    def test_create_presence_source_with_ble_tag_dropdown(self, admin_client, hannah):
        admin_client.post("/users/1/presence-sources", data={
            "ps_id": ["", ""],
            "ps_source_type": ["ble_tag", "iobroker_state"],
            "ps_reference_text": ["", ""],
            "ps_reference_ble": ["aa:bb:cc:dd:ee:ff", ""],
            "ps_home_confidence": ["0.9", "0.8"],
            "ps_away_confidence": ["0.6", "0.8"],
        })
        created = [s for s in hannah._presence_sources.values() if s["reference"] == "aa:bb:cc:dd:ee:ff"]
        assert len(created) == 2  # the seeded one plus the newly created one
        assert any(s["user_id"] == 1 and s["source_type"] == "ble_tag" for s in created)

    def test_update_presence_source_switches_to_iobroker_state(self, admin_client, hannah):
        admin_client.post("/users/1/presence-sources", data={
            "ps_id": ["1"],
            "ps_source_type": ["iobroker_state"],
            "ps_reference_text": ["some.other.state"],
            "ps_reference_ble": [""],
            "ps_home_confidence": ["0.95"],
            "ps_away_confidence": ["0.4"],
        })
        assert hannah._presence_sources[1]["reference"] == "some.other.state"
        assert hannah._presence_sources[1]["source_type"] == "iobroker_state"
        assert hannah._presence_sources[1]["enabled"] is False

    def test_clearing_reference_deletes_presence_source(self, admin_client, hannah):
        admin_client.post("/users/1/presence-sources", data={
            "ps_id": ["1"],
            "ps_source_type": ["ble_tag"],
            "ps_reference_text": [""],
            "ps_reference_ble": [""],
            "ps_home_confidence": ["0.9"],
            "ps_away_confidence": ["0.6"],
        })
        assert 1 not in hannah._presence_sources

    def test_regular_user_redirected_from_presence_sources(self, logged_in_client):
        resp = logged_in_client.get("/users/1/presence-sources")
        assert resp.status_code == 302
        assert resp.headers["Location"].endswith("/me")


class TestVersion:
    def test_version_endpoint_returns_json_without_login(self, client):
        resp = client.get("/version")
        assert resp.status_code == 200
        assert resp.get_json() == {"version": "dev"}

    def test_me_shows_version_badge(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "dev" in body


class TestFooter:
    def test_footer_links_to_docs(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "https://hannah-docs.leonie.network" in body


import grpc


class TestErrorPages:
    def test_grpc_error_shows_friendly_503_page(self, logged_in_client, hannah):
        hannah.get_rooms = lambda: (_ for _ in ()).throw(grpc.RpcError())
        resp = logged_in_client.get("/rooms")
        assert resp.status_code == 503
        body = resp.get_data(as_text=True)
        assert "nicht erreichbar" in body
        assert "bg-rose-400" in body  # header status dot turns red

    def test_header_status_dot_is_green_when_core_reachable(self, logged_in_client):
        body = logged_in_client.get("/rooms").get_data(as_text=True)
        assert "bg-emerald-400" in body
        assert "bg-rose-400" not in body

    def test_unknown_route_shows_friendly_404_page(self, client):
        resp = client.get("/this-route-does-not-exist")
        assert resp.status_code == 404
        assert "nicht gefunden" in resp.get_data(as_text=True)

    def test_login_when_core_down_shows_friendly_error_not_wrong_password(self, client, hannah):
        hannah.login = lambda username, password: (_ for _ in ()).throw(grpc.RpcError())
        resp = client.post("/login", data={"username": "claude", "password": "claude"})
        assert resp.status_code == 503
        body = resp.get_data(as_text=True)
        assert "nicht erreichbar" in body
        assert "Ungültige Zugangsdaten" not in body

    def test_unexpected_error_shows_friendly_500_page(self, logged_in_client, hannah):
        hannah.get_rooms = lambda: (_ for _ in ()).throw(ValueError("boom"))
        resp = logged_in_client.get("/rooms")
        assert resp.status_code == 500
        assert "schiefgelaufen" in resp.get_data(as_text=True)


class TestActivityLog:
    def test_lists_own_entries_only(self, logged_in_client):
        body = logged_in_client.get("/activity-log").get_data(as_text=True)
        assert "Wie ist das Wetter" in body
        assert "Wecker für 7 Uhr" in body
        assert "Licht an" not in body  # gehört user_id 2 (admin), nicht claude (user_id 1)

    def test_resolves_satellite_channel_to_display_name(self, logged_in_client):
        body = logged_in_client.get("/activity-log").get_data(as_text=True)
        assert "Küche01" in body  # satellite display_name statt roher device_id

    def test_shows_label_for_non_satellite_channel(self, logged_in_client):
        body = logged_in_client.get("/activity-log").get_data(as_text=True)
        assert "Telegram" in body

    def test_regular_user_has_no_filter_dropdown(self, logged_in_client):
        body = logged_in_client.get("/activity-log").get_data(as_text=True)
        assert 'name="filter_user_id"' not in body

    def test_regular_user_cannot_filter_other_users_log(self, logged_in_client):
        """filter_user_id wird ohne Trust-Level 10 ignoriert, Route bleibt beim eigenen Log."""
        body = logged_in_client.get("/activity-log?filter_user_id=2").get_data(as_text=True)
        assert "Licht an" not in body
        assert "Wie ist das Wetter" in body

    def test_admin_sees_filter_dropdown(self, admin_client):
        body = admin_client.get("/activity-log").get_data(as_text=True)
        assert 'name="filter_user_id"' in body

    def test_admin_can_filter_other_users_log(self, admin_client):
        body = admin_client.get("/activity-log?filter_user_id=1").get_data(as_text=True)
        assert "Wie ist das Wetter" in body
        assert "Wecker für 7 Uhr" in body
        assert "Licht an" not in body

    def test_before_id_cursor_excludes_entries_at_or_after_cursor(self, logged_in_client):
        body = logged_in_client.get("/activity-log?before_id=2").get_data(as_text=True)
        assert "Wie ist das Wetter" in body  # id 1, älter als der Cursor
        assert "Wecker für 7 Uhr" not in body  # id 2, durch Cursor ausgeschlossen

    def test_entry_with_audio_gets_player_link(self, logged_in_client):
        body = logged_in_client.get("/activity-log").get_data(as_text=True)
        assert "/activity-log/1/audio" in body  # entry 1: has_audio=True
        assert "/activity-log/2/audio" not in body  # entry 2: has_audio=False

    def test_audio_endpoint_returns_wav(self, logged_in_client):
        resp = logged_in_client.get("/activity-log/1/audio")
        assert resp.status_code == 200
        assert resp.mimetype == "audio/wav"
        assert resp.data[:4] == b"RIFF"
        assert resp.data[8:12] == b"WAVE"

    def test_audio_endpoint_404s_without_audio(self, logged_in_client):
        resp = logged_in_client.get("/activity-log/2/audio")
        assert resp.status_code == 404

    def test_first_page_has_no_prev_link(self, logged_in_client):
        body = logged_in_client.get("/activity-log").get_data(as_text=True)
        assert "Vorherige Einträge" not in body

    def test_prev_link_appears_once_paginated(self, logged_in_client):
        body = logged_in_client.get("/activity-log?before_id=2").get_data(as_text=True)
        assert "Vorherige Einträge" in body

    def test_prev_link_falls_back_to_first_page_without_history(self, logged_in_client):
        """Ohne history-Stack (z.B. direkt von einer verlinkten Seite 2 aus) landet
        'Vorherige Einträge' auf before_id=0 (Seite 1) statt ins Leere zu zeigen."""
        body = logged_in_client.get("/activity-log?before_id=2").get_data(as_text=True)
        assert "before_id=0" in body

    def test_prev_link_pops_history_stack(self, logged_in_client):
        """history=0,2 simuliert: Seite 1 (before_id=0) -> Seite 2 (before_id=2) -> aktuelle
        Seite 3. 'Vorherige Einträge' muss zu before_id=2 mit history=0 zurückspringen,
        nicht zu before_id=0."""
        body = logged_in_client.get("/activity-log?before_id=999&history=0,2").get_data(as_text=True)
        assert "before_id=2" in body
        assert "history=0" in body


class TestMessages:
    """#48 — Message-Mailbox (hannah#234/hannah#237): passive Benachrichtigungen +
    User-zu-User-Chat mit Reply-Flow. sender_user_id=0 = Systemnachricht, nicht
    reply-fähig; der Sender bekommt aktuell keine eigene Kopie seiner Nachricht."""

    def test_lists_own_messages(self, logged_in_client):
        body = logged_in_client.get("/messages").get_data(as_text=True)
        assert "Es ist kalt draußen, Fenster prüfen." in body
        assert "Kannst du später zurückrufen?" in body

    def test_system_message_has_no_reply_option(self, logged_in_client):
        body = logged_in_client.get("/messages").get_data(as_text=True)
        # nur die Nachricht mit sender_user_id=2 ist reply-fähig, die Systemnachricht (sender_user_id=0) nicht
        assert body.count("Antworten") == 1

    def test_nav_badge_shows_pending_count(self, logged_in_client):
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert ">2<" in body

    def test_nav_badge_hidden_when_inbox_empty(self, logged_in_client, hannah):
        hannah._messages.clear()
        body = logged_in_client.get("/me").get_data(as_text=True)
        assert "bg-emerald-600 text-white text-[10px]" not in body

    def test_recipient_dropdown_excludes_self_but_includes_others(self, logged_in_client, hannah):
        hannah._user_records[2] = {
            "user_name": "bob", "display_name": "Bob", "email": "bob@example.com",
            "trust_level": 5, "active": True, "system_messages": False, "type": "roomie", "linked_accounts": {},
        }
        body = logged_in_client.get("/messages").get_data(as_text=True)
        select_html = body.split('name="recipient_id"')[1].split("</select>")[0]
        assert "Bob" in select_html
        assert "Leonie" not in select_html

    def test_send_message_creates_entry_with_sender_and_recipient(self, logged_in_client, hannah):
        hannah._user_records[2] = {
            "user_name": "bob", "display_name": "Bob", "email": "bob@example.com",
            "trust_level": 5, "active": True, "system_messages": False, "type": "roomie", "linked_accounts": {},
        }
        bob_id = 2
        logged_in_client.post("/messages/send", data={"recipient_id": str(bob_id), "content": "Hallo Bob"})
        created = next(m for m in hannah._messages.values() if m["content"] == "Hallo Bob")
        assert created["user_id"] == bob_id
        assert created["sender_user_id"] == 1
        assert created["source"] == "webui"
        assert created["reply_to_id"] == 0

    def test_send_message_requires_recipient_and_content(self, logged_in_client, hannah):
        before = len(hannah._messages)
        logged_in_client.post("/messages/send", data={"recipient_id": "", "content": ""})
        assert len(hannah._messages) == before

    def test_reply_to_user_message_sets_reply_to_id_and_goes_back_to_sender(self, logged_in_client, hannah):
        logged_in_client.post("/messages/2/reply", data={"content": "Klar, rufe zurück."})
        created = next(m for m in hannah._messages.values() if m["content"] == "Klar, rufe zurück.")
        assert created["user_id"] == 2
        assert created["sender_user_id"] == 1
        assert created["reply_to_id"] == 2

    def test_reply_to_system_message_is_ignored(self, logged_in_client, hannah):
        logged_in_client.post("/messages/1/reply", data={"content": "Sollte nicht ankommen"})
        assert not any(m["content"] == "Sollte nicht ankommen" for m in hannah._messages.values())

    def test_delete_message(self, logged_in_client, hannah):
        logged_in_client.post("/messages/1/delete")
        assert 1 not in hannah._messages
