# AJOUT ROCLE 01/01/2027 (Verrous) : ou est le robot ? Une lecture de la carte (2 appels Tuya, garde-fou du module :
# 5 min entre deux lectures, 10 par jour), puis position du rond bleu (robot) par rapport au rond vert (station).
#   python3 robot_position.py          -> lit la carte et donne la position
#   python3 robot_position.py cause    -> pourquoi la derniere lecture a echoue (aucun appel Tuya)
# Le robot ne recoit AUCUN ordre. Repere : 0 0 = la station ; X vers l'Entree ; Y vers la Cuisine (a verifier) ; 1 = 5 mm.
# Le laissez-passer du terminal n'est jamais affiche.
import json, os, re, struct, subprocess, sys, time, urllib.error, urllib.request, zlib

BASE = os.environ.get("LESACA_BASE", "http://supervisor/core/api/")
IMAGE = os.environ.get("LESACA_IMAGE", "/homeassistant/.storage/lesaca_carte_robot.png")
COMPTE = os.environ.get("LESACA_COMPTE", "/homeassistant/.storage/lesaca_carte_robot")
CARTE = "camera.vacuum_map_isola"
ETAT = "sensor.technique_lefant_m3_max_robot_status"
MANUEL = "input_select.robot_isola_etat_manuel"
PX = 8  # pixels de l'image par point de carte (10 unites du robot, soit 5 cm)


