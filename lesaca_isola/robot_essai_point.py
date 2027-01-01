# AJOUT ROCLE 31/12/2026 (Verrous) : essais « aller a un point » du robot, depuis le terminal ROOT d'Isola.
#   python3 robot_essai_point.py preparer        -> active l'entite « Command » (DP15). Le robot ne bouge pas.
#   python3 robot_essai_point.py point X Y       -> ouvre le rideau du lit clos, envoie UN ordre 0x16 (X, Y : 1 = 5 mm)
#                                                   et suit le robot jusqu'a son retour (8 min au plus).
#   python3 robot_essai_point.py zone X1 Y1 X2 Y2 -> pareil, avec UN rectangle a nettoyer (ordre 0x28, une fois).
# Repere (essais du 31/12 et du 01/01) : 0 0 = la station ; X vers l'Entree ; Y vers la Cuisine.
# Ordre local : aucun credit Tuya. Le laissez-passer du terminal n'est jamais affiche.
import base64, json, os, socket, struct, sys, time, urllib.error, urllib.request

HOTE = os.environ.get("LESACA_HOTE", "supervisor")
PORT = int(os.environ.get("LESACA_PORT", "80"))
CORE = os.environ.get("LESACA_CORE", "/core")
WS = os.environ.get("LESACA_WS", "/core/websocket")
CMD = "text.lefant_m3_max_command"
ETAT = "sensor.technique_lefant_m3_max_robot_status"
ROBOT = "vacuum.lefant_m3_max"
RIDEAU = "cover.rideau_sous_lit_clos"
SUIVI = int(os.environ.get("LESACA_SUIVI", "480"))


def passe():
    p = os.environ.get("SUPERVISOR_TOKEN")
    if not p:
        try:
            p = open("/run/s6/container_environment/SUPERVISOR_TOKEN").read().strip()
        except OSError:
            sys.exit("ARRET : il faut le terminal ROOT")
    return p


def api(chemin, corps=None):
    r = urllib.request.Request(f"http://{HOTE}:{PORT}{CORE}/api/{chemin}", data=json.dumps(corps).encode() if corps is not None else None,
                               headers={"Authorization": "Bearer " + passe(), "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as f:
        return json.loads(f.read() or b"null")


def etat(e):
    try:
        return api("states/" + e)["state"]
    except urllib.error.HTTPError as x:
        return "absente" if x.code == 404 else f"erreur {x.code}"


class Ligne:
    """Petit client WebSocket (sans module a installer)."""

    def __init__(self):
        self.s = socket.create_connection((HOTE, PORT), 20)
        cle = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {WS} HTTP/1.1\r\nHost: {HOTE}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {cle}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        t = b""
        while b"\r\n\r\n" not in t:
            c = self.s.recv(1)
            if not c:
                sys.exit("ARRET : Home Assistant n'a pas repondu")
            t += c
        if b" 101 " not in t.split(b"\r\n")[0]:
            sys.exit("ARRET : " + t.split(b"\r\n")[0].decode())

    def lire(self):
        def n(k):
            b = b""
            while len(b) < k:
                c = self.s.recv(k - len(b))
                if not c:
                    sys.exit("ARRET : liaison coupee")
                b += c
            return b
        msg = b""
        while True:
            a, l = n(2)
            l &= 127
            if l == 126:
                l = struct.unpack(">H", n(2))[0]
            elif l == 127:
                l = struct.unpack(">Q", n(8))[0]
            d = n(l)
            if a & 15 in (0, 1, 2):
                msg += d
                if a & 128:
                    return json.loads(msg)

    def dire(self, o):
        d = json.dumps(o).encode()
        m = os.urandom(4)
        t = bytes([129]) + (bytes([128 | len(d)]) if len(d) < 126 else bytes([254]) + struct.pack(">H", len(d)))
        self.s.sendall(t + m + bytes(c ^ m[i % 4] for i, c in enumerate(d)))


def preparer():
    w = Ligne()
    w.lire()
    w.dire({"type": "auth", "access_token": passe()})
    if w.lire().get("type") != "auth_ok":
        sys.exit("ARRET : refuse, il faut le terminal ROOT")
    w.dire({"id": 1, "type": "config/entity_registry/update", "entity_id": CMD, "disabled_by": None})
    r = w.lire()
    if not r.get("success"):
        sys.exit("ARRET : " + str(r.get("error", {}).get("message")))
    print("Entite activee. Attente (Home Assistant recharge le robot, 1 minute au plus)...")
    for _ in range(18):
        time.sleep(5)
        if etat(CMD) != "absente":
            break
    print("Ordre direct :", "PRET" if etat(CMD) != "absente" else "pas encore la, relance la commande")
    print("Robot :", etat(ROBOT), "/", etat(ETAT))


def trame(code, donnees):
    c = bytes([code]) + donnees
    return base64.b64encode(b"\xaa" + struct.pack(">H", len(c)) + c + bytes([sum(c) & 255])).decode()


def point(x, y):
    ordre(trame(0x16, struct.pack(">hh", x, y)), f"le point {x} {y}")


def zone(x1, y1, x2, y2):
    x1, x2, y1, y2 = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
    # 1, nombre de zones, 4 coins dans le sens des aiguilles d'une montre (sinon le robot abandonne)
    d = bytes([1, 1, 4]) + struct.pack(">8h", x1, y2, x2, y2, x2, y1, x1, y1)
    ordre(trame(0x28, d), f"le rectangle {x1} {y1} a {x2} {y2}")


def ordre(valeur, nom):
    if etat(CMD) == "absente":
        sys.exit("ARRET : lance d'abord la preparation")
    avant = etat(ETAT)
    if avant in ("absente", "unavailable", "unknown"):
        sys.exit("ARRET : robot injoignable (" + avant + ")")
    # Rideau ferme : Home Assistant lancerait un nettoyage complet en voyant le robot sortir. On l'ouvre d'abord.
    if etat(RIDEAU) != "open":
        print("J'ouvre le rideau du lit clos...")
        api("services/cover/open_cover", {"entity_id": RIDEAU})
        for _ in range(60):
            time.sleep(1)
            if etat(RIDEAU) == "open":
                break
        else:
            sys.exit("ARRET : le rideau ne s'est pas ouvert, rien envoye au robot")
        time.sleep(3)
    print(f"Avant : {avant}. J'envoie {nom}")
    api("services/text/set_value", {"entity_id": CMD, "value": valeur})
    d, vu, parti = time.time(), avant, False
    while time.time() - d < SUIVI:
        e = etat(ETAT)
        if e != vu:
            print(f"{time.time() - d:4.0f} s : {e}", flush=True)
            vu = e
        parti = parti or e in ("relocating", "smart", "goto_pos", "part_clean", "zone_clean")
        if parti and e in ("goto_charge", "drying", "sleep", "charge_done"):
            break
        time.sleep(1)
    print("Fin du suivi :", vu, "" if vu != avant else "(aucun changement)")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["preparer"]:
        preparer()
    elif a[:1] == ["point"] and len(a) == 3:
        point(int(a[1]), int(a[2]))
    elif a[:1] == ["zone"] and len(a) == 5:
        zone(*map(int, a[1:]))
    else:
        sys.exit("preparer | point X Y | zone X1 Y1 X2 Y2")
