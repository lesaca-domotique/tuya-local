# AJOUT ROCLE 02/01/2027 (Verrous) : carte du robot dans LeSaCa : trajet (garde-fou du credit Tuya compris) et nettoyage de
# pieces ou d'un point, nettoyages programmes compris. Isola seulement. Remplace installer_trajet_carte.sh. A relancer apres une mise a jour de Tuya Vacuum Maps.
R=${LESACA_RACINE:-/homeassistant}
F=$R/custom_components/tuya_vacuum_maps/camera.py
K=$R/packages
Y="robot_lefant_m3_zones_isola.yaml robot_lefant_m3_programmes_isola.yaml"
[ -f "$F" ] && [ -f "$K/robot_lefant_m3_manuel_isola.yaml" ] || { echo "ARRET : ce n'est pas Isola, rien n'a change"; exit 1; }
T=$(mktemp -d)
for f in poser_garde_fou_carte.py poser_trajet_carte.py $Y; do
  curl -sfL -o "$T/$f" "$1/$f" || { echo "ARRET : fichier non recu, rien n'a change"; rm -rf "$T"; exit 1; }
done
cp "$F" "$T/camera.avant"; neuf=0
for f in $Y; do
  [ -f "$K/$f" ] && cp "$K/$f" "$T/$f.avant"
  cmp -s "$T/$f" "$K/$f" || { neuf=1; cp "$T/$f" "$K/$f"; }
done
if python3 "$T/poser_garde_fou_carte.py" "$F" && python3 "$T/poser_trajet_carte.py" "$F" && ha core check; then
  if [ $neuf = 0 ] && cmp -s "$F" "$T/camera.avant"; then echo "DEJA INSTALLE, rien a faire"; else echo "INSTALLE, Home Assistant redemarre"; ha core restart; fi
else
  cp "$T/camera.avant" "$F"
  for f in $Y; do if [ -f "$T/$f.avant" ]; then cp "$T/$f.avant" "$K/$f"; else rm -f "$K/$f"; fi; done
  echo "ARRET : anciens fichiers remis, rien n'a change"
fi
rm -rf "$T"
