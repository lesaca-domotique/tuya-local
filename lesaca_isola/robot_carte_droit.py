# AJOUT ROCLE 01/01/2027 (Verrous) : pourquoi Tuya refuse la carte du robot (« Invalid Device ID » = code 1106, pas de droit) ?
#   1) le numero du robot garde par le module de carte est-il celui du robot d'aujourd'hui (Tuya Local) ? Sans appel Tuya.
#   2) le projet Tuya de ce module voit-il le robot ? 2 appels Tuya, une seule fois.
# Lecture seule. Ni numero, ni cle, ni laissez-passer a l'ecran : seulement oui, non, un nombre ou un code d'erreur.
import hashlib, hmac, json, os, sys, time, urllib.parse, urllib.request, uuid

FICHIER = os.environ.get("LESACA_ENTREES", "/homeassistant/.storage/core.config_entries")
try:
    E = json.load(open(FICHIER))["data"]["entries"]
except (OSError, ValueError, KeyError):
    sys.exit("ARRET : il faut le terminal ROOT")
carte = [e for e in E if e["domain"] == "tuya_vacuum_maps"]
robot = [e for e in E if e["domain"] == "tuya_local" and "lefant" in json.dumps([e["title"], e["data"].get("type"), e["options"].get("type")]).lower()]
if len(carte) != 1 or len(robot) != 1:
    sys.exit(f"ARRET : {len(carte)} entree(s) de carte et {len(robot)} entree(s) de robot, j'en attendais 1 et 1")
c = carte[0]["data"]
vrai = robot[0]["options"].get("device_id") or robot[0]["data"]["device_id"]
print("1) Le module de carte a le bon numero de robot :", "OUI" if c["device_id"] == vrai else "NON")


def appel(chemin, passe=""):
    t, n = str(int(time.time() * 1000)), uuid.uuid4().hex
    texte = c["client_id"] + passe + t + n + "GET\n" + hashlib.sha256(b"").hexdigest() + "\n\n" + chemin
    tete = {"client_id": c["client_id"], "t": t, "nonce": n, "sign_method": "HMAC-SHA256", "lang": "en",
            "sign": hmac.new(c["client_secret"].encode(), texte.encode(), "sha256").hexdigest().upper()}
    if passe:
        tete["access_token"] = passe
    try:
        with urllib.request.urlopen(urllib.request.Request(c["server"].rstrip("/") + chemin, headers=tete), timeout=20) as f:
            r = json.load(f)
    except (OSError, ValueError) as x:
        sys.exit(f"2) Tuya ne repond pas ({type(x).__name__})")
    if not r.get("success"):
        print("2) Tuya refuse la question, code", r.get("code"))
        sys.exit(0)
    return r["result"]


passe = appel("/v1.0/token?grant_type=1")["access_token"]
r = appel("/v1.0/iot-01/associated-users/devices?size=100", passe)
ids = [d.get("id") for d in r.get("devices", [])]
print(f"2) Le projet Tuya voit {len(ids)} appareil(s){' ou plus' if r.get('has_more') else ''}. Le robot en fait partie :", "OUI" if vrai in ids else "NON")
