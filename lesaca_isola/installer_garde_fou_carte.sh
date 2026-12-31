# AJOUT ROCLE 31/12/2026 (Verrous) : pose le garde-fou du credit Tuya dans le module de carte d'Isola
R=${LESACA_RACINE:-/homeassistant}
F=$R/custom_components/tuya_vacuum_maps/camera.py
[ -f "$F" ] || { echo "ARRET : module de carte absent ici (il n'est qu'a Isola), rien n'a change"; exit 1; }
curl -sfL -o /tmp/garde.py "$1/poser_garde_fou_carte.py" || { echo "ARRET : fichier non recu, rien n'a change"; exit 1; }
cp "$F" /tmp/camera_avant.py
python3 /tmp/garde.py "$F"; c=$?
if [ $c = 0 ] && ha core check; then
  echo "INSTALLE, Home Assistant redemarre"; ha core restart
else
  cp /tmp/camera_avant.py "$F"; echo "ARRET : ancien fichier remis, rien n'a change"
  grep '"version"' "$R/custom_components/tuya_vacuum_maps/manifest.json"
fi
rm -f /tmp/garde.py /tmp/camera_avant.py
