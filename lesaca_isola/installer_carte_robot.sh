# AJOUT ROCLE 02/01/2027 (Verrous) : carte du robot dans LeSaCa : trajet (garde-fou du credit Tuya compris) et nettoyage de
# pieces ou d'un point. Isola seulement. Remplace installer_trajet_carte.sh. A relancer apres une mise a jour de Tuya Vacuum Maps.
R=${LESACA_RACINE:-/homeassistant}
F=$R/custom_components/tuya_vacuum_maps/camera.py
P=$R/packages/robot_lefant_m3_zones_isola.yaml
[ -f "$F" ] && [ -f "$R/packages/robot_lefant_m3_manuel_isola.yaml" ] || { echo "ARRET : ce n'est pas Isola, rien n'a change"; exit 1; }
T=$(mktemp -d)
for f in poser_garde_fou_carte.py poser_trajet_carte.py robot_lefant_m3_zones_isola.yaml; do
  curl -sfL -o "$T/$f" "$1/$f" || { echo "ARRET : fichier non recu, rien n'a change"; rm -rf "$T"; exit 1; }
done
cp "$F" "$T/camera.avant"; [ -f "$P" ] && cp "$P" "$T/zones.avant"
if cmp -s "$T/robot_lefant_m3_zones_isola.yaml" "$P"; then neuf=0; else neuf=1; cp "$T/robot_lefant_m3_zones_isola.yaml" "$P"; fi
if python3 "$T/poser_garde_fou_carte.py" "$F" && python3 "$T/poser_trajet_carte.py" "$F" && ha core check; then
  if [ $neuf = 0 ] && cmp -s "$F" "$T/camera.avant"; then echo "DEJA INSTALLE, rien a faire"; else echo "INSTALLE, Home Assistant redemarre"; ha core restart; fi
else
  cp "$T/camera.avant" "$F"; if [ -f "$T/zones.avant" ]; then cp "$T/zones.avant" "$P"; else rm -f "$P"; fi
  echo "ARRET : anciens fichiers remis, rien n'a change"
fi
rm -rf "$T"