def api(chemin, corps=None):
    p = os.environ.get("SUPERVISOR_TOKEN")
    if not p:
        try:
            p = open("/run/s6/container_environment/SUPERVISOR_TOKEN").read().strip()
        except OSError:
            sys.exit("ARRET : il faut le terminal ROOT")
    r = urllib.request.Request(BASE + chemin, data=json.dumps(corps).encode() if corps is not None else None,
                               headers={"Authorization": "Bearer " + p, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=120) as f:
            return json.loads(f.read() or b"null")
    except urllib.error.HTTPError as x:
        sys.exit(f"ARRET : Home Assistant repond {x.code} pour {chemin}")
    except OSError as x:
        sys.exit(f"ARRET : Home Assistant ne repond pas ({x})")


def lignes(png):
    """Lignes de pixels d'un PNG 8 bits RGB ou RGBA (sans module a installer)."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit("ARRET : image de carte illisible")
    i, z = 8, b""
    while i < len(png):
        n, t = struct.unpack(">I4s", png[i:i + 8])
        d = png[i + 8:i + 8 + n]
        if t == b"IHDR":
            l, h, bits, coul, _, _, entrelace = struct.unpack(">IIBBBBB", d)
        elif t == b"IDAT":
            z += d
        i += 12 + n
    if bits != 8 or coul not in (2, 6) or entrelace:
        sys.exit(f"ARRET : image de carte d'un type inattendu ({bits}, {coul})")
    o = 3 if coul == 2 else 4
    brut, pas = zlib.decompress(z), l * o
    avant = bytearray(pas)
    for y in range(h):
        f = brut[y * (pas + 1)]
        r = bytearray(brut[y * (pas + 1) + 1:(y + 1) * (pas + 1)])
        if f == 1:
            for k in range(o, pas):
                r[k] = (r[k] + r[k - o]) & 255
        elif f == 2:
            if any(r):
                for k in range(pas):
                    r[k] = (r[k] + avant[k]) & 255
            else:
                r = bytearray(avant)
        elif f == 3:
            for k in range(pas):
                r[k] = (r[k] + (((r[k - o] if k >= o else 0) + avant[k]) >> 1)) & 255
        elif f == 4:
            for k in range(pas):
                a, c = (r[k - o], avant[k - o]) if k >= o else (0, 0)
                b = avant[k]
                e = a + b - c
                pa, pb, pc = abs(e - a), abs(e - b), abs(e - c)
                r[k] = (r[k] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        yield y, r, o
        avant = r


def ronds(png):
    """Centre du rond bleu (robot) et du rond vert (station)."""
    c = {"robot": (b"\x00\x00\xff", []), "station": (b"\x00\x80\x00", [])}
    for y, r, o in lignes(png):
        for motif, pts in c.values():
            k = r.find(motif)
            while k >= 0:
                if k % o == 0:
                    pts.append((k // o, y))
                k = r.find(motif, k + 1)
    res = {}
    for nom, (_, pts) in c.items():
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        res[nom] = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys)) if pts else None
    return res


def position(png):
    r = ronds(png)
    if not r["robot"]:
        sys.exit("ARRET : la carte ne montre pas le robot")
    if not r["station"] or min(r["station"][2:]) < 30:
        sys.exit("Le robot est tout pres de sa station (moins de 25 cm)")
    return round((r["robot"][0] - r["station"][0]) * 10 / PX), round((r["station"][1] - r["robot"][1]) * 10 / PX)


# Plan du rez-de-chaussee de Michel (cm ; 0 0 = coin entree / vestiaire ; x vers le lit clos, y vers la terrasse).
# Calage du 02/01/2027 sur la carte du robot : station en 213 151, sans retournement.
STATION = (213, 151)
PIECES = [("la SDB", 165, 195, 340, 365), ("le lit clos", 165, 0, 340, 195), ("le vestiaire", 0, 0, 56, 155),
          ("l'Entree", 0, 0, 165, 225), ("la Cuisine", 0, 225, 340, 654), ("le Salon", 0, 654, 340, 950)]


def sur_le_plan(x, y):
    px, py = STATION[0] - x / 2, STATION[1] + y / 2
    nom = next((n for n, a, b, c, d in PIECES if a <= px < c and b <= py < d), "un endroit hors du plan")
    return nom, px, py


def compte():
    """Compteur du garde-fou, lu sur le disque (Home Assistant ne le montre pas quand la lecture echoue)."""
    try:
        return json.load(open(COMPTE))["data"]
    except (OSError, ValueError, KeyError):
        return {}


def cause():
    c = compte()
    print(f"Derniere lecture essayee : {c.get('dernier') or 'aucune'} ({c.get('nombre', 0)} sur 10 ce jour-la)")
    j = subprocess.run(["ha", "core", "logs", "--lines", "3000"], capture_output=True, text=True).stdout
    j = re.sub(r"\x1b\[[0-9;]*m", "", j).splitlines()
    d = [i for i, l in enumerate(j) if re.search(r"vacuum_map|tuya_vacuum", l) and re.match(r"\d{4}-\d\d-\d\d", l)]
    if not d:
        sys.exit("Rien dans le journal sur la carte du robot.")
    bloc = [j[d[-1]]]
    for l in j[d[-1] + 1:]:
        if re.match(r"\d{4}-\d\d-\d\d", l):
            break
        bloc.append(l)
    # Jamais d'identifiant, de cle ni d'adresse signee a l'ecran
    def cacher(l):
        return re.sub(r"[A-Za-z0-9_\-]*\d[A-Za-z0-9_\-]{13,}", "***", re.sub(r"https?://\S+", "(adresse)", l))[:300]
    print(bloc[0][:19], cacher(bloc[0][19:]))
    for l in [x for x in bloc[1:] if x.strip()][-9:]:
        print(cacher(l))


def main():
    if sys.argv[1:] == ["cause"]:
        return cause()
    print("Robot :", api("states/" + ETAT)["state"], "/ mode manuel :", api("states/" + MANUEL)["state"])
    avant = api("states/" + CARTE)["attributes"].get("derniere_lecture")
    debut = time.time()
    print("Je lis la carte (30 s au plus)...", flush=True)
    api("services/homeassistant/update_entity", {"entity_id": CARTE})
    a = api("states/" + CARTE)["attributes"]
    if compte().get("dernier_ts", 0) >= debut - 2 and (not os.path.exists(IMAGE) or os.path.getmtime(IMAGE) < debut - 2):
        print("ECHEC : Tuya n'a pas donne la carte. Ne relance pas. Voici pourquoi :")
        return cause()
    if a.get("derniere_lecture") == avant:
        sys.exit(f"PAS LUE : derniere lecture {str(avant)[11:16]}, {a.get('lectures_du_jour')} sur 10 aujourd'hui. Attends 5 min.")
    if not os.path.exists(IMAGE) or os.path.getmtime(IMAGE) < debut - 2:
        sys.exit("ECHEC : Tuya n'a pas donne la carte. Ne relance pas, envoie cette copie a Verrous.")
    x, y = position(open(IMAGE, "rb").read())
    nom, px, py = sur_le_plan(x, y)
    print(f"ROBOT : dans {nom}, a {py / 100:.2f} m du mur de l'entree et {px / 100:.2f} m du mur de gauche (celui des casiers)")
    print(f"Repere : {x} {y}   (lectures : {a.get('lectures_du_jour')} sur 10 aujourd'hui)")


if __name__ == "__main__":
    main()
