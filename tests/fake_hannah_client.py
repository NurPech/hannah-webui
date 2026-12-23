"""In-memory stand-in for grpc_client.HannahClient — same method surface, no network,
no real Hannah Core needed. Built from real hannah_pb2 messages so route/template code
is exercised against the exact wire types Core actually sends."""
import json

from hannah_proto.v2 import hannah_pb2


class FakeHannahClient:
    def __init__(self):
        self.legacy_core = False
        self._rooms = {
            "kueche": "Küche",
            "wohnzimmer": "Wohnzimmer",
            "bad": "Bad",
        }
        self._groups = {
            "erdgeschoss": {"display_name": "Erdgeschoss", "device_ids": ["kueche-esp"]},
        }
        self._satellites = {
            "kueche-esp": {
                "display_name": "Küche01",
                "room_id": "kueche",
                "live_room": "kueche",
                "last_seen": "2026-06-27 12:00:00",
                "connected": True,
                "owner_user_id": 0,
                "firmware_version": "1.4.0",
                "update_available": False,
                "new_version": "",
                "smalltalk_followup_listen": False,
            },
            "bad-esp": {
                "display_name": "Bad01",
                "room_id": "bad",
                "live_room": "",
                "last_seen": "2026-06-20 08:00:00",
                "connected": False,
                "owner_user_id": 0,
                "firmware_version": "1.4.0",
                "update_available": False,
                "new_version": "",
                "smalltalk_followup_listen": False,
            },
        }
        self._users = {"claude": "claude", "admin": "admin"}
        self._channels = []
        self.component_versions = hannah_pb2.GetComponentVersionsResponse(
            latest_available=True, latest_checked_at=1782000000,
            components=[
                hannah_pb2.ComponentVersionInfo(
                    component="core", instance_id="core-1", version="2.14.1", latest_version="2.14.1",
                    comparison=hannah_pb2.VERSION_COMPARISON_UP_TO_DATE,
                ),
            ],
        )
        self._user_records = {
            1: {
                "user_name": "leonie", "display_name": "Leonie", "email": "leonie@example.com",
                "trust_level": 8, "active": True, "system_messages": True, "type": "roomie",
                "linked_accounts": {},
            },
        }
        self._next_user_id = 2
        self._residents = {
            "leonie_roomie": {"roomie_id": "leonie", "display_name": "Leonie", "type": "roomie", "home": True},
        }
        self._categories = {1: "nlu", 2: "llm", 3: "iobroker"}
        self._settings = {
            1: {"category_id": 1, "name": "turn_on_words", "value": ["an", "einschalten"]},
            2: {"category_id": 2, "name": "system_prompt", "value": "Du bist Hannah.\nDeine Antworten werden per Sprachausgabe vorgelesen."},
            3: {"category_id": 3, "name": "state_names", "value": {"on": "on", "level": "level"}},
            4: {"category_id": 1, "name": "enabled", "value": True},
        }
        self._triggers = {
            "aussentuer_abend": {
                "when": {"time": "23:00", "days": ["mon", "tue", "wed", "thu", "fri"]},
                "cancel_when": None, "on_response": [], "actions": [],
                "say": "Leonie, denk an die Außentüren.", "ask": "", "rephrase": True,
                "target": "all", "cooldown": 3600, "delay": "",
            },
        }
        self._alarms = {
            1: {
                "satellite_id": "kueche-esp", "time": "06:30", "weekdays": [0, 1, 2, 3, 4],
                "skip_dates": [], "one_shot_date": "", "enabled": True, "label": "Aufstehen", "user_id": 1,
            },
        }
        self._next_alarm_id = 2
        self._ble_tags = {
            1: {"mac_address": "aa:bb:cc:dd:ee:ff", "label": "Schlüsselanhänger", "user_id": 1},
        }
        self._next_ble_tag_id = 2
        self._cars = {
            1: {"topic_prefix": "vwconnect/golf", "home_address": "Musterstraße 1", "owner_user_ids": [1], "name": "Golf"},
        }
        self._next_car_id = 2
        self._presence_sources = {
            1: {
                "user_id": 1, "source_type": "ble_tag", "reference": "aa:bb:cc:dd:ee:ff",
                "home_confidence": 0.9, "away_confidence": 0.6, "enabled": True,
            },
        }
        self._next_presence_source_id = 2
        self._messages = {
            1: {
                "user_id": 1, "content": "Es ist kalt draußen, Fenster prüfen.", "source": "weather",
                "created_at": "2026-08-18 07:00:00", "sender_user_id": 0, "reply_to_id": 0,
            },
            2: {
                "user_id": 1, "content": "Kannst du später zurückrufen?", "source": "webui",
                "created_at": "2026-08-18 09:00:00", "sender_user_id": 2, "reply_to_id": 0,
            },
        }
        self._next_message_id = 3
        self._activity_log = {
            1: {
                "ts": "2026-08-12 08:10:00", "channel_type": "satellite", "channel_id": "kueche-esp",
                "user_id": 1, "raw_text": "Wie ist das Wetter", "intent_name": "weather",
                "intent_meta_json": "", "answer_text": "Heute sonnig, 22 Grad.", "has_audio": True,
            },
            2: {
                "ts": "2026-08-12 08:15:00", "channel_type": "telegram", "channel_id": "123456789",
                "user_id": 1, "raw_text": "Wecker für 7 Uhr", "intent_name": "alarm_create",
                "intent_meta_json": "", "answer_text": "Alarm gesetzt.", "has_audio": False,
            },
            3: {
                "ts": "2026-08-11 20:00:00", "channel_type": "satellite", "channel_id": "kueche-esp",
                "user_id": 2, "raw_text": "Licht an", "intent_name": "device_control",
                "intent_meta_json": "", "answer_text": "Mach ich.", "has_audio": True,
            },
        }

    def connect(self) -> None:
        pass

    def close(self) -> None:
        pass

    def login(self, username, password):
        if self._users.get(username) != password:
            return False, None
        if username == "admin":
            user = hannah_pb2.User(id=2, user_name=username, display_name="Admin", trust_level=10, active=True)
        else:
            user = hannah_pb2.User(id=1, user_name=username, display_name=username, trust_level=7, active=True)
        return True, user

    def get_rooms(self):
        return [hannah_pb2.Room(room_id=rid, display_name=name) for rid, name in self._rooms.items()]

    def get_groups(self):
        result = []
        for group_id, g in self._groups.items():
            satellites = [
                hannah_pb2.GroupSatellite(
                    device_id=device_id,
                    display_name=self._satellites[device_id].get("display_name") or "",
                    room_id=self._satellites[device_id].get("room_id") or "",
                )
                for device_id in g["device_ids"] if device_id in self._satellites
            ]
            result.append(hannah_pb2.Group(group_id=group_id, display_name=g["display_name"], satellites=satellites))
        return result

    def get_group(self, group_id):
        return next((g for g in self.get_groups() if g.group_id == group_id), None)

    def create_group(self, group_id, display_name):
        if group_id in self._groups:
            return False
        self._groups[group_id] = {"display_name": display_name, "device_ids": []}
        return True

    def update_group(self, group_id, display_name):
        if group_id not in self._groups:
            return False
        self._groups[group_id]["display_name"] = display_name
        return True

    def delete_group(self, group_id):
        return self._groups.pop(group_id, None) is not None

    def set_group_satellites(self, group_id, device_ids):
        if group_id not in self._groups:
            return False
        self._groups[group_id]["device_ids"] = list(device_ids)
        return True

    def get_component_versions(self):
        # None = Core cannot tell (hannah.v1-only or without the RPC), like the real client.
        # Tests replace this attribute to seed UPDATE_AVAILABLE & co.
        return self.component_versions

    def get_devices(self):
        base ="javascript.0.virtualDevice.Licht.EG.Wohnzimmer.DeckeSeite"
        licht = hannah_pb2.DeviceInfo(
            id=base, name="DeckeSeite", device_class=hannah_pb2.DEVICE_CLASS_LIGHT, available=True,
            slots=[
                hannah_pb2.Slot(slot_id="on", kind=hannah_pb2.SLOT_KIND_ON, writable=True, identifier=f"{base}.on",
                                value=hannah_pb2.SlotValue(boolean=True)),
                hannah_pb2.Slot(slot_id="brightness", kind=hannah_pb2.SLOT_KIND_BRIGHTNESS, writable=True,
                                identifier=f"{base}.level", unit="%", value=hannah_pb2.SlotValue(number=75)),
                hannah_pb2.Slot(slot_id="color", kind=hannah_pb2.SLOT_KIND_COLOR, writable=True,
                                identifier=f"{base}.color", value=hannah_pb2.SlotValue(rgb=0xFF8000)),
            ],
        )
        klima = hannah_pb2.DeviceInfo(
            id="klima.wz", name="Klima", device_class=hannah_pb2.DEVICE_CLASS_CLIMATE, available=True,
            slots=[
                hannah_pb2.Slot(slot_id="mode", kind=hannah_pb2.SLOT_KIND_MODE, writable=True,
                                identifier="klima.wz.mode", options=["cool", "heat"],
                                value=hannah_pb2.SlotValue(text="cool")),
                # No identifier: a trigger cannot address this slot
                hannah_pb2.Slot(slot_id="temperature", kind=hannah_pb2.SLOT_KIND_TEMPERATURE,
                                value=hannah_pb2.SlotValue(number=21.5)),
            ],
        )
        fenster = hannah_pb2.DeviceInfo(
            id="fenster.wz", name="Fenster", device_class=hannah_pb2.DEVICE_CLASS_CONTACT, available=False,
            subtype=hannah_pb2.DEVICE_SUBTYPE_WINDOW,
            slots=[
                hannah_pb2.Slot(slot_id="open", kind=hannah_pb2.SLOT_KIND_OPEN, identifier="fenster.wz.open",
                                value=hannah_pb2.SlotValue(boolean=False)),
            ],
        )
        return [
            hannah_pb2.RoomInfo(key="wohnzimmer", name="Wohnzimmer", devices=[licht, klima, fenster]),
        ]

    def submit_text(self, text, source_service="", source_user_id=""):
        who = "Gast"
        if source_service and source_user_id:
            for user_id, u in self._user_records.items():
                if u["linked_accounts"].get(source_service) == source_user_id:
                    who = u["display_name"]
                    break
        return f"Echo für {who}: {text}", "echo"

    def get_satellites(self):
        result = []
        for device_id, sat in self._satellites.items():
            room_id = sat.get("room_id") or ""
            live_room = sat.get("live_room", "")
            owner_user_id = sat.get("owner_user_id") or 0
            owner = self._user_records.get(owner_user_id)
            result.append(hannah_pb2.Satellite(
                device_id=device_id,
                room=live_room,
                display_name=sat.get("display_name") or "",
                room_id=room_id,
                room_display_name=self._rooms.get(room_id, ""),
                last_seen=sat.get("last_seen") or "",
                connected=sat.get("connected", False),
                room_mismatch=sat.get("connected", False) and live_room != room_id,
                owner_user_id=owner_user_id,
                owner_display_name=owner["display_name"] if owner else "",
                firmware_version=sat.get("firmware_version") or "",
                update_available=sat.get("update_available", False),
                new_version=sat.get("new_version") or "",
                smalltalk_followup_listen=sat.get("smalltalk_followup_listen", False),
            ))
        return result

    def set_satellite_room(self, device_id, room_id, requestor_id):
        if device_id not in self._satellites:
            return False, "satellite not found"
        self._satellites[device_id]["room_id"] = room_id or ""
        return True, "updated"

    def set_satellite_display_name(self, device_id, display_name, requestor_id):
        if device_id not in self._satellites:
            return False, "satellite not found"
        self._satellites[device_id]["display_name"] = display_name
        return True, "updated"

    def set_satellite_owner(self, device_id, user_id, requestor_id):
        if device_id not in self._satellites:
            return False, "satellite not found"
        self._satellites[device_id]["owner_user_id"] = user_id or 0
        return True, "updated"

    def delete_satellite(self, device_id, requestor_id):
        return (True, "deleted") if self._satellites.pop(device_id, None) is not None else (False, "satellite not found")

    def trigger_firmware_update(self, device_id):
        if device_id not in self._satellites:
            return False, "satellite not found"
        return True, "triggered"

    def set_satellite_followup(self, device_id, enabled, requestor_id):
        if device_id not in self._satellites:
            return False, "satellite not found"
        self._satellites[device_id]["smalltalk_followup_listen"] = enabled
        return True, "updated"

    def start_voice_enrollment(self, satellite_id, user_id, requestor_id):
        sat = self._satellites.get(satellite_id)
        if sat is None:
            return False, "satellite not found"
        if not sat.get("connected", False):
            return False, "satellite offline"
        return True, "enrollment started"

    def get_settings(self):
        categories = [hannah_pb2.Category(id=cid, name=name) for cid, name in self._categories.items()]
        settings = [
            hannah_pb2.Setting(id=sid, category_id=s["category_id"], name=s["name"], value=json.dumps(s["value"]))
            for sid, s in self._settings.items()
        ]
        return categories, settings

    def update_setting(self, setting_id, value_json):
        if setting_id not in self._settings:
            return False, "setting not found"
        try:
            value = json.loads(value_json)
        except json.JSONDecodeError as e:
            return False, f"invalid JSON for setting {setting_id}: {e}"
        self._settings[setting_id]["value"] = value
        return True, "updated"

    def get_users(self, include_inactive=True):
        users = []
        for uid, u in self._user_records.items():
            if not include_inactive and not u["active"]:
                continue
            users.append(hannah_pb2.User(
                id=uid, user_name=u["user_name"], display_name=u["display_name"],
                trust_level=u["trust_level"], active=u["active"], system_messages=u["system_messages"],
                email=u["email"], type=u["type"], linked_accounts=u["linked_accounts"],
                night_end=u.get("night_end", ""),
            ))
        return users

    def get_residents(self):
        return [
            hannah_pb2.Resident(id=rid, roomie_id=r["roomie_id"], display_name=r["display_name"], type=r["type"], home=r["home"])
            for rid, r in self._residents.items()
        ]

    def create_user(self, username, password, email, display_name, user_type):
        if any(u["user_name"] == username for u in self._user_records.values()):
            return False, "username oder email existiert bereits"
        user_id = self._next_user_id
        self._next_user_id += 1
        self._user_records[user_id] = {
            "user_name": username, "display_name": display_name or username, "email": email,
            "trust_level": 5, "active": True, "system_messages": False, "type": user_type or "roomie",
            "linked_accounts": {},
        }
        return True, "created"

    def update_user(self, user_id, display_name, email, user_type, is_active, password="", night_end=None):
        if user_id not in self._user_records:
            return False, "User nicht gefunden."
        u = self._user_records[user_id]
        u["display_name"] = display_name.strip() or u["user_name"]
        u["email"] = email.strip() or u["email"]
        u["type"] = user_type or u["type"]
        u["active"] = bool(is_active)
        if night_end is not None:
            u["night_end"] = night_end
        return True, "updated"

    def delete_user(self, user_id):
        return self._user_records.pop(user_id, None) is not None

    def set_trust_level(self, user_id, level):
        if user_id not in self._user_records:
            return False
        self._user_records[user_id]["trust_level"] = level
        return True

    def set_system_messages(self, user_id, enabled):
        if user_id not in self._user_records:
            return False
        self._user_records[user_id]["system_messages"] = bool(enabled)
        return True

    def link_account(self, user_id, service, account_id, provider_payload=""):
        if user_id not in self._user_records:
            return False
        self._user_records[user_id]["linked_accounts"][service] = account_id
        return True

    def unlink_account(self, user_id, service, requestor_id):
        if user_id not in self._user_records:
            return False
        self._user_records[user_id]["linked_accounts"].pop(service, None)
        return True

    def get_channels(self):
        return list(self._channels)

    def create_link_token(self, user_id, service):
        channel = next((c for c in self._channels if c.service == service and c.supports_link), None)
        if channel is None:
            return hannah_pb2.CreateLinkTokenResponse(ok=False, message=f"Kein Adapter für {service} verbunden.")
        return hannah_pb2.CreateLinkTokenResponse(
            ok=True, token="tok123", link_url="https://t.me/HannahBot?start=tok123", expires_at=0,
        )

    def get_triggers(self):
        return [
            hannah_pb2.Trigger(
                id=tid, when_json=json.dumps(t["when"]),
                cancel_when_json=json.dumps(t["cancel_when"]) if t["cancel_when"] else "",
                on_response_json=json.dumps(t["on_response"]), actions_json=json.dumps(t["actions"]),
                say=t["say"], ask=t["ask"], rephrase=t["rephrase"], target=t["target"],
                cooldown=t["cooldown"], delay=t["delay"],
            )
            for tid, t in self._triggers.items()
        ]

    def create_trigger(self, trigger_id, when, cancel_when, on_response, actions, say, ask, rephrase, target, cooldown, delay):
        if trigger_id in self._triggers:
            return False, "id existiert bereits"
        self._triggers[trigger_id] = {
            "when": when, "cancel_when": cancel_when, "on_response": on_response, "actions": actions,
            "say": say, "ask": ask, "rephrase": rephrase, "target": target, "cooldown": cooldown, "delay": delay,
        }
        return True, "created"

    def update_trigger(self, trigger_id, when, cancel_when, on_response, actions, say, ask, rephrase, target, cooldown, delay):
        if trigger_id not in self._triggers:
            return False, "not found"
        self._triggers[trigger_id] = {
            "when": when, "cancel_when": cancel_when, "on_response": on_response, "actions": actions,
            "say": say, "ask": ask, "rephrase": rephrase, "target": target, "cooldown": cooldown, "delay": delay,
        }
        return True, "updated"

    def delete_trigger(self, trigger_id):
        return self._triggers.pop(trigger_id, None) is not None

    def get_alarms(self, user_id=None):
        alarms = [
            hannah_pb2.Alarm(
                id=aid, satellite_id=a["satellite_id"], time=a["time"], weekdays=a["weekdays"],
                skip_dates=a["skip_dates"], one_shot_date=a["one_shot_date"], enabled=a["enabled"],
                label=a["label"], user_id=a["user_id"],
            )
            for aid, a in self._alarms.items()
        ]
        if user_id is not None:
            alarms = [a for a in alarms if a.user_id == user_id]
        return alarms

    def create_alarm(self, satellite_id, time, weekdays, one_shot_date, label, user_id):
        alarm_id = self._next_alarm_id
        self._next_alarm_id += 1
        self._alarms[alarm_id] = {
            "satellite_id": satellite_id, "time": time, "weekdays": list(weekdays),
            "skip_dates": [], "one_shot_date": one_shot_date, "enabled": True,
            "label": label, "user_id": user_id,
        }
        return True, "created"

    def update_alarm(self, alarm_id, satellite_id, time, weekdays, skip_dates, one_shot_date, enabled, label):
        if alarm_id not in self._alarms:
            return False, "not found"
        self._alarms[alarm_id] = {
            "satellite_id": satellite_id, "time": time, "weekdays": list(weekdays),
            "skip_dates": list(skip_dates), "one_shot_date": one_shot_date, "enabled": enabled,
            "label": label, "user_id": self._alarms[alarm_id]["user_id"],
        }
        return True, "updated"

    def delete_alarm(self, alarm_id):
        return self._alarms.pop(alarm_id, None) is not None

    def get_ble_tags(self):
        return [
            hannah_pb2.BleTag(id=tid, mac_address=t["mac_address"], label=t["label"], user_id=t["user_id"])
            for tid, t in self._ble_tags.items()
        ]

    def create_ble_tag(self, mac_address, label, user_id):
        tag_id = self._next_ble_tag_id
        self._next_ble_tag_id += 1
        self._ble_tags[tag_id] = {"mac_address": mac_address, "label": label, "user_id": user_id}
        return True, "created"

    def update_ble_tag(self, tag_id, mac_address, label, user_id):
        if tag_id not in self._ble_tags:
            return False, "not found"
        self._ble_tags[tag_id] = {"mac_address": mac_address, "label": label, "user_id": user_id}
        return True, "updated"

    def delete_ble_tag(self, tag_id):
        return self._ble_tags.pop(tag_id, None) is not None

    def get_cars(self):
        return [
            hannah_pb2.Car(id=cid, topic_prefix=c["topic_prefix"], home_address=c["home_address"],
                            owner_user_ids=c["owner_user_ids"], name=c.get("name", ""))
            for cid, c in self._cars.items()
        ]

    def create_car(self, topic_prefix, home_address, owner_user_ids, name=""):
        car_id = self._next_car_id
        self._next_car_id += 1
        self._cars[car_id] = {
            "topic_prefix": topic_prefix, "home_address": home_address, "owner_user_ids": list(owner_user_ids),
            "name": name,
        }
        return True, "created"

    def update_car(self, car_id, topic_prefix, home_address, owner_user_ids, name=""):
        if car_id not in self._cars:
            return False, "not found"
        self._cars[car_id] = {
            "topic_prefix": topic_prefix, "home_address": home_address, "owner_user_ids": list(owner_user_ids),
            "name": name,
        }
        return True, "updated"

    def delete_car(self, car_id):
        return self._cars.pop(car_id, None) is not None

    def get_presence_sources(self, user_id=None):
        sources = [
            hannah_pb2.PresenceSource(
                id=sid, user_id=s["user_id"], source_type=s["source_type"], reference=s["reference"],
                home_confidence=s["home_confidence"], away_confidence=s["away_confidence"], enabled=s["enabled"],
            )
            for sid, s in self._presence_sources.items()
        ]
        if user_id is not None:
            sources = [s for s in sources if s.user_id == user_id]
        return sources

    def create_presence_source(self, user_id, source_type, reference, home_confidence, away_confidence, enabled):
        source_id = self._next_presence_source_id
        self._next_presence_source_id += 1
        self._presence_sources[source_id] = {
            "user_id": user_id, "source_type": source_type, "reference": reference,
            "home_confidence": home_confidence, "away_confidence": away_confidence, "enabled": enabled,
        }
        return True, "created"

    def update_presence_source(self, source_id, user_id, source_type, reference, home_confidence, away_confidence, enabled):
        if source_id not in self._presence_sources:
            return False, "not found"
        self._presence_sources[source_id] = {
            "user_id": user_id, "source_type": source_type, "reference": reference,
            "home_confidence": home_confidence, "away_confidence": away_confidence, "enabled": enabled,
        }
        return True, "updated"

    def delete_presence_source(self, source_id):
        return self._presence_sources.pop(source_id, None) is not None

    def list_activity_log(self, requestor_id, filter_user_id=0, page_size=30, before_id=0):
        target_user_id = filter_user_id or requestor_id
        entries = sorted(
            ((aid, e) for aid, e in self._activity_log.items() if e["user_id"] == target_user_id),
            key=lambda kv: kv[0], reverse=True,
        )
        if before_id:
            entries = [(aid, e) for aid, e in entries if aid < before_id]
        page = entries[:page_size]
        has_more = len(entries) > page_size
        result = [
            hannah_pb2.ActivityLogEntry(
                id=aid, ts=e["ts"], channel_type=e["channel_type"], channel_id=e["channel_id"],
                user_id=e["user_id"], raw_text=e["raw_text"], intent_name=e["intent_name"],
                intent_meta_json=e["intent_meta_json"], answer_text=e["answer_text"], has_audio=e["has_audio"],
            )
            for aid, e in page
        ]
        return result, has_more

    def list_messages(self, requestor_id, filter_user_id=0):
        target_user_id = filter_user_id or requestor_id
        return [
            hannah_pb2.Message(
                id=mid, user_id=m["user_id"], content=m["content"], source=m["source"],
                created_at=m["created_at"], sender_user_id=m["sender_user_id"], reply_to_id=m["reply_to_id"],
            )
            for mid, m in sorted(self._messages.items()) if m["user_id"] == target_user_id
        ]

    def create_message(self, user_id, content, source, sender_user_id=0, reply_to_id=0):
        message_id = self._next_message_id
        self._next_message_id += 1
        self._messages[message_id] = {
            "user_id": user_id, "content": content, "source": source,
            "created_at": "2026-08-18 12:00:00", "sender_user_id": sender_user_id, "reply_to_id": reply_to_id,
        }
        return True, "created"

    def delete_message(self, requestor_id, message_id):
        return self._messages.pop(message_id, None) is not None

    def stream_activity_audio(self, requestor_id, activity_log_id):
        entry = self._activity_log.get(activity_log_id)
        if not entry or not entry["has_audio"]:
            return b"", 0
        return b"\x01\x00" * 8000, 16000
