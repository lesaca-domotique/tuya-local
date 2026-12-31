# AJOUT ROCLE 31/12/2026 (Verrous) : LECTURE SEULE. Ce que le robot a dit a Home Assistant ces dernieres minutes.
#   python3 robot_histoire.py 45
import datetime, json, os, sys, urllib.parse, urllib.request

BASE = os.environ.get("LESACA_BASE", "http://supervisor/core/api")
E = {"sensor.technique_lefant_m3_max_robot_status": "etat", "sensor.technique_lefant_m3_max_clean_time": "minutes",
     "sensor.technique_lefant_m3_max_cleaned_area": "m2", "text.lefant_m3_max_command": "trame",
     "select.technique_lefant_m3_max_clean_mode": "mode", "switch.technique_lefant_m3_max_mopping": "lavage",
     "select.technique_lefant_m3_max_nettoyage": "eau", "cover.rideau_sous_lit_clos": "rideau"}
p = os.environ.get("SUPERVISOR_TOKEN")
if not p:
    try:
        p = open("/run/s6/container_environment/SUPERVISOR_TOKEN").read().strip()
    except OSError:
        sys.exit("ARRET : il faut le terminal ROOT")
d = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=int(sys.argv[1]))
u = f"{BASE}/history/period/{urllib.parse.quote(d.isoformat(timespec='seconds'))}?no_attributes&minimal_response&filter_entity_id={','.join(E)}"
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
    print(t.astimezone(datetime.timezone(datetime.timedelta(hours=1))).strftime("%H:%M:%S"), f"{n:8}", v[:90], "(au depart)" if premier else "")
print(len(L), "lignes")
