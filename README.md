# iCSee/XMEye – Home-Assistant-Integration

Erstellt von **Ramon Pfeiffer**.

[![Integration in Home Assistant einrichten](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=icsee_xmeye)

Eigene Home-Assistant-Integration für Kameras mit Xiongmai-Chipsatz, die über die Apps **iCSee** oder **XMEye** eingerichtet werden. Sie spricht direkt per DVRIP (Port 34567) mit der Kamera, ohne Cloud, Frigate oder Zusatzpakete. Es wird nur die Python-Standardbibliothek verwendet.

Getestet mit den Modellen X6C-WEQ, X6S-WEQ-H und X6E-WEQ.

## Funktionen

Pro Kamera entsteht ein Gerät mit:

| Bereich | Entitäten |
|---|---|
| Kamera | Standbild per DVRIP, Livestream per RTSP (Haupt- oder Substream wählbar) |
| Schalter | Bewegungserkennung, Personenerkennung, Bild spiegeln, Bild drehen, Gegenlichtausgleich, Flimmerschutz, Titel einblenden, Uhrzeit einblenden, Zeit per NTP |
| Zahlen | Helligkeit, Kontrast, Sättigung, Farbton, Empfindlichkeit Bewegung, Weißlicht-Helligkeit, Weißlicht-Leuchtdauer |
| Auswahl | Tag/Nacht-Modus, Weißlicht-Modus (aus, automatisch, bei Bewegung, nach Zeitplan, immer an) |
| Tasten | Neustart (ONVIF, Rückfall DVRIP), Uhrzeit synchronisieren, Schwenken hoch/runter/links/rechts |
| Diagnose | Laufzeit, verbundene IP, LAN-IP, WLAN-IP, WLAN-Netz, Firmware |

Entitäten erscheinen nur, wenn die Kamera die Funktion unterstützt (PTZ, Weißlicht, Personenerkennung).

### Aktionen

- `icsee_xmeye.ptz`: Kamera für eine Dauer bewegen oder zoomen (`command`, `duration`, `speed`)
- `icsee_xmeye.goto_preset`: gespeicherte Position anfahren (`preset`)
- `icsee_xmeye.set_preset`: aktuelle Ausrichtung als Position speichern (`preset`)

```yaml
action: icsee_xmeye.ptz
target:
  entity_id: camera.frontcam
data:
  command: DirectionLeft
  duration: 1
```

### LAN/WLAN-Ausweichen

Viele dieser Kameras haben einen LAN- und einen WLAN-Anschluss mit eigener IP. Die Integration liest beide Adressen aus der Kamera aus und wechselt automatisch, wenn die eingetragene Adresse nicht antwortet.

## Installation

[![Neueste Version](https://img.shields.io/badge/Download-neueste%20Version-41BDF5?style=for-the-badge&logo=homeassistant&logoColor=white)](https://gitlab.ramon-pfeiffer.de/ramon/ha-icsee-xmeye/-/releases)

**Warum nicht über das Marketplace (früher HACS)?** Das Marketplace nimmt ausschließlich GitHub-Repositories an. Ein Eintrag mit `https://gitlab.ramon-pfeiffer.de/ramon/ha-icsee-xmeye` wird mit „Could not read a GitHub repository“ abgelehnt. Deshalb bringt die Integration ihre eigene Update-Funktion mit: einmalig von Hand installieren, danach kommen alle Versionen über **Einstellungen → Updates** – mit demselben Komfort wie im Marketplace.

### Erstinstallation

Das Repo ist öffentlich, ein Token ist nicht nötig. Im **Terminal** von Home Assistant (App „Terminal & SSH“):

```sh
mkdir -p /config/custom_components && curl -sfL https://gitlab.ramon-pfeiffer.de/ramon/ha-icsee-xmeye/-/archive/main/ha-icsee-xmeye-main.tar.gz | tar xz --strip-components=2 -C /config/custom_components
```

Alternativ das Archiv über den Button oben herunterladen und den Ordner `custom_components/icsee_xmeye` nach `/config/custom_components/` kopieren.

Danach:

1. Home Assistant neu starten.
2. Einstellungen → Geräte & Dienste → Integration hinzufügen → **iCSee/XMEye**.
3. Kamera aus der Liste wählen (Suche per UDP-Broadcast) oder IP eingeben, dazu Benutzer und Passwort der Kamera.

Unter **Konfigurieren** lassen sich Livestream (Haupt-, Substream oder keiner) und Abfrageintervall einstellen. Über **Neu konfigurieren** ändert man IP oder Passwort, ohne die Kamera neu anzulegen.

### Updates

Sobald mindestens eine Kamera eingerichtet ist, gibt es das Gerät **iCSee/XMEye** mit der Update-Entität **„iCSee/XMEye Integration“** (die Entitäts-ID hängt am Namen des ersten Kameraeintrags, deshalb hier keine feste ID). Sie prüft alle 6 Stunden die [Releases](https://gitlab.ramon-pfeiffer.de/ramon/ha-icsee-xmeye/-/releases) in diesem Repo. Eine neue Version erscheint unter **Einstellungen → Updates** und wird dort per Klick installiert, mit Versionshinweisen; danach Home Assistant neu starten.

Ein Token ist nur nötig, wenn das Repo auf privat gestellt wird: dann bei einer beliebigen Kamera unter **Konfigurieren** ein GitLab-Zugriffstoken mit dem Recht `read_api` eintragen (ein Eintrag gilt für alle Kameras). Die externe Adresse `https://gitlab.ramon-pfeiffer.de` muss dafür gültiges TLS haben.

### Neue Version veröffentlichen

1. Version in `custom_components/icsee_xmeye/manifest.json` erhöhen.
2. Committen und pushen.
3. In GitLab unter **Deploy → Releases → Neues Release** den Tag `v<Version>` (z. B. `v1.2.0`) anlegen und die Änderungen als Beschreibung eintragen.

## Aufbau

| Datei | Inhalt |
|---|---|
| `dvrip.py` | DVRIP-Client (Anmeldung, Konfiguration lesen/schreiben, Schnappschuss, PTZ, Suche) |
| `onvif.py` | ONVIF-Neustart |
| `sections.py` | Kamera-Einstellungen lesen und schreiben |
| `coordinator.py` | Abfrage, Ausweichen zwischen Adressen, Befehle |
| `config_flow.py` | Einrichtung, Neu konfigurieren, erneute Anmeldung, Optionen |
| `update.py` | Update-Entität: neue Releases aus GitLab installieren |
| `camera.py`, `switch.py`, `number.py`, `select.py`, `button.py`, `sensor.py` | Entitäten |
