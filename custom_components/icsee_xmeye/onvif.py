"""Minimaler ONVIF-Client (nur Standardbibliothek) für den Kamera-Neustart."""
from __future__ import annotations

import base64
import hashlib
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

NS = ('xmlns:s="http://www.w3.org/2003/05/soap-envelope" '
      'xmlns:tds="http://www.onvif.org/ver10/device/wsdl"')


class OnvifError(Exception):
    """ONVIF-Fehler."""


def _security(user, password):
    nonce = os.urandom(16)
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    digest = base64.b64encode(hashlib.sha1(nonce + created.encode() + password.encode()).digest()).decode()
    return (
        '<s:Header><Security s:mustUnderstand="1" '
        'xmlns="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">'
        f'<UsernameToken><Username>{user}</Username>'
        '<Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">'
        f'{digest}</Password>'
        '<Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-soap-message-security-1.0#Base64Binary">'
        f'{base64.b64encode(nonce).decode()}</Nonce>'
        f'<Created xmlns="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">{created}</Created>'
        '</UsernameToken></Security></s:Header>')


def call(host, user, password, body, port=8899, timeout=8):
    env = (f'<?xml version="1.0" encoding="UTF-8"?><s:Envelope {NS}>{_security(user, password)}'
           f'<s:Body>{body}</s:Body></s:Envelope>')
    req = urllib.request.Request(f"http://{host}:{port}/onvif/device_service", data=env.encode(),
                                 headers={"Content-Type": "application/soap+xml; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        m = re.search(r"<[^>]*Text[^>]*>([^<]+)<", txt)
        raise OnvifError(f"ONVIF HTTP {e.code}: {m.group(1) if m else 'Fehler'}") from e
    except OSError as e:
        raise OnvifError(f"ONVIF nicht erreichbar: {e}") from e


def reboot(host, user, password, port=8899):
    txt = call(host, user, password, "<tds:SystemReboot/>", port)
    m = re.search(r"<[^>]*Message[^>]*>([^<]*)<", txt)
    return m.group(1) if m else "OK"
