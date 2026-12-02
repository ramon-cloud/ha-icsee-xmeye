"""Einstellungen der Kamera lesen und schreiben (blockierend, nur im Executor)."""
from __future__ import annotations

import re
from typing import Any

from .dvrip import REBOOT_RETS, Cam, DVRIPError, hexb, ip_from_hex, tohex

SECTIONS = ("info", "image", "detect", "osd", "time", "light")


def read_caps(cl: Cam) -> dict[str, Any]:
    """Einmalig: Gerätedaten und Fähigkeiten."""
    si = cl.info()
    caps: dict[str, Any] = {
        "model": si.get("DeviceModel"),
        "hardware": si.get("HardWare"),
        "hardware_version": si.get("HardWareVersion"),
        "firmware": si.get("SoftWareVersion"),
        "serial": si.get("SerialNo"),
    }
    other: set[str] = set()
    try:
        ab = cl.ability() or {}
        other = {k for k, v in (ab.get("OtherFunction") or {}).items() if v}
    except DVRIPError:
        pass
    caps["ptz"] = "SupportPTZDirectionControl" in other
    caps["presets"] = "SupportSetPTZPresetAttribute" in other
    caps["white_light"] = False
    if "SupportCameraWhiteLight" in other:
        try:
            cl.get("Camera.WhiteLight")
            caps["white_light"] = True
        except DVRIPError:
            pass
    try:
        cl.get("Detect.HumanDetection")
        caps["human"] = True
    except DVRIPError:
        caps["human"] = False
    return caps


def read_section(cl: Cam, sec: str, caps: dict[str, Any]) -> dict[str, Any] | None:
    if sec == "info":
        si = cl.info()
        out: dict[str, Any] = {"uptime_min": hexb(si.get("DeviceRunTime")),
                               "firmware": si.get("SoftWareVersion"), "connected_ip": cl.host}
        try:
            nc = cl.get("NetWork.NetCommon") or {}
            out["lan_ip"] = ip_from_hex(nc.get("HostIP"))
            out["mac"] = nc.get("MAC")
        except DVRIPError:
            pass
        try:
            w = cl.get("NetWork.Wifi") or {}
            out["wifi_ip"] = ip_from_hex(w.get("HostIP")) if w.get("Enable") else ""
            out["wifi_ssid"] = w.get("SSID") if w.get("Enable") else None
        except DVRIPError:
            pass
        return out
    if sec == "image":
        vc = cl.get("AVEnc.VideoColor")[0][0]["VideoColorParam"]
        cp = cl.get("Camera.Param")[0]
        out = {k.lower(): vc.get(k) for k in ("Brightness", "Contrast", "Saturation", "Hue")}
        out.update(flip=bool(hexb(cp.get("PictureFlip"))), mirror=bool(hexb(cp.get("PictureMirror"))),
                   daynight=hexb(cp.get("DayNightColor")), blc=bool(hexb(cp.get("BLCMode"))),
                   flicker=bool(hexb(cp.get("RejectFlicker"))))
        return out
    if sec == "detect":
        md = cl.get("Detect.MotionDetect")[0]
        out = {"motion": bool(md.get("Enable")), "level": md.get("Level")}
        if caps.get("human"):
            try:
                out["human"] = bool(cl.get("Detect.HumanDetection")[0].get("Enable"))
            except DVRIPError:
                out["human"] = None
        return out
    if sec == "osd":
        w = cl.get("AVEnc.VideoWidget")[0]
        return {"title": w["ChannelTitle"]["Name"],
                "show_title": bool(w["ChannelTitleAttribute"]["EncodeBlend"]),
                "show_time": bool(w["TimeTitleAttribute"]["EncodeBlend"])}
    if sec == "time":
        n = cl.get("NetWork.NetNTP")
        return {"ntp": bool(n.get("Enable")), "server": (n.get("Server") or {}).get("Name")}
    if sec == "light":
        if not caps.get("white_light"):
            return None
        w = cl.get("Camera.WhiteLight")
        m = w.get("MoveTrigLight", {})
        return {"mode": w.get("WorkMode"), "brightness": w.get("Brightness"),
                "move_duration": m.get("Duration"), "move_level": m.get("Level")}
    raise ValueError(f"Unbekannter Bereich {sec}")


