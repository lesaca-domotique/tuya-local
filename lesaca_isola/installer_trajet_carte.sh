# AJOUT ROCLE 02/01/2027 (Verrous) : trajet du robot pour la carte de LeSaCa (garde-fou du credit Tuya compris). Isola seulement.
R=${LESACA_RACINE:-/homeassistant}
F=$R/custom_components/tuya_vacuum_maps/camera.py
[ -f "$F" ] || { echo "ARRET : module de carte absent ici (il n'est qu'a Isola), rien n'a change"; exit 1; }
for f in poser_garde_fou_carte.py poser_trajet_carte.py; do
  curl -sfL -o /tmp/$f "$1/$f" || { echo "ARRET : fichier non recu, rien n'a change"; exit 1; }
done
cp "$F" /tmp/camera_avant.py
if python3 /tmp/poser_garde_fou_carte.py "$F" && python3 /tmp/poser_trajet_carte.py "$F" && ha core check; then
  if cmp -s "$F" /tmp/camera_avant.py; then echo "DEJA INSTALLE, rien a faire"; else echo "INSTALLE, Home Assistant redemarre"; ha core restart; fi
else
  cp /tmp/camera_avant.py "$F"; echo "ARRET : ancien fichier remis, rien n'a change"
fi
rm -f /tmp/poser_garde_fou_carte.py /tmp/poser_trajet_carte.py /tmp/camera_avant.py
