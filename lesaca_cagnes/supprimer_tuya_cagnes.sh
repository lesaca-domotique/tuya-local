# AJOUT ROCLE 31/12/2026 (Verrous) : supprime a Cagnes les anciennes liaisons Tuya inutilisees (accord de Michel, 31/12),
# par Home Assistant lui-meme. NE TOUCHE JAMAIS a tuya_local_ble (la serrure). Le laissez-passer du terminal n'est pas affiche.
R=${LESACA_RACINE:-/homeassistant}
A=${LESACA_API:-http://supervisor/core/api}/config/config_entries/entry
L=/tmp/liaisons.json
[ -f "$R/packages/serrures_cagnes.yaml" ] || { echo "ARRET : ici ce n'est pas Cagnes, rien n'a change"; exit 1; }
P=${SUPERVISOR_TOKEN:-$(cat /run/s6/container_environment/SUPERVISOR_TOKEN 2>/dev/null)}
api() { printf 'header = "Authorization: Bearer %s"\n' "$P" | curl -s -K - -m 90 "$@"; }
c=$(api -o "$L" -w '%{http_code}' "$A")
if [ "$c" != 200 ]; then echo "ARRET ($c) : ce terminal n'a pas le droit, il faut le terminal ROOT. Rien n'a change"; rm -f "$L"; exit 1; fi
ble=$(jq '[.[] | select(.domain=="tuya_local_ble")] | length' "$L")
[ "$ble" -ge 1 ] || { echo "ARRET : serrure (Tuya Local BLE) introuvable, rien n'a change"; rm -f "$L"; exit 1; }
for d in tuya_vacuum_maps xtend_tuya tuya_local tuya; do
  for i in $(jq -r --arg d "$d" '.[] | select(.domain==$d) | .entry_id' "$L"); do
    c=$(api -o /dev/null -w '%{http_code}' -X DELETE "$A/$i")
    if [ "$c" = 200 ]; then echo "supprimee : $d"; else echo "ECHEC ($c) : $d"; fi
  done
done
api -o "$L" "$A"
echo "--- RESTE A CAGNES ---"
jq -r '.[] | select(.domain | test("tuya")) | .domain' "$L" | sort | uniq -c
echo "Attendu : une seule ligne, 1 tuya_local_ble (ta serrure)"
rm -f "$L"
