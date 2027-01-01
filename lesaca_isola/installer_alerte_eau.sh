# AJOUT ROCLE 01/01/2027 (Verrous) : une seule alerte d'eau pour le robot, et le message complet de la station
R=${LESACA_RACINE:-/homeassistant}
P=$R/packages
Y=$R/custom_components/tuya_local/devices/lefant_n3_vacuum.yaml
[ -f "$P/robot_lefant_m3_probleme_isola.yaml" ] && [ -f "$Y" ] || { echo "ARRET : ce n'est pas Isola, rien n'a change"; exit 1; }
T=$(mktemp -d)
curl -sfL -o "$T/p.yaml" "$1/robot_lefant_m3_probleme_isola.yaml" && curl -sfL -o "$T/a.yaml" "$1/lefant_n3_ajouts_01-01.yaml" || { echo "ARRET : fichier non recu, rien n'a change"; exit 1; }
cp "$P/robot_lefant_m3_probleme_isola.yaml" "$T/p.avant"; cp "$Y" "$T/y.avant"
[ -f "$P/robot_lefant_m3_eau_isola.yaml" ] && mv "$P/robot_lefant_m3_eau_isola.yaml" "$T/e.avant"
cp "$T/p.yaml" "$P/robot_lefant_m3_probleme_isola.yaml"
if grep -q 'name: Station raw' "$Y"; then echo "station : deja la"; else [ -n "$(tail -c1 "$Y")" ] && echo >> "$Y"; cat "$T/a.yaml" >> "$Y"; echo "station : ajoutee"; fi
if python3 -c 'import sys, yaml; yaml.safe_load(open(sys.argv[1]))' "$Y" 2>"$T/err" || grep -q "No module named" "$T/err"; then ok=1; else ok=0; fi
if [ $ok = 1 ] && ha core check; then
  echo "INSTALLE, Home Assistant redemarre"; ha core restart
else
  cp "$T/p.avant" "$P/robot_lefant_m3_probleme_isola.yaml"; cp "$T/y.avant" "$Y"
  [ -f "$T/e.avant" ] && mv "$T/e.avant" "$P/robot_lefant_m3_eau_isola.yaml"
  echo "ARRET : anciens fichiers remis"
fi
rm -rf "$T"
