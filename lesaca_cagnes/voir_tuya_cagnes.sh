# AJOUT ROCLE 31/12/2026 (Verrous) : LECTURE SEULE. Ce que contient encore l'ancienne liaison Tuya par Internet a Cagnes,
# et ce qui s'en sert. N'affiche ni compte, ni cle, ni identifiant d'appareil.
R=${LESACA_RACINE:-/homeassistant}
S=$R/.storage
[ -f "$R/packages/serrures_cagnes.yaml" ] || { echo "MAUVAISE MAISON : ici ce n'est pas Cagnes"; exit 1; }
echo "1. LIAISONS TUYA"
jq -r '.data.entries[] | select(.domain | test("tuya")) | "\(.domain)  \(if .disabled_by then "(desactivee)" else "(active)" end)"' "$S/core.config_entries" | sort | uniq -c
echo "2. APPAREILS DE CES LIAISONS (hors tuya_local_ble, nos serrures)"
jq -r --slurpfile d "$S/core.device_registry" '
  ($d[0].data.devices | map({key: .id, value: (.name_by_user // .name // "sans nom")}) | from_entries) as $n
  | [.data.entities[] | select((.platform | test("tuya")) and .platform != "tuya_local_ble")]
  | group_by([.platform, .device_id])[] | "\(.[0].platform) | \($n[.[0].device_id // ""] // "sans appareil") | \(length) entites"' "$S/core.entity_registry"
echo "3. QUI S'EN SERT DANS HOME ASSISTANT"
jq -r '.data.entities[] | select((.platform | test("tuya")) and .platform != "tuya_local_ble") | .entity_id' "$S/core.entity_registry" > /tmp/tuya_ids.txt
if [ -s /tmp/tuya_ids.txt ]; then
  T=$(find "$R" -maxdepth 3 -name '*.yaml' -not -path '*/custom_components/*' -not -path '*/.storage/*'; ls "$S"/lovelace* "$S"/core.config_entries 2>/dev/null)
  echo "$T" | while read -r f; do
    grep -owFf /tmp/tuya_ids.txt "$f" 2>/dev/null | sort -u | while read -r e; do echo "$(basename "$f") : $e"; done
  done > /tmp/tuya_usage.txt
  if [ -s /tmp/tuya_usage.txt ]; then cat /tmp/tuya_usage.txt; else echo "personne"; fi
fi
rm -f /tmp/tuya_ids.txt /tmp/tuya_usage.txt
