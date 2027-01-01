# AJOUT ROCLE 31/12/2026 (Verrous) : LECTURE SEULE. Ce que le robot a dit a Home Assistant ces dernieres minutes.
#   python3 robot_histoire.py 45                                  -> les 45 dernieres minutes
#   python3 robot_histoire.py 2026-12-31T10:00 2026-12-31T12:00   -> entre deux heures (heure de Paris, hiver)
import datetime, json, os, sys, urllib.parse, urllib.request

BASE = os.environ.get("LESACA_BASE", "http://supervisor/core/api")
E = {"sensor.technique_lefant_m3_max_robot_status": "etat", "sensor.technique_lefant_m3_max_clean_time": "minutes",
     "sensor.technique_lefant_m3_max_cleaned_area": "m2", "text.lefant_m3_max_command": "trame",
     "select.technique_lefant_m3_max_clean_mode": "mode", "switch.technique_lefant_m3_max_mopping": "lavage",
     "select.technique_lefant_m3_max_nettoyage": "eau", "sensor.technique_lefant_m3_max_station_event_code": "code",
     "sensor.technique_lefant_m3_max_station_event_time": "heure ev", "sensor.technique_lefant_m3_max_clean_water_alert": "case eau",
     "sensor.technique_lefant_m3_max_station_raw": "station", "binary_sensor.technique_lefant_m3_max_probleme": "probleme", "cover.rideau_sous_lit_clos": "rideau"}
p = os.environ.get("SUPERVISOR_TOKEN")
if not p:
    try:
        p = open("/run/s6/container_environment/SUPERVISOR_TOKEN").read().strip()
    except OSError:
        sys.exit("ARRET : il faut le terminal ROOT")
PARIS, fin = datetime.timezone(datetime.timedelta(hours=1)), ""
if len(sys.argv) > 2:
    d, a = (datetime.datetime.fromisoformat(x).replace(tzinfo=PARIS).astimezone(datetime.timezone.utc) for x in sys.argv[1:3])
    fin = "&end_time=" + urllib.parse.quote(a.isoformat(timespec="seconds"))
else:
    d = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=int(sys.argv[1]))
u = f"{BASE}/history/period/{urllib.parse.quote(d.isoformat(timespec='seconds'))}?no_attributes&minimal_response&filter_entity_id={','.join(E)}{fin}"
with urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": "Bearer " + p}), timeout=60) as f:
    h = json.loads(f.read())
L = []
for serie in h:
    n = E.get(serie[0].get("entity_id"), "?")
    for i, x in enumerate(serie):
        t = datetime.datetime.fromisoformat((x.get("last_changed") or x["last_updated"]).replace("Z", "+00:00"))
        L.append((t, n, x["state"], i == 0))
L.sort(key=lambda x: x[0])
for t, n, v, premier in L:
    if n == "heure ev" and v.isdigit():
        v = f"{int(v) >> 8:02d}:{int(v) & 255:02d} UTC"
    print(t.astimezone(PARIS).strftime("%H:%M:%S"), f"{n:8}", v[:90], "(au depart)" if premier else "")
print(len(L), "lignes")
