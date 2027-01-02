# AJOUT ROCLE 02/01/2027 (Verrous) : le trajet du robot dans les attributs de camera.vacuum_map_isola, pour la carte de
# LeSaCa. A passer APRES poser_garde_fou_carte.py, sur le meme fichier (camera.py du module Tuya Vacuum Maps).
# Pendant un nettoyage seulement : une lecture toutes les 15 s, 1 appel Tuya (le laissez-passer est garde 90 min).
# Garde-fou : rien a la station, en pause ou aux fleches ; 100 lectures par nettoyage (25 min dehors) ; 15 000 appels par
# mois ; 3 echecs de suite = on arrete jusqu'au nettoyage suivant.
import sys

TRAJET = '''    # AJOUT ROCLE 02/01/2027 (Verrous) : trajet du robot, lu toutes les 15 s pendant un nettoyage seulement
    _LESACA_STATUT = "sensor.technique_lefant_m3_max_robot_status"
    _LESACA_MANUEL = "input_select.robot_isola_etat_manuel"
    _LESACA_NETTOIE = ("smart", "zone_clean", "part_clean", "cleaning")
    _LESACA_ROULE = _LESACA_NETTOIE + ("goto_wash", "goto_charge")
    _LESACA_FINI = ("drying", "charge_done", "standby", "sleep")
    _LESACA_TOP_S = 15
    _LESACA_LECTURES = 100
    _LESACA_APPELS_MOIS = 15000
    _LESACA_JAUNE_S = 60
    _unrecorded_attributes = frozenset({"robot", "trajet_recent", "passages", "passages_locaux"})

    def _lesaca_trajet(self) -> dict:
        t = getattr(self, "_lesaca_t", None)
        if t is None:
            t = self._lesaca_t = {"robot": None, "passages": [], "locaux": [], "jaune": [], "vu": [], "fini": True,
                                  "lectures": 0, "echecs": 0, "compte_avant": False}
        return t

    def _lesaca_demarrer_trajet(self) -> None:
        from homeassistant.helpers.event import async_track_time_interval

        garde = (self._lesaca_compte or {}).get("trajet") or {}
        t = self._lesaca_trajet()
        for cle in ("robot", "passages", "locaux"):
            if garde.get(cle):
                t[cle] = garde[cle]
        self.async_on_remove(async_track_time_interval(self.hass, self._lesaca_top, timedelta(seconds=self._LESACA_TOP_S)))

    @staticmethod
    def _lesaca_points(b: bytes) -> list:
        """Points du trajet, dans le repere des ordres du robot (0 0 = station, 1 = 5 mm)."""
        from tuya_vacuum.lz4 import uncompress

        if b[0] == 12:
            c = b[8:]
        else:
            nb = int.from_bytes(b[5:9], "big")
            c = bytes(uncompress(b[13:])) if int.from_bytes(b[11:13], "big") else b[13:]
            c = c[: nb * 4] if nb else c
        n = lambda k: int.from_bytes(c[k : k + 2], "big", signed=True)  # noqa: E731
        return [[n(k), n(k + 2)] for k in range(0, len(c) - 3, 4)]

    def _lesaca_lire_trajet(self) -> list:
        """Une lecture : 1 appel Tuya, 2 quand le laissez-passer est a refaire. Hors de la boucle de Home Assistant."""
        import time

        from tuya_vacuum.tuya import TuyaCloudAPI

        c = self._lesaca_compte
        jeton = getattr(self, "_lesaca_jeton", None)
        if not jeton or time.time() - jeton["ts"] > 5400:
            api = TuyaCloudAPI(self._origin, self._client_id, self._client_secret)
            api.client.timeout = 10
            c["appels_mois"] = c.get("appels_mois", 0) + 1
            passe = api.request("GET", "/v1.0/token?grant_type=1", fetch_token=False)["result"]["access_token"]
            jeton = self._lesaca_jeton = {"ts": time.time(), "api": api, "passe": passe}
        api, chemin = jeton["api"], f"/v1.0/users/sweepers/file/{self._device_id}/realtime-map"
        t, n = api.get_timestamp(), api.get_nonce()
        signe = api.create_signature("GET", chemin, t, n, jeton["passe"])
        c["appels_mois"] = c.get("appels_mois", 0) + 1
        r = api.client.request("GET", f"{api.origin}{chemin}", headers={
            "client_id": self._client_id, "sign": signe, "sign_method": "HMAC-SHA256", "t": t, "nonce": n, "lang": "en",
            "access_token": jeton["passe"]}).json()
        if not r.get("success"):
            raise RuntimeError(f"code {r.get('code')}")
        for m in r["result"]:
            if m.get("map_type") == 1:
                return self._lesaca_points(api.client.request("GET", m["map_url"]).content)
        raise RuntimeError("pas de trajet dans la reponse")

    @staticmethod
    def _lesaca_coller(segments: list, points: list) -> None:
        """Ajoute des points a la suite du dernier passage ; un point par 5 cm, les lignes droites simplifiees."""
        if not points:
            return
        if not segments or segments[-1][-1] != points[0]:
            segments.append([points[0]])
        s = segments[-1]
        for p in points[1:]:
            a = s[-1]
            if abs(p[0] - a[0]) + abs(p[1] - a[1]) < 10 and p is not points[-1]:
                continue
            if len(s) > 1:
                o = s[-2]
                dx, dy = p[0] - o[0], p[1] - o[1]
                long = (dx * dx + dy * dy) ** 0.5
                avance = (a[0] - o[0]) * dx + (a[1] - o[1]) * dy
                if 0 < long < 400 and 0 <= avance <= long * long and abs((a[0] - o[0]) * dy - (a[1] - o[1]) * dx) / long < 2:
                    s[-1] = p
                    continue
            s.append(p)

    def _lesaca_ranger(self, points: list, compte: bool, local: bool, maintenant: float) -> None:
        """Range une lecture : les points nouveaux vont au jaune, et au deja fait seulement si le robot nettoie."""
        t = self._lesaca_trajet()
        vu, k = t["vu"], 0
        while k < len(vu) and k < len(points) and vu[k] == points[k]:
            k += 1
        suite = bool(vu) and k >= max(1, len(vu) - 3)  # Tuya corrige parfois les derniers points
        nouveaux = points[k - 1 :] if suite else points
        t["vu"] = points
        if points:
            t["robot"] = points[-1]
        t["jaune"] = [j for j in t["jaune"] if maintenant - j[0] < self._LESACA_JAUNE_S] if suite else []
        if len(nouveaux) > 1 or not suite:
            t["jaune"].append((maintenant, nouveaux))
            if compte:
                self._lesaca_coller(t["locaux" if local else "passages"], nouveaux)

    async def _lesaca_top(self, _maintenant=None) -> None:
        import time

        etat = lambda e: getattr(self.hass.states.get(e), "state", "")  # noqa: E731
        t, statut, manuel = self._lesaca_trajet(), etat(self._LESACA_STATUT), etat(self._LESACA_MANUEL)
        if statut in self._LESACA_FINI:
            t["fini"] = True
        nettoie = statut in self._LESACA_NETTOIE
        if statut not in self._LESACA_ROULE or manuel in ("Depart", "Telecommande", "Lancement autour"):
            t["compte_avant"] = False
            return
        if t["fini"]:
            if not nettoie:
                return
            t.update(robot=None, passages=[], locaux=[], jaune=[], vu=[], fini=False, lectures=0, echecs=0, compte_avant=False)
            # pieces ou point demandes depuis la carte de LeSaCa : ce nettoyage va en rose
            appel = getattr(self.hass.states.get("script.isola_robot_nettoyer_zones"), "attributes", {}).get("last_triggered")
            t["zone"] = hasattr(appel, "timestamp") and time.time() - appel.timestamp() < 600
        if t["lectures"] >= self._LESACA_LECTURES or t["echecs"] >= 3 or self._lesaca_verrou.locked():
            return
        async with self._lesaca_verrou:
            from homeassistant.util import dt as dt_util

            c, mois = self._lesaca_compte, dt_util.now().strftime("%Y-%m")
            if c.get("mois_appels") != mois:
                c["mois_appels"], c["appels_mois"] = mois, 0
            if c["appels_mois"] >= self._LESACA_APPELS_MOIS:
                return
            t["lectures"] += 1
            try:
                points = await self.hass.async_add_executor_job(self._lesaca_lire_trajet)
            except Exception as x:  # noqa: BLE001
                self._lesaca_jeton = None
                t["echecs"] += 1
                _LOGGER.warning("Trajet du robot non lu (%s), essai %d sur 3", type(x).__name__, t["echecs"])
                return
            t["echecs"] = 0
            # la premiere lecture apres un passage a la station montre le retour vers la zone : pas encore du nettoyage
            self._lesaca_ranger(points, nettoie and (t["compte_avant"] or t["lectures"] == 1), manuel == "Nettoyage autour" or t.get("zone", False), time.time())
            t["compte_avant"] = nettoie
            c["trajet"] = {"robot": t["robot"], "passages": t["passages"], "locaux": t["locaux"]}
            self._lesaca_store.async_delay_save(lambda: c, 60)
        self.async_write_ha_state()

'''
f = sys.argv[1]
s = open(f, encoding="utf-8").read()
if "_lesaca_lire_trajet" in s:
    print("trajet deja pose")
    sys.exit(0)