def read_all(cl: Cam, caps: dict[str, Any]) -> dict[str, Any]:
    """Alle Bereiche lesen. Der erste Aufruf (info) prüft die Verbindung und darf scheitern,
    Fehler in einzelnen späteren Bereichen werden toleriert."""
    data: dict[str, Any] = {"info": read_section(cl, "info", caps)}
    for sec in SECTIONS[1:]:
        try:
            data[sec] = read_section(cl, sec, caps)
        except (DVRIPError, KeyError, IndexError, TypeError):
            data[sec] = None
    return data


def write_section(cl: Cam, sec: str, v: dict[str, Any]) -> bool:
    """Werte schreiben. Rückgabe True, wenn die Kamera einen Neustart verlangt."""
    rets = []
    if sec == "image":
        if any(k in v for k in ("brightness", "contrast", "saturation", "hue")):
            vcl = cl.get("AVEnc.VideoColor")
            for item in vcl[0]:
                p = item["VideoColorParam"]
                for k in ("Brightness", "Contrast", "Saturation", "Hue"):
                    if k.lower() in v:
                        p[k] = max(0, min(100, int(v[k.lower()])))
            rets.append(cl.set("AVEnc.VideoColor", vcl))
        if any(k in v for k in ("flip", "mirror", "blc", "flicker", "daynight")):
            cpl = cl.get("Camera.Param")
            cp = cpl[0]
            for key, name in (("flip", "PictureFlip"), ("mirror", "PictureMirror"), ("blc", "BLCMode"),
                              ("flicker", "RejectFlicker")):
                if key in v:
                    cp[name] = tohex(1 if v[key] else 0)
            if "daynight" in v:
                cp["DayNightColor"] = tohex(int(v["daynight"]))
            rets.append(cl.set("Camera.Param", cpl))
    elif sec == "light":
        w = cl.get("Camera.WhiteLight")
        if "mode" in v:
            w["WorkMode"] = str(v["mode"])
        if "brightness" in v:
            w["Brightness"] = max(0, min(100, int(v["brightness"])))
        m = w.setdefault("MoveTrigLight", {})
        if "move_duration" in v:
            m["Duration"] = max(5, min(600, int(v["move_duration"])))
        if "move_level" in v:
            m["Level"] = max(1, min(5, int(v["move_level"])))
        rets.append(cl.set("Camera.WhiteLight", w))
    elif sec == "detect":
        if "motion" in v or "level" in v:
            mdl = cl.get("Detect.MotionDetect")
            if "motion" in v:
                mdl[0]["Enable"] = bool(v["motion"])
            if "level" in v:
                mdl[0]["Level"] = max(1, min(6, int(v["level"])))
            rets.append(cl.set("Detect.MotionDetect", mdl))
        if v.get("human") is not None:
            hdl = cl.get("Detect.HumanDetection")
            hdl[0]["Enable"] = bool(v["human"])
            rets.append(cl.set("Detect.HumanDetection", hdl))
    elif sec == "osd":
        wl = cl.get("AVEnc.VideoWidget")
        w = wl[0]
        if "title" in v:
            w["ChannelTitle"]["Name"] = str(v["title"])[:32]
        if "show_title" in v:
            w["ChannelTitleAttribute"]["EncodeBlend"] = w["ChannelTitleAttribute"]["PreviewBlend"] = bool(v["show_title"])
        if "show_time" in v:
            w["TimeTitleAttribute"]["EncodeBlend"] = w["TimeTitleAttribute"]["PreviewBlend"] = bool(v["show_time"])
        rets.append(cl.set("AVEnc.VideoWidget", wl))
    elif sec == "time":
        n = cl.get("NetWork.NetNTP")
        if "ntp" in v:
            n["Enable"] = bool(v["ntp"])
        if v.get("server") and re.match(r"^[A-Za-z0-9.-]+$", str(v["server"])):
            n.setdefault("Server", {})["Name"] = str(v["server"])[:64]
        rets.append(cl.set("NetWork.NetNTP", n))
    else:
        raise ValueError(f"Bereich {sec} nicht änderbar")
    return any(r in REBOOT_RETS for r in rets)
