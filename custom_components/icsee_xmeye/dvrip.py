"""Minimaler DVRIP-Client (Xiongmai / XMEye / iCSee) – nur Standardbibliothek.

Blockierend; wird in Home Assistant ausschließlich im Executor aufgerufen.
"""
from __future__ import annotations

import hashlib
import json
import socket
import struct
import threading
import time

HDR = struct.Struct("<BB2xII2xHI")

LOGIN, KEEPALIVE, SYSINFO, CFG_SET, CFG_GET, ABILITY = 1000, 1006, 1020, 1040, 1042, 1360
PTZ, OPMACHINE, OPTIME_QUERY, SNAP = 1400, 1450, 1452, 1560

OK_RETS = (100, 150, 515, 522, 523, 603)
REBOOT_RETS = (150, 522, 603)


def sofia_hash(pw: str) -> str:
    d = hashlib.md5(pw.encode()).digest()
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    return "".join(chars[(d[2 * i] + d[2 * i + 1]) % 62] for i in range(8))


class DVRIPError(Exception):
    """Fehler bei der Kommunikation mit der Kamera."""


class DVRIPAuthError(DVRIPError):
    """Benutzer oder Passwort falsch."""


RET = {101: "Unbekannter Fehler", 102: "Nicht unterstützt", 103: "Ungültige Anfrage",
       105: "Nicht angemeldet", 106: "Benutzer/Passwort falsch", 107: "Keine Berechtigung",
       108: "Zeitüberschreitung", 117: "Ungültige Nachricht", 120: "Deaktiviert",
       121: "Verbindung abgelehnt", 202: "Nicht angemeldet", 203: "Passwort falsch",
       204: "Benutzer unzulässig", 205: "Benutzer gesperrt", 206: "Benutzer auf Sperrliste",
       207: "Benutzer bereits angemeldet", 208: "Eingabefehler", 210: "Objekt existiert nicht",
       211: "Objekt existiert nicht", 214: "Passwort falsch", 502: "Befehl ungültig",
       605: "Funktion nicht unterstützt", 606: "Konfiguration fehlgeschlagen",
       607: "Konfiguration existiert nicht", 608: "Analyse fehlgeschlagen"}
AUTH_RETS = (106, 203, 204, 205, 206, 214)


