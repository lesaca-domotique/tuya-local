# AJOUT ROCLE 30/12/2026 (Verrous) : installe telecommandes_portes_cagnes.yaml avec les vrais noms releves a Cagnes
R=${LESACA_RACINE:-/homeassistant}
U=https://raw.githubusercontent.com/lesaca-domotique/tuya-local/lesaca/isola-ajouts/lesaca_cagnes/telecommandes_portes_cagnes.yaml
N=/tmp/telecommandes_portes_cagnes.yaml
D=$R/packages/telecommandes_portes_cagnes.yaml
G=$R/.storage/core.entity_registry
[ -f "$R/packages/serrures_cagnes.yaml" ] || { echo "ARRET : ici ce n'est pas Cagnes, rien n'a change"; exit 1; }
curl -sfL -o "$N" "${1:-$U}" || { echo "ARRET : fichier non recu, rien n'a change"; exit 1; }
o=$(jq -r '[.data.entities[] | select(.platform=="tuya_local_ble" and .disabled_by==null) | .entity_id | select(test("^sensor\\..*_origine(_[0-9]+)?$"))] | last // ""' "$G")
[ -n "$o" ] || { echo "ARRET : la serrure n'a pas encore ete jointe par Cagnes (pas de capteur Origine), rien n'a change"; exit 1; }
echo "origine = $o"
sed -i "s/sensor\.origine_a_remplacer/$o/g" "$N"
for b in ouvrir_appartement fermer_appartement; do
  e=$(jq -r --arg b "$b" '[.data.entities[] | select(.platform=="esphome" and .disabled_by==null) | .entity_id | select(test("^binary_sensor\\.(.*_)?telecommande_" + $b + "(_[0-9]+)?$"))] | last // ""' "$G")
  if [ -z "$e" ]; then echo "$b : carte pas encore installee, la telecommande attendra"; else echo "$b = $e"; sed -i "s/binary_sensor\.carte_telecommande_$b\$/$e/" "$N"; fi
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
