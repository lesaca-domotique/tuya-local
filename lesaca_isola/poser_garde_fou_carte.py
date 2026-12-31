# AJOUT ROCLE 31/12/2026 (Verrous) : garde-fou du credit Tuya, pose DANS le module Tuya Vacuum Maps (camera.py).
# Aucune lecture automatique ; 5 min au moins entre deux lectures ; 10 par jour au plus ; compteur et derniere carte
# gardes apres un redemarrage. A relancer apres toute mise a jour de ce module par la Marketplace.
import sys

GARDE = '''    # AJOUT ROCLE 31/12/2026 (Verrous) : garde-fou du credit Tuya (une lecture = 2 appels). Tout passe par ici :
    # bouton « Rafraichir la carte », action homeassistant.update_entity, ou lecture automatique remise par erreur.
    _LESACA_ECART_S = 300
    _LESACA_PAR_JOUR = 10

    async def _lesaca_charger(self) -> None:
        if getattr(self, "_lesaca_compte", None) is not None:
            return
        import asyncio
        from homeassistant.helpers.storage import Store

        self._lesaca_verrou = asyncio.Lock()
        self._lesaca_store = Store(self.hass, 1, "lesaca_carte_robot")
        self._lesaca_compte = await self._lesaca_store.async_load() or {}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        await self._lesaca_charger()
        chemin = self.hass.config.path(".storage", "lesaca_carte_robot.png")

        def lire():
            try:
                with open(chemin, "rb") as f:
                    return f.read()
            except OSError:
                return None

        if self._image is None:
            self._image = await self.hass.async_add_executor_job(lire)

    @property
    def extra_state_attributes(self):
        c = getattr(self, "_lesaca_compte", None) or {}
        return {
            "lectures_du_jour": c.get("nombre", 0),
            "lectures_du_mois": c.get("nombre_mois", 0),
            "derniere_lecture": c.get("dernier"),
            "lectures_par_jour_max": self._LESACA_PAR_JOUR,
        }

    async def async_update(self) -> None:
        from homeassistant.components import persistent_notification
        from homeassistant.util import dt as dt_util

        await self._lesaca_charger()
        async with self._lesaca_verrou:
            c = self._lesaca_compte
            maintenant = dt_util.now()
            jour, mois = maintenant.strftime("%Y-%m-%d"), maintenant.strftime("%Y-%m")
            if c.get("jour") != jour:
                c["jour"], c["nombre"] = jour, 0
            if c.get("mois") != mois:
                c["mois"], c["nombre_mois"] = mois, 0
            ecart = maintenant.timestamp() - c.get("dernier_ts", 0)
            if 0 <= ecart < self._LESACA_ECART_S:
                _LOGGER.info("Carte du robot : lue il y a %d s, pas de nouvelle lecture", ecart)
                return
            if c["nombre"] >= self._LESACA_PAR_JOUR:
                _LOGGER.warning("Carte du robot : %d lectures aujourd'hui, limite atteinte", c["nombre"])
                persistent_notification.async_create(
                    self.hass,
                    "La carte a été lue 10 fois aujourd'hui, c'est le maximum. Tu pourras la relire demain.",
                    "Carte du robot",
                    "lesaca_information_vacuum-lefant-m3-max",
                )
                return
            # Compte AVANT l'appel : un essai rate consomme aussi du credit
            c["nombre"] += 1
            c["nombre_mois"] += 1
            c["dernier_ts"] = maintenant.timestamp()
            c["dernier"] = maintenant.isoformat(timespec="seconds")
            await self._lesaca_store.async_save(c)
            await self._lesaca_lire_carte()
            image = self._image
            chemin = self.hass.config.path(".storage", "lesaca_carte_robot.png")

            def garder():
                with open(chemin, "wb") as f:
                    f.write(image)

            if image:
                await self.hass.async_add_executor_job(garder)

'''
f = sys.argv[1]
s = open(f, encoding="utf-8").read()
if "_lesaca_lire_carte" in s:
    print("garde-fou deja pose")
    sys.exit(0)
A = "    async def async_update(self) -> None:\n"
B = "    def should_poll(self) -> bool:\n        return True"
if s.count(A) != 1 or s.count(B) != 1 or "\n    async def async_added_to_hass" in s:
    print("ARRET : ce module n'est pas la version connue")
    sys.exit(2)
s = s.replace(B, "    def should_poll(self) -> bool:\n        return False  # MODIF ROCLE 31/12/2026 : jamais de lecture automatique")
s = s.replace(A, GARDE + "    async def _lesaca_lire_carte(self) -> None:  # MODIF ROCLE 31/12/2026 : etait async_update\n")
compile(s, f, "exec")
open(f, "w", encoding="utf-8").write(s)
print("garde-fou pose")