class Cam:
    def __init__(self, host, user, password, port=34567, timeout=6):
        self.host, self.user, self.password, self.port, self.timeout = host, user, password, port, timeout
        self.sock = None
        self.session = 0
        self.seq = 0
        self.lock = threading.RLock()
        self.last = 0.0

    # --- Verbindung -------------------------------------------------------
    def close(self):
        with self.lock:
            try:
                if self.sock:
                    self.sock.close()
            except OSError:
                pass
            finally:
                self.sock = None

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise DVRIPError("Verbindung getrennt")
            buf += chunk
        return buf

    def _send(self, msg, data):
        raw = data if isinstance(data, bytes) else json.dumps(data, separators=(",", ":")).encode()
        raw += b"\x0a\x00"
        self.sock.sendall(HDR.pack(255, 0, self.session, self.seq, msg, len(raw)) + raw)
        self.seq += 1

    def _recv(self):
        _head, _ver, _sess, _seq, msg, ln = HDR.unpack(self._recv_exact(20))
        return msg, self._recv_exact(ln)

    @staticmethod
    def _json(payload):
        payload = payload.rstrip(b"\x00").rstrip(b"\x0a").rstrip(b"\x00")
        return json.loads(payload.decode("utf-8", "replace")) if payload else {}

    def login(self):
        """Anmelden. Wirft DVRIPAuthError bei falschen Zugangsdaten, sonst DVRIPError."""
        with self.lock:
            self.close()
            try:
                self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
                self.session, self.seq = 0, 0
                self._send(LOGIN, {"EncryptType": "MD5", "LoginType": "DVRIP-Web",
                                   "PassWord": sofia_hash(self.password), "UserName": self.user})
                _, data = self._recv()
                r = self._json(data)
            except (OSError, ValueError, struct.error) as e:
                self.close()
                raise DVRIPError(f"{self.host}: {e}") from e
            ret = r.get("Ret")
            if ret not in (100, 515):
                self.close()
                text = RET.get(ret, ret)
                if ret in AUTH_RETS:
                    raise DVRIPAuthError(f"Anmeldung fehlgeschlagen: {text}")
                raise DVRIPError(f"Anmeldung fehlgeschlagen: {text}")
            self.session = int(r["SessionID"], 16)
            self.last = time.time()
            return r

    @property
    def sid(self):
        return "0x%08X" % self.session

    def _call(self, msg, data, binary=False):
        with self.lock:
            for attempt in (1, 2):
                try:
                    if not self.sock or time.time() - self.last > 20:
                        self.login()
                    if isinstance(data, dict) and "SessionID" in data:
                        data["SessionID"] = self.sid  # nach erneuter Anmeldung aktuelle Sitzung
                    self._send(msg, data)
                    _rmsg, payload = self._recv()
                    self.last = time.time()
                    if binary:
                        if payload[:2] != b"\xff\xd8":
                            try:
                                r = self._json(payload)
                            except ValueError:
                                r = {}
                            if r:
                                raise DVRIPError(f"Schnappschuss: {RET.get(r.get('Ret'), r.get('Ret'))}")
                        return payload
                    return self._json(payload)
                except DVRIPAuthError:
                    raise
                except (OSError, DVRIPError, ValueError, struct.error) as e:
                    self.close()
                    if attempt == 2:
                        raise e if isinstance(e, DVRIPError) else DVRIPError(f"{self.host}: {e}") from e

    # --- API ---------------------------------------------------------------
    @staticmethod
    def _check(r, name):
        ret = r.get("Ret")
        if ret not in OK_RETS:
            raise DVRIPError(f"{name}: {RET.get(ret, ret)}")
        return r

    def get(self, name, msg=CFG_GET):
        r = self._check(self._call(msg, {"Name": name, "SessionID": ""}), name)
        return r.get(name)

    def info(self, name="SystemInfo"):
        return self.get(name, SYSINFO)

    def ability(self, name="SystemFunction"):
        return self.get(name, ABILITY)

    def set(self, name, value):
        r = self._check(self._call(CFG_SET, {"Name": name, "SessionID": "", name: value}), name)
        return r.get("Ret")

    def machine(self, action):
        return self._call(OPMACHINE, {"Name": "OPMachine", "SessionID": "",
                                      "OPMachine": {"Action": action}}).get("Ret")

    def get_time(self):
        return self._call(OPTIME_QUERY, {"Name": "OPTimeQuery", "SessionID": ""}).get("OPTimeQuery")

    def set_time(self, when: str | None = None):
        """Uhrzeit setzen; when im Format 'YYYY-MM-DD HH:MM:SS' (lokale Zeit)."""
        t = when or time.strftime("%Y-%m-%d %H:%M:%S")
        return self._call(OPMACHINE, {"Name": "OPTimeSetting", "SessionID": "", "OPTimeSetting": t}).get("Ret")

    def ptz(self, command, start=True, step=5, preset=None, channel=0):
        """Richtungsbefehle: start=True startet die Bewegung, start=False stoppt sie.
        Presets: GotoPreset / SetPreset / ClearPreset mit preset=Nummer."""
        if preset is None:
            preset = 65535 if start else -1
        return self._call(PTZ, {"Name": "OPPTZControl", "SessionID": "", "OPPTZControl": {
            "Command": command, "Parameter": {
                "AUX": {"Number": 0, "Status": "On"}, "Channel": channel, "MenuOpts": "Enter",
                "POINT": {"bottom": 0, "left": 0, "right": 0, "top": 0},
                "Pattern": "SetBegin", "Preset": preset, "Step": step, "Tour": 0}}}).get("Ret")

    def snapshot(self, channel=0):
        return self._call(SNAP, {"Name": "OPSNAP", "SessionID": "", "OPSNAP": {"Channel": channel}}, binary=True)


def discover(timeout=2.0):
    """XMEye-Geräte im LAN per UDP-Broadcast (Port 34569) finden."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("", 34569))
        s.settimeout(0.3)
        pkt = HDR.pack(255, 0, 0, 0, 1530, 0)
        s.sendto(pkt, ("255.255.255.255", 34569))
        found, end = {}, time.time() + timeout
        while time.time() < end:
            try:
                data, addr = s.recvfrom(4096)
            except socket.timeout:
                continue
            if len(data) <= 20 or data[:20] == pkt:
                continue
            try:
                j = json.loads(data[20:].rstrip(b"\x00").rstrip(b"\x0a").rstrip(b"\x00"))
                nc = j.get("NetWork.NetCommon", {})
                ip = ip_from_hex(nc.get("HostIP")) or addr[0]
                found[ip] = {"ip": ip, "name": nc.get("HostName"), "mac": nc.get("MAC"),
                             "sn": nc.get("SN"), "port": nc.get("TCPPort", 34567)}
            except Exception:  # noqa: BLE001 – fremde Antworten ignorieren
                found.setdefault(addr[0], {"ip": addr[0]})
        return list(found.values())
    finally:
        s.close()


def hexb(v):
    try:
        return int(str(v), 16) if str(v).startswith("0x") else int(v)
    except (TypeError, ValueError):
        return 0


def tohex(n):
    return "0x%08X" % int(n)


def ip_from_hex(v):
    n = hexb(v)
    return ".".join(str((n >> (8 * i)) & 0xFF) for i in range(4)) if n else ""
