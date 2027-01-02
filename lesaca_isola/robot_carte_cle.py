# AJOUT ROCLE 02/01/2027 (Verrous) : donne au module de carte d'Isola la cle du projet Tuya relie a Smart Life.
#   python3 robot_carte_cle.py
# Demande l'Access ID puis l'Access Secret (rien ne s'affiche quand on colle), essaie la carte chez Tuya (2 appels),
# et SEULEMENT si elle est accordee remplace l'entree du module dans Home Assistant (2 appels de plus).
# Les cles vont de la page Tuya a Home Assistant : ni a l'ecran, ni dans un fichier a nous, ni sur GitHub.
import getpass, hashlib, hmac, json, os, sys, time, urllib.error, urllib.request, uuid

FICHIER = os.environ.get("LESACA_ENTREES", "/homeassistant/.storage/core.config_entries")
BASE = os.environ.get("LESACA_BASE", "http://supervisor/core/api/")
EUROPE = os.environ.get("LESACA_EUROPE", "https://openapi.tuyaeu.com")
MODULE = "tuya_vacuum_maps"


def ha(methode, chemin, corps=None):
    p = os.environ.get("SUPERVISOR_TOKEN")
    if not p:
        try:
            p = open("/run/s6/container_environment/SUPERVISOR_TOKEN").read().strip()
        except OSError:
            sys.exit("ARRET : il faut le terminal ROOT")
    r = urllib.request.Request(BASE + chemin, method=methode, data=json.dumps(corps).encode() if corps is not None else None,
                               headers={"Authorization": "Bearer " + p, "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=90) as f:
        return json.loads(f.read() or b"null")


def tuya(cle, secret, chemin, passe=""):
    t, n = str(int(time.time() * 1000)), uuid.uuid4().hex
    texte = cle + passe + t + n + "GET\n" + hashlib.sha256(b"").hexdigest() + "\n\n" + chemin
    tete = {"client_id": cle, "t": t, "nonce": n, "sign_method": "HMAC-SHA256", "lang": "en",
            "sign": hmac.new(secret.encode(), texte.encode(), "sha256").hexdigest().upper()}
    if passe:
        tete["access_token"] = passe
    try:
        with urllib.request.urlopen(urllib.request.Request(EUROPE + chemin, headers=tete), timeout=20) as f:
            r = json.load(f)
    except (OSError, ValueError) as x:
        sys.exit(f"ARRET : Tuya ne repond pas ({type(x).__name__}). Rien n'est change.")
    return (r["result"], None) if r.get("success") else (None, r.get("code"))


def demander(nom, taille):
    for _ in range(3):
        v = "".join(getpass.getpass(f"Colle l'{nom}, puis Entree (rien ne s'affiche) : ").split())
        if len(v) == taille and v.isalnum():
            print(f"   recu, {taille} caracteres")
            return v
        print(f"   pas bon : {len(v)} caracteres recus, il en faut {taille}. Recommence.")
    sys.exit("ARRET : rien n'est change.")


def main():
    try:
        entrees = json.load(open(FICHIER))["data"]["entries"]
    except (OSError, ValueError, KeyError):
        sys.exit("ARRET : il faut le terminal ROOT d'Isola")
    robot = [e for e in entrees if e["domain"] == "tuya_local" and "lefant" in json.dumps([e["title"], e["data"].get("type"), e["options"].get("type")]).lower()]
    if len(robot) != 1:
        sys.exit("ARRET : robot introuvable, rien n'est change")
    numero = robot[0]["options"].get("device_id") or robot[0]["data"]["device_id"]

    cle, secret = demander("Access ID", 20), demander("Access Secret", 32)
    print("Cle d'acces recue, fin :", cle[-4:])
    r, e = tuya(cle, secret, "/v1.0/token?grant_type=1")
    if e:
        sys.exit(f"REFUSE : Tuya ne reconnait pas ces deux cles, code {e}. Rien n'est change.")
    r, e = tuya(cle, secret, f"/v1.0/users/sweepers/file/{numero}/realtime-map", r["access_token"])
    if e:
        sys.exit(f"REFUSE : cles bonnes, mais carte refusee, code {e}. Rien n'est change.")
    print(f"Carte ACCORDEE par Tuya ({len(r)} morceaux). J'installe la cle dans Home Assistant...")

    try:
        actuelles = [x for x in ha("GET", "config/config_entries/entry") if x["domain"] == MODULE]
        nom = actuelles[0]["title"] if actuelles else "vacuum_map_isola"
        for x in actuelles:
            ha("DELETE", "config/config_entries/entry/" + x["entry_id"])
        f = ha("POST", "config/config_entries/flow", {"handler": MODULE, "show_advanced_options": False})
        for essai in range(3):
            time.sleep(3 * essai)
            f = ha("POST", "config/config_entries/flow/" + f["flow_id"],
                   {"name": nom, "server": EUROPE, "client_id": cle, "client_secret": secret, "device_id": numero})
            if f["type"] != "form":
                break
    except urllib.error.HTTPError as x:
        sys.exit(f"ECHEC : Home Assistant repond {x.code}. Envoie cette copie a Verrous.")
    except OSError as x:
        sys.exit(f"ECHEC : Home Assistant ne repond pas ({type(x).__name__}). Envoie cette copie a Verrous.")
    if f["type"] != "create_entry":
        sys.exit(f"ECHEC : Home Assistant refuse la cle ({', '.join((f.get('errors') or {}).values()) or f['type']}). Envoie cette copie a Verrous.")
    time.sleep(3)
    try:
        ha("GET", "states/camera.vacuum_map_isola")
        print("FAIT : la carte du robot est rebranchee.")
    except OSError:
        print("FAIT, mais la carte a pris un autre nom. Envoie cette copie a Verrous.")


if __name__ == "__main__":
    main()
