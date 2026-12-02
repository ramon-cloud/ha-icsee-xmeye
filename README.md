# iCSee/XMEye – Home-Assistant-Integration

Erstellt von **Ramon Pfeiffer**.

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

1. Den Ordner `custom_components/icsee_xmeye` nach `/config/custom_components/` kopieren.
2. Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → **iCSee/XMEye**.
4. Kamera aus der Liste wählen (Suche per UDP-Broadcast) oder IP eingeben, dazu Benutzer und Passwort der Kamera.

Unter **Konfigurieren** lassen sich Livestream (Haupt-, Substream oder keiner) und Abfrageintervall einstellen. Über **Neu konfigurieren** ändert man IP oder Passwort, ohne die Kamera neu anzulegen.

## Aufbau

| Datei | Inhalt |
|---|---|
| `dvrip.py` | DVRIP-Client (Anmeldung, Konfiguration lesen/schreiben, Schnappschuss, PTZ, Suche) |
| `onvif.py` | ONVIF-Neustart |
| `sections.py` | Kamera-Einstellungen lesen und schreiben |
| `coordinator.py` | Abfrage, Ausweichen zwischen Adressen, Befehle |
| `config_flow.py` | Einrichtung, Neu konfigurieren, erneute Anmeldung, Optionen |
| `camera.py`, `switch.py`, `number.py`, `select.py`, `button.py`, `sensor.py` | Entitäten |
