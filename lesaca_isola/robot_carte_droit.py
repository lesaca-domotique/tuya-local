# AJOUT ROCLE 01/01/2027 (Verrous) : pourquoi Tuya refuse la carte du robot (« Invalid Device ID » = code 1106, pas de droit) ?
#   1) le numero du robot garde par le module de carte est-il celui du robot d'aujourd'hui (Tuya Local) ? Sans appel Tuya.
#   2) de quel projet Tuya ce module se sert-il : region, et 4 derniers caracteres de sa cle d'acces (Access ID).
#   3) ce projet voit-il le robot, et donne-t-il la carte ? 3 appels Tuya par region, 2 regions au plus.
# Lecture seule. Ni numero, ni cle secrete, ni laissez-passer a l'ecran.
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


REGIONS = {"openapi.tuyacn.com": "Chine", "openapi.tuyaus.com": "Amerique Ouest", "openapi-ueaz.tuyaus.com": "Amerique Est",
           "openapi.tuyaeu.com": "Europe centrale", "openapi-weaz.tuyaeu.com": "Europe Ouest", "openapi.tuyain.com": "Inde"}
EUROPE = os.environ.get("LESACA_EUROPE", "https://openapi.tuyaeu.com")


def region(serveur):
    return REGIONS.get(serveur.split("//")[-1].strip("/"), "inconnue")


def appel(serveur, chemin, passe=""):
    """Reponse de Tuya : (resultat, None) ou (None, code d'erreur)."""
    t, n = str(int(time.time() * 1000)), uuid.uuid4().hex
    texte = c["client_id"] + passe + t + n + "GET\n" + hashlib.sha256(b"").hexdigest() + "\n\n" + chemin
    tete = {"client_id": c["client_id"], "t": t, "nonce": n, "sign_method": "HMAC-SHA256", "lang": "en",
            "sign": hmac.new(c["client_secret"].encode(), texte.encode(), "sha256").hexdigest().upper()}
    if passe:
        tete["access_token"] = passe
    try:
        with urllib.request.urlopen(urllib.request.Request(serveur.rstrip("/") + chemin, headers=tete), timeout=20) as f:
            r = json.load(f)
    except (OSError, ValueError) as x:
        return None, type(x).__name__
    return (r["result"], None) if r.get("success") else (None, r.get("code"))


def essai(serveur):
    print("3) Region", region(serveur), ":")
    r, e = appel(serveur, "/v1.0/token?grant_type=1")
    if e:
        print("   entree refusee, code", e)
        return False
    passe = r["access_token"]
    r, e = appel(serveur, "/v1.0/iot-01/associated-users/devices?size=100", passe)
    if e:
        print("   appareils : refuse, code", e)
    else:
        ids = [d.get("id") for d in r.get("devices", [])]
        print(f"   appareils vus : {len(ids)} ; le robot en fait partie :", "OUI" if vrai in ids else "NON")
    r, e = appel(serveur, f"/v1.0/users/sweepers/file/{vrai}/realtime-map", passe)
    print("   carte du robot :", f"REFUSEE, code {e}" if e else f"ACCORDEE ({len(r)} morceaux)")
    return not e


print("2) Projet utilise : region", region(c["server"]), "; fin de la cle d'acces :", c["client_id"][-4:])
if not essai(c["server"]) and c["server"].rstrip("/") != EUROPE:
    essai(EUROPE)
