# AJOUT ROCLE 29/12/2026 (Verrous) : installe telecommandes_portes_isola.yaml avec les vrais noms des entrees de la carte Cuisine
R=${LESACA_RACINE:-/homeassistant}
U=https://raw.githubusercontent.com/lesaca-domotique/tuya-local/lesaca/isola-ajouts/lesaca_isola/telecommandes_portes_isola.yaml
N=/tmp/telecommandes_portes_isola.yaml
D=$R/packages/telecommandes_portes_isola.yaml
curl -sfL -o "$N" "${1:-$U}" || { echo "ARRET : fichier non recu, rien n'a change"; exit 1; }
for b in ouvrir_appartement fermer_appartement ouvrir_skis_room fermer_skis_room; do
  e=$(jq -r --arg b "$b" '[.data.entities[] | select(.platform=="esphome" and .disabled_by==null) | .entity_id | select(test("^binary_sensor\\.(.*_)?cuisine_telecommande_" + $b + "(_[0-9]+)?$"))] | last // ""' "$R/.storage/core.entity_registry")
  if [ -z "$e" ]; then echo "ARRET : la carte Cuisine ne donne pas encore « $b ». Rien n'a change."; exit 1; fi
  echo "$b = $e"
  sed -i "s/binary_sensor\.cuisine_telecommande_$b\$/$e/" "$N"
done
[ -f "$D" ] && cp "$D" /tmp/ancien_telecommandes.yaml
cp "$N" "$D"
if ha core check; then
  echo "INSTALLE, Home Assistant redemarre"; ha core restart
else
  [ -f /tmp/ancien_telecommandes.yaml ] && cp /tmp/ancien_telecommandes.yaml "$D" || rm -f "$D"
  echo "ARRET : verification refusee, ancien fichier remis"
fi
rm -f "$N" /tmp/ancien_telecommandes.yaml
