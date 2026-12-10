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

[![Neueste Version](https://img.shields.io/badge/Download-neueste%20Version-41BDF5?style=for-the-badge&logo=homeassistant&logoColor=white)](https://git.ramon-pfeiffer.de/ramon/ha-icsee-xmeye/releases/latest)

HACS unterstützt nur öffentliche GitHub-Repositories. Deshalb bringt die Integration ihre eigene Update-Funktion mit: Installiert wird einmalig von Hand, alle späteren Versionen kommen über **Einstellungen → Updates** in Home Assistant.

### Erstinstallation

Das Repo ist privat. Dafür in Gitea unter **Einstellungen → Anwendungen** ein Zugriffstoken mit Leserecht für Repositories (`read:repository`) erzeugen. Dasselbe Token wird später für die Updates verwendet.

Dann im **Terminal** von Home Assistant (App „Terminal & SSH“) diesen Befehl ausführen und `DEIN_TOKEN` ersetzen:

```sh
mkdir -p /config/custom_components && curl -sfL -H "Authorization: token DEIN_TOKEN" https://git.ramon-pfeiffer.de/api/v1/repos/ramon/ha-icsee-xmeye/archive/main.tar.gz | tar xz --strip-components=2 -C /config/custom_components ha-icsee-xmeye/custom_components/icsee_xmeye
```

Alternativ das Archiv über den Button oben herunterladen und den Ordner `custom_components/icsee_xmeye` nach `/config/custom_components/` kopieren.

Danach:

1. Home Assistant neu starten.
2. Einstellungen → Geräte & Dienste → Integration hinzufügen → **iCSee/XMEye**.
3. Kamera aus der Liste wählen (Suche per UDP-Broadcast) oder IP eingeben, dazu Benutzer und Passwort der Kamera.

Unter **Konfigurieren** lassen sich Livestream (Haupt-, Substream oder keiner) und Abfrageintervall einstellen. Über **Neu konfigurieren** ändert man IP oder Passwort, ohne die Kamera neu anzulegen.

### Updates

Sobald mindestens eine Kamera eingerichtet ist, gibt es das Gerät **iCSee/XMEye** mit der Entität `update.icsee_xmeye_integration`. Bei einer beliebigen Kamera unter **Konfigurieren** das Gitea-Token eintragen (ein Eintrag genügt). Ist das Repo öffentlich, kann das Feld leer bleiben. Die Entität prüft alle 6 Stunden die [Releases](https://git.ramon-pfeiffer.de/ramon/ha-icsee-xmeye/releases) in diesem Repo. Eine neue Version erscheint unter **Einstellungen → Updates** und lässt sich dort per Klick installieren, mit Versionshinweisen. Danach Home Assistant neu starten.

### Neue Version veröffentlichen

1. Version in `custom_components/icsee_xmeye/manifest.json` erhöhen.
2. Committen und pushen.
3. In Gitea unter **Releases → Neues Release** ein Release mit Tag `v<Version>` (z. B. `v1.2.0`) anlegen und die Änderungen als Beschreibung eintragen.

## Aufbau

| Datei | Inhalt |
|---|---|
| `dvrip.py` | DVRIP-Client (Anmeldung, Konfiguration lesen/schreiben, Schnappschuss, PTZ, Suche) |
| `onvif.py` | ONVIF-Neustart |
| `sections.py` | Kamera-Einstellungen lesen und schreiben |
| `coordinator.py` | Abfrage, Ausweichen zwischen Adressen, Befehle |
| `config_flow.py` | Einrichtung, Neu konfigurieren, erneute Anmeldung, Optionen |
| `update.py` | Update-Entität: neue Releases aus Gitea installieren |
| `camera.py`, `switch.py`, `number.py`, `select.py`, `button.py`, `sensor.py` | Entitäten |
