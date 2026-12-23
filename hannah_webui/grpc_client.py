"""Synchronous gRPC client for Hannah Core. Flask handles requests synchronously
(no asyncio event loop), so this uses the plain grpc API rather than grpc.aio
like telegram/hannah_telegram/grpc_client.py does."""
from __future__ import annotations

import json
import logging
from typing import Optional

import grpc

from hannah_grpc import client as hannah_client
from hannah_grpc.translate import NotTranslatable
from hannah_proto.v2 import hannah_pb2

log = logging.getLogger(__name__)


class HannahClient:
    """Thin synchronous wrapper around the Hannah gRPC stub.

    Works with hannah.v2 types only. Against a Core too old for hannah.v2, calls go to the
    hannah.v1 path (N−1) and are translated by hannah_grpc.client.SyncVersionedStub (#71)."""

    def __init__(self, host: str, port: int) -> None:
        self._address = f"{host}:{port}"
        self._raw_channel: Optional[grpc.Channel] = None
        self._channel: Optional[grpc.Channel] = None
        self._stubs: Optional[hannah_client.SyncVersionedStub] = None
        self._was_ready = False

    def connect(self) -> None:
        # x-proto-version and x-compat-version (hannah-proto#10/hannah#217) on every call,
        # x-compat-version per service path (v2 or N−1).
        self._raw_channel = grpc.insecure_channel(self._address)
        self._raw_channel.subscribe(self._on_connectivity)
        self._channel = grpc.intercept_channel(self._raw_channel, *hannah_client.sync_interceptors())
        self._stubs = hannah_client.SyncVersionedStub(self._channel)
        log.info("gRPC channel to Hannah at %s created", self._address)

    def _on_connectivity(self, state: grpc.ChannelConnectivity) -> None:
        # The connection to Core dropped (restart, maybe an update or downgrade): probe the
        # API generation again on the next call.
        if state == grpc.ChannelConnectivity.READY:
            self._was_ready = True
        elif self._was_ready and state in (grpc.ChannelConnectivity.TRANSIENT_FAILURE, grpc.ChannelConnectivity.IDLE):
            self._was_ready = False
            if self._stubs:
                self._stubs.reset()

    @property
    def _stub(self):
        assert self._stubs, "call connect() first"
        return self._stubs.resolve_translated()

    @property
    def legacy_core(self) -> bool:
        """True if Core only serves hannah.v1, so v2-only fields don't exist there."""
        assert self._stubs, "call connect() first"
        self._stubs.resolve()
        return self._stubs.previous

    def close(self) -> None:
        if self._raw_channel:
            self._raw_channel.unsubscribe(self._on_connectivity)
        if self._channel:
            self._channel.close()

    def login(self, username: str, password: str) -> tuple[bool, Optional["hannah_pb2.User"]]:
        """Verifies credentials against Core's user registry. Returns (found, user_or_None).
        Core rejects both an unknown username and a wrong password for a known one with a
        gRPC-level UNAUTHENTICATED status (not just resp.found=False) — caught here and folded
        into the normal "not found" result so the login page shows its usual invalid-credentials
        message instead of falling through to app.py's global grpc.RpcError handler ("Core nicht
        erreichbar"), see hannah-webui#51. Any other RpcError (Core actually unreachable) still
        propagates to that handler."""
        assert self._stub, "call connect() first"
        try:
            resp = self._stub.Login(hannah_pb2.LoginRequest(username=username, password=password))
        except grpc.RpcError as e:
            if e.code() == grpc.StatusCode.UNAUTHENTICATED:
                return False, None
            raise
        return resp.found, (resp.user if resp.found else None)

    def get_rooms(self) -> list["hannah_pb2.Room"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetRooms(hannah_pb2.Empty()).rooms)

    def get_groups(self) -> list["hannah_pb2.Group"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetGroups(hannah_pb2.Empty()).groups)

    def get_group(self, group_id: str) -> Optional["hannah_pb2.Group"]:
        return next((g for g in self.get_groups() if g.group_id == group_id), None)

    def create_group(self, group_id: str, display_name: str) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.CreateGroup(hannah_pb2.CreateGroupRequest(group_id=group_id, display_name=display_name))
        return resp.ok

    def update_group(self, group_id: str, display_name: str) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdateGroup(hannah_pb2.UpdateGroupRequest(group_id=group_id, display_name=display_name))
        return resp.ok

    def delete_group(self, group_id: str) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteGroup(hannah_pb2.DeleteGroupRequest(group_id=group_id))
        return resp.ok

    def set_group_satellites(self, group_id: str, device_ids: list[str]) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.SetGroupSatellites(hannah_pb2.SetGroupSatellitesRequest(group_id=group_id, device_ids=device_ids))
        return resp.ok

    def get_satellites(self) -> list["hannah_pb2.Satellite"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetSatellites(hannah_pb2.Empty()).satellites)

    def set_satellite_room(self, device_id: str, room_id: str, requestor_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.SetSatelliteRoom(hannah_pb2.SetSatelliteRoomRequest(device_id=device_id, room_id=room_id, requestor_id=requestor_id))
        return resp.ok, resp.message

    def set_satellite_display_name(self, device_id: str, display_name: str, requestor_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.SetSatelliteDisplayName(
            hannah_pb2.SetSatelliteDisplayNameRequest(device_id=device_id, display_name=display_name, requestor_id=requestor_id)
        )
        return resp.ok, resp.message

    def delete_satellite(self, device_id: str, requestor_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteSatellite(
            hannah_pb2.DeleteSatelliteRequest(device_id=device_id, requestor_id=requestor_id)
        )
        return resp.ok, resp.message

    def set_satellite_owner(self, device_id: str, user_id: int, requestor_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.SetSatelliteOwner(hannah_pb2.SetSatelliteOwnerRequest(device_id=device_id, user_id=user_id, requestor_id=requestor_id))
        return resp.ok, resp.message

    def trigger_firmware_update(self, device_id: str) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.TriggerFirmwareUpdate(hannah_pb2.TriggerFirmwareUpdateRequest(device=device_id))
        return resp.ok, resp.message

    def set_satellite_followup(self, device_id: str, enabled: bool, requestor_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.SetSatelliteSmalltalkFollowup(
            hannah_pb2.SetSatelliteSmalltalkFollowupRequest(device_id=device_id, enabled=enabled, requestor_id=requestor_id)
        )
        return resp.ok, resp.message

    def get_settings(self) -> tuple[list["hannah_pb2.Category"], list["hannah_pb2.Setting"]]:
        assert self._stub, "call connect() first"
        resp = self._stub.GetSettings(hannah_pb2.Empty())
        return list(resp.categories), list(resp.settings)

    def update_setting(self, setting_id: int, value_json: str) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdateConfig(hannah_pb2.UpdateConfigRequest(
            updates=[hannah_pb2.SettingUpdate(setting_id=setting_id, value=value_json)]
        ))
        return resp.ok, resp.message

    def get_users(self, include_inactive: bool = True) -> list["hannah_pb2.User"]:
        assert self._stub, "call connect() first"
        resp = self._stub.GetUsers(hannah_pb2.GetUsersRequest(include_inactive=include_inactive))
        return list(resp.users)

    def get_residents(self) -> list["hannah_pb2.Resident"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetResidents(hannah_pb2.Empty()).residents)

    def create_user(self, username: str, password: str, email: str, display_name: str, user_type: str) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.CreateUser(hannah_pb2.CreateUserRequest(
            username=username, password=password, email=email, display_name=display_name, type=user_type,
        ))
        return resp.ok, resp.message

    def update_user(self, user_id: int, display_name: str, email: str, user_type: str, is_active: bool, password: str = "", night_end: str | None = None) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdateUser(hannah_pb2.UpdateUserRequest(
            user_id=user_id, display_name=display_name, email=email, type=user_type,
            is_active=is_active, password=password, night_end=night_end,
        ))
        return resp.ok, resp.message

    def delete_user(self, user_id: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteUser(hannah_pb2.DeleteUserRequest(user_id=user_id))
        return resp.ok

    def set_trust_level(self, user_id: int, level: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.SetTrustLevel(hannah_pb2.SetTrustLevelRequest(user_id=user_id, level=level))
        return resp.ok

    def set_system_messages(self, user_id: int, enabled: bool) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.SetSystemMessages(hannah_pb2.SetSystemMessagesRequest(user_id=user_id, enabled=enabled))
        return resp.ok

    def link_account(self, user_id: int, service: str, account_id: str, provider_payload: str = "") -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.LinkAccount(hannah_pb2.LinkAccountRequest(
            user_id=user_id, service=service, account_id=account_id, provider_payload=provider_payload,
        ))
        return resp.ok

    def unlink_account(self, user_id: int, service: str, requestor_id: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.UnlinkAccount(hannah_pb2.UnlinkAccountRequest(
            user_id=user_id, service=service, requestor_id=requestor_id,
        ))
        return resp.ok

    def get_channels(self) -> list["hannah_pb2.ChannelInfo"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetChannels(hannah_pb2.Empty()).channels)

    def create_link_token(self, user_id: int, service: str) -> "hannah_pb2.CreateLinkTokenResponse":
        assert self._stub, "call connect() first"
        return self._stub.CreateLinkToken(hannah_pb2.CreateLinkTokenRequest(user_id=user_id, service=service))

    def get_triggers(self) -> list["hannah_pb2.Trigger"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetTriggers(hannah_pb2.Empty()).triggers)

    def create_trigger(self, trigger_id: str, when, cancel_when, on_response: list, actions: list,
                        say: str, ask: str, rephrase: bool, target: str, cooldown: int, delay: str) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.CreateTrigger(hannah_pb2.CreateTriggerRequest(
            id=trigger_id, when_json=json.dumps(when), cancel_when_json=json.dumps(cancel_when) if cancel_when else "",
            on_response_json=json.dumps(on_response or []), actions_json=json.dumps(actions or []),
            say=say, ask=ask, rephrase=rephrase, target=target, cooldown=cooldown, delay=delay,
        ))
        return resp.ok, resp.message

    def update_trigger(self, trigger_id: str, when, cancel_when, on_response: list, actions: list,
                        say: str, ask: str, rephrase: bool, target: str, cooldown: int, delay: str) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdateTrigger(hannah_pb2.UpdateTriggerRequest(
            id=trigger_id, when_json=json.dumps(when), cancel_when_json=json.dumps(cancel_when) if cancel_when else "",
            on_response_json=json.dumps(on_response or []), actions_json=json.dumps(actions or []),
            say=say, ask=ask, rephrase=rephrase, target=target, cooldown=cooldown, delay=delay,
        ))
        return resp.ok, resp.message

    def delete_trigger(self, trigger_id: str) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteTrigger(hannah_pb2.DeleteTriggerRequest(id=trigger_id))
        return resp.ok

    def get_devices(self) -> list["hannah_pb2.RoomInfo"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetDevices(hannah_pb2.Empty()).rooms)

    def get_component_versions(self) -> Optional["hannah_pb2.GetComponentVersionsResponse"]:
        """Running component instances with their version and the comparison against the latest
        public version (#76). None = Core cannot tell: either it runs hannah.v2 without the RPC
        (UNIMPLEMENTED) or it only serves hannah.v1, where the call has no counterpart
        (NotTranslatable) — both mean "no version info available", not an error. Any other
        RpcError (Core actually unreachable) still propagates."""
        assert self._stub, "call connect() first"
        try:
            return self._stub.GetComponentVersions(hannah_pb2.Empty())
        except NotTranslatable:
            return None
        except grpc.RpcError as e:
            if e.code() == grpc.StatusCode.UNIMPLEMENTED:
                return None
            raise

    def submit_text(self, text: str, source_service: str = "", source_user_id: str = "") -> tuple[str, str]:
        """source_service/source_user_id identify the caller via the linked-accounts
        table (like ControlDevice) — Core resolves the user itself, an empty pair is
        treated as an anonymous guest."""
        assert self._stub, "call connect() first"
        resp = self._stub.SubmitText(hannah_pb2.SubmitTextRequest(
            text=text, source_service=source_service, source_user_id=source_user_id,
        ))
        return resp.answer, resp.intent_name

    def get_alarms(self, user_id: Optional[int] = None) -> list["hannah_pb2.Alarm"]:
        """GetAlarms returns every alarm — Core has no user_id filter on the RPC — so
        callers scoping to a single user (i.e. /me, where alarms are personal data)
        filter client-side."""
        assert self._stub, "call connect() first"
        alarms = list(self._stub.GetAlarms(hannah_pb2.Empty()).alarms)
        if user_id is not None:
            alarms = [a for a in alarms if a.user_id == user_id]
        return alarms

    def create_alarm(self, satellite_id: str, time: str, weekdays: list[int], one_shot_date: str,
                      label: str, user_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.CreateAlarm(hannah_pb2.CreateAlarmRequest(
            satellite_id=satellite_id, time=time, weekdays=weekdays,
            one_shot_date=one_shot_date, label=label, user_id=user_id,
        ))
        return resp.ok, resp.message

    def update_alarm(self, alarm_id: int, satellite_id: str, time: str, weekdays: list[int],
                      skip_dates: list[str], one_shot_date: str, enabled: bool, label: str) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdateAlarm(hannah_pb2.UpdateAlarmRequest(
            id=alarm_id, satellite_id=satellite_id, time=time, weekdays=weekdays,
            skip_dates=skip_dates, one_shot_date=one_shot_date, enabled=enabled, label=label,
        ))
        return resp.ok, resp.message

    def delete_alarm(self, alarm_id: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteAlarm(hannah_pb2.DeleteAlarmRequest(id=alarm_id))
        return resp.ok

    def get_ble_tags(self) -> list["hannah_pb2.BleTag"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetBleTags(hannah_pb2.Empty()).tags)

    def create_ble_tag(self, mac_address: str, label: str, user_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.CreateBleTag(hannah_pb2.CreateBleTagRequest(
            mac_address=mac_address, label=label, user_id=user_id,
        ))
        return resp.ok, resp.message

    def update_ble_tag(self, tag_id: int, mac_address: str, label: str, user_id: int) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdateBleTag(hannah_pb2.UpdateBleTagRequest(
            id=tag_id, mac_address=mac_address, label=label, user_id=user_id,
        ))
        return resp.ok, resp.message

    def delete_ble_tag(self, tag_id: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteBleTag(hannah_pb2.DeleteBleTagRequest(id=tag_id))
        return resp.ok

    def get_cars(self) -> list["hannah_pb2.Car"]:
        assert self._stub, "call connect() first"
        return list(self._stub.GetCars(hannah_pb2.Empty()).cars)

    def create_car(self, topic_prefix: str, home_address: str, owner_user_ids: list[int], name: str = "") -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.CreateCar(hannah_pb2.CreateCarRequest(
            topic_prefix=topic_prefix, home_address=home_address, owner_user_ids=owner_user_ids, name=name,
        ))
        return resp.ok, resp.message

    def update_car(self, car_id: int, topic_prefix: str, home_address: str, owner_user_ids: list[int], name: str = "") -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdateCar(hannah_pb2.UpdateCarRequest(
            id=car_id, topic_prefix=topic_prefix, home_address=home_address, owner_user_ids=owner_user_ids, name=name,
        ))
        return resp.ok, resp.message

    def delete_car(self, car_id: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteCar(hannah_pb2.DeleteCarRequest(id=car_id))
        return resp.ok

    def get_presence_sources(self, user_id: Optional[int] = None) -> list["hannah_pb2.PresenceSource"]:
        """GetPresenceSources returns every source — like get_alarms(), Core has no
        user_id filter on the RPC, so the per-user editor filters client-side."""
        assert self._stub, "call connect() first"
        sources = list(self._stub.GetPresenceSources(hannah_pb2.Empty()).presence_sources)
        if user_id is not None:
            sources = [s for s in sources if s.user_id == user_id]
        return sources

    def create_presence_source(self, user_id: int, source_type: str, reference: str,
                                home_confidence: float, away_confidence: float, enabled: bool) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.CreatePresenceSource(hannah_pb2.CreatePresenceSourceRequest(
            user_id=user_id, source_type=source_type, reference=reference,
            home_confidence=home_confidence, away_confidence=away_confidence, enabled=enabled,
        ))
        return resp.ok, resp.message

    def update_presence_source(self, source_id: int, user_id: int, source_type: str, reference: str,
                                home_confidence: float, away_confidence: float, enabled: bool) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.UpdatePresenceSource(hannah_pb2.UpdatePresenceSourceRequest(
            id=source_id, user_id=user_id, source_type=source_type, reference=reference,
            home_confidence=home_confidence, away_confidence=away_confidence, enabled=enabled,
        ))
        return resp.ok, resp.message

    def delete_presence_source(self, source_id: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeletePresenceSource(hannah_pb2.DeletePresenceSourceRequest(id=source_id))
        return resp.ok

    def list_activity_log(self, requestor_id: int, filter_user_id: int = 0,
                           page_size: int = 30, before_id: int = 0) -> tuple[list["hannah_pb2.ActivityLogEntry"], bool]:
        assert self._stub, "call connect() first"
        resp = self._stub.ListActivityLog(hannah_pb2.ListActivityLogRequest(
            requestor_id=requestor_id, filter_user_id=filter_user_id, page_size=page_size, before_id=before_id,
        ))
        return list(resp.entries), resp.has_more

    def list_messages(self, requestor_id: int, filter_user_id: int = 0) -> list["hannah_pb2.Message"]:
        assert self._stub, "call connect() first"
        resp = self._stub.ListMessages(hannah_pb2.ListMessagesRequest(
            requestor_id=requestor_id, filter_user_id=filter_user_id,
        ))
        return list(resp.messages)

    def create_message(self, user_id: int, content: str, source: str,
                        sender_user_id: int = 0, reply_to_id: int = 0) -> tuple[bool, str]:
        assert self._stub, "call connect() first"
        resp = self._stub.CreateMessage(hannah_pb2.CreateMessageRequest(
            user_id=user_id, content=content, source=source,
            sender_user_id=sender_user_id, reply_to_id=reply_to_id,
        ))
        return resp.ok, resp.message

    def delete_message(self, requestor_id: int, message_id: int) -> bool:
        assert self._stub, "call connect() first"
        resp = self._stub.DeleteMessage(hannah_pb2.DeleteMessageRequest(requestor_id=requestor_id, id=message_id))
        return resp.ok

    def start_voice_enrollment(self, satellite_id: str, user_id: int, requestor_id: int) -> tuple[bool, str]:
        """Kicks off Core's guided voice-enrollment dialog at satellite_id — the dialog itself
        (questions, TTS, mic capture) runs entirely on the Core/satellite side afterwards, this
        call only starts it. user_id is who gets enrolled, requestor_id who asked (hannah#8)."""
        assert self._stub, "call connect() first"
        resp = self._stub.StartVoiceEnrollment(hannah_pb2.StartVoiceEnrollmentRequest(
            requestor_id=requestor_id, user_id=user_id, satellite_id=satellite_id,
        ))
        return resp.ok, resp.message

    def stream_activity_audio(self, requestor_id: int, activity_log_id: int) -> tuple[bytes, int]:
        """Buffers the full server-streamed PCM response — activity log clips are short
        (a few seconds of spoken audio), so buffering server-side and serving a proper
        WAV response is simpler and more browser-compatible than chunked streaming."""
        assert self._stub, "call connect() first"
        pcm = bytearray()
        sample_rate = 0
        for chunk in self._stub.StreamActivityAudio(hannah_pb2.StreamActivityAudioRequest(
            requestor_id=requestor_id, activity_log_id=activity_log_id,
        )):
            pcm.extend(chunk.pcm)
            sample_rate = sample_rate or chunk.sample_rate
        return bytes(pcm), sample_rate