A = "    async def _lesaca_lire_carte(self) -> None:"
B = '''        if self._image is None:
            self._image = await self.hass.async_add_executor_job(lire)
'''
C = '''            "lectures_par_jour_max": self._LESACA_PAR_JOUR,
        }
'''
D = "        vacuum_map = vacuum.fetch_realtime_map()\n"
E = "            await self._lesaca_lire_carte()\n"
if any(s.count(x) != 1 for x in (A, B, C, D, E)):
    print("ARRET : le garde-fou n'est pas pose, ou ce module n'est pas la version connue")
    sys.exit(2)
s = s.replace(B, B + "        self._lesaca_demarrer_trajet()  # AJOUT ROCLE 02/01/2027\n")
s = s.replace(C, '''            "lectures_par_jour_max": self._LESACA_PAR_JOUR,
            # AJOUT ROCLE 02/01/2027 : pour la carte de LeSaCa (unites du robot, 1 = 5 mm, 0 0 = la station)
            "appels_du_mois": c.get("appels_mois", 0),
            "robot": self._lesaca_trajet()["robot"],
            "trajet_recent": [p for _, l in self._lesaca_trajet()["jaune"] for p in l],
            "passages": self._lesaca_trajet()["passages"],
            "passages_locaux": self._lesaca_trajet()["locaux"],
        }
''')
s = s.replace(D, '''        vacuum_map = await self.hass.async_add_executor_job(vacuum.fetch_realtime_map)  # MODIF ROCLE 02/01/2027
        points = self._lesaca_points(bytes.fromhex(vacuum_map.path.raw_data))
        if points:
            self._lesaca_trajet()["robot"] = points[-1]
''')
s = s.replace(E, '''            if c.get("mois_appels") != mois:
                c["mois_appels"], c["appels_mois"] = mois, 0
            c["appels_mois"] = c.get("appels_mois", 0) + 2
''' + E)
s = s.replace(A, TRAJET + A)
compile(s, f, "exec")
open(f, "w", encoding="utf-8").write(s)
print("trajet pose")
