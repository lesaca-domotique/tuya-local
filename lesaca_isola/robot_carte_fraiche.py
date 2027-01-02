# AJOUT ROCLE 02/01/2027 (Verrous) : essai unique. En mode manuel, la carte de Tuya reste en retard : on demande au robot
# de l'envoyer (propriete « request » = get_both, DP16 : une demande de carte, pas un mouvement), puis on compare.
#   python3 robot_carte_fraiche.py
# 5 a 7 appels Tuya, une seule fois. Cles lues dans Home Assistant, jamais affichees.
import hashlib, hmac, json, os, sys, time, urllib.request, uuid

FICHIER = os.environ.get("LESACA_ENTREES", "/homeassistant/.storage/core.config_entries")
ATTENTE = float(os.environ.get("LESACA_ATTENTE", "10"))
STATION = (213, 151)  # cm sur le plan de Michel (calage du 02/01/2027)
try:
    C = [e for e in json.load(open(FICHIER))["data"]["entries"] if e["domain"] == "tuya_vacuum_maps"][0]["data"]
except (OSError, ValueError, KeyError, IndexError):
    sys.exit("ARRET : il faut le terminal ROOT d'Isola")
appels = 0


def tuya(chemin, passe="", corps=None):
    global appels
    appels += 1
    t, n = str(int(time.time() * 1000)), uuid.uuid4().hex
    donnees = json.dumps(corps, separators=(",", ":")).encode() if corps is not None else b""
    methode = "GET" if corps is None else "POST"
    texte = C["client_id"] + passe + t + n + methode + "\n" + hashlib.sha256(donnees).hexdigest() + "\n\n" + chemin
    tete = {"client_id": C["client_id"], "t": t, "nonce": n, "sign_method": "HMAC-SHA256", "lang": "en", "Content-Type": "application/json",
            "sign": hmac.new(C["client_secret"].encode(), texte.encode(), "sha256").hexdigest().upper()}
    if passe:
        tete["access_token"] = passe
    try:
        with urllib.request.urlopen(urllib.request.Request(C["server"].rstrip("/") + chemin, data=donnees or None, headers=tete, method=methode), timeout=20) as f:
            r = json.load(f)
    except (OSError, ValueError) as x:
        return None, type(x).__name__
    return (r.get("result"), None) if r.get("success") else (None, r.get("code"))


def lz4(s):
    """Decompression d'un bloc LZ4."""
    d, i = bytearray(), 0

    def longueur(n):
        nonlocal i
        if n == 15:
            while True:
                b = s[i]
                i += 1
                n += b
                if b != 255:
                    break
        return n
    while i < len(s):
        j = s[i]
        i += 1
        n = longueur(j >> 4)
        d += s[i:i + n]
        i += n
        if i + 1 >= len(s):
            break
        o = s[i] | s[i + 1] << 8
        i += 2
        for _ in range(longueur(j & 15) + 4):
            d.append(d[-o])
    return bytes(d)


def trajet(b):
    """Points du trajet, dans le repere des ordres (0 0 = station, 1 = 5 mm)."""
    if b[0] == 12:
        c = b[8:]
    else:
        nb, comprime = int.from_bytes(b[5:9], "big"), int.from_bytes(b[11:13], "big")
        c = lz4(b[13:]) if comprime else b[13:]
        c = c[:nb * 4] if nb else c
    return [(int.from_bytes(c[k:k + 2], "big", signed=True), int.from_bytes(c[k + 2:k + 4], "big", signed=True)) for k in range(0, len(c) - 3, 4)]


def lire(passe):
    r, e = tuya(f"/v1.0/users/sweepers/file/{C['device_id']}/realtime-map", passe)
    if e:
        sys.exit(f"ARRET : carte refusee, code {e}")
    for m in r:
        if m.get("map_type") == 1:
            with urllib.request.urlopen(m["map_url"], timeout=20) as f:
                b = f.read()
                date = f.headers.get("Last-Modified")
            return trajet(b), b[0], date
    sys.exit("ARRET : pas de trajet dans la reponse")


def dire(nom, t):
    pts, version, date = t
    if not pts:
        return print(f"{nom} : trajet vide")
    x, y = pts[-1]
    print(f"{nom} : {len(pts)} points, robot a {(STATION[1] + y / 2) / 100:.2f} m du mur de l'entree et {(STATION[0] - x / 2) / 100:.2f} m du mur de gauche")
    print(f"        repere {x} {y}, format {version}, fichier du {date or 'inconnu'}")


r, e = tuya("/v1.0/token?grant_type=1")
if e:
    sys.exit(f"ARRET : entree refusee par Tuya, code {e}")
passe = r["access_token"]
avant = lire(passe)
dire("AVANT", avant)
d = C["device_id"]
r, e = tuya(f"/v2.0/cloud/thing/{d}/shadow/properties/issue", passe, {"properties": json.dumps({"request": "get_both"})})
if e:
    print("Demande par la 1re voie refusee, code", e)
    r, e = tuya(f"/v1.0/iot-03/devices/{d}/commands", passe, {"commands": [{"code": "request", "value": "get_both"}]})
if e:
    sys.exit(f"ECHEC : Tuya refuse la demande de carte, code {e}")
print("Demande de carte envoyee au robot. J'attends...", flush=True)
for k in range(2):
    time.sleep(ATTENTE)
    apres = lire(passe)
    if apres[0] != avant[0]:
        break
dire("APRES", apres)
print("RESULTAT :", "la carte a BOUGE" if apres[0] != avant[0] else "la carte n'a PAS bouge", f"({appels} appels Tuya)")
