#!/bin/bash
# FangBridge — Phone Full Backup Organizzato
set -euo pipefail

BACKUP_ROOT="$HOME/PhoneBackup/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_ROOT"

log() { echo "[$(date +%H:%M:%S)] $*"; }

if ! adb devices 2>/dev/null | grep -q "device$"; then
    echo "ADB non connesso"
    exit 1
fi

SD="/sdcard"
log "Backup telefono → $BACKUP_ROOT"

pull_ext() {
    local subdir="$1" srcdir="$2" exts="$3"
    if adb shell "[ -d \"$srcdir\" ]" 2>/dev/null; then
        mkdir -p "$BACKUP_ROOT/$subdir"
        adb shell "find \"$srcdir\" -maxdepth 3 -type f \( $exts \) ! -path '*/.*' 2>/dev/null" | while read f; do
            adb pull "$f" "$BACKUP_ROOT/$subdir/" 2>/dev/null
        done
        echo "  $(basename "$srcdir"): $(find "$BACKUP_ROOT/$subdir" -maxdepth 1 -type f 2>/dev/null | wc -l) file"
    fi
}

pull_all() {
    local subdir="$1" srcdir="$2"
    if adb shell "[ -d \"$srcdir\" ]" 2>/dev/null; then
        mkdir -p "$BACKUP_ROOT/$subdir"
        adb shell "find \"$srcdir\" -type f ! -path '*/.*' 2>/dev/null" | while read f; do
            adb pull "$f" "$BACKUP_ROOT/$subdir/" 2>/dev/null
        done
        echo "  $(basename "$srcdir"): $(find "$BACKUP_ROOT/$subdir" -type f 2>/dev/null | wc -l) file"
    fi
}

log "1. Immagini"
pull_ext "Immagini/DCIM" "$SD/DCIM" '-iname *.jpg -o -iname *.jpeg -o -iname *.png -o -iname *.gif -o -iname *.webp'
pull_ext "Immagini/Pictures" "$SD/Pictures" '-iname *.jpg -o -iname *.jpeg -o -iname *.png -o -iname *.gif -o -iname *.webp'

log "2. Documenti"
pull_ext "Documenti" "$SD/Download" '-iname *.txt -o -iname *.docx -o -iname *.pdf -o -iname *.odt -o -iname *.md -o -iname *.csv -o -iname *.json -o -iname *.html -o -iname *.xml'
pull_ext "Documenti" "$SD/Doc" '-iname *.txt -o -iname *.docx -o -iname *.pdf -o -iname *.odt'
pull_ext "Documenti" "$SD/documents" '-iname *.txt -o -iname *.docx -o -iname *.pdf -o -iname *.odt'

log "3. Archivi"
pull_ext "Archivi" "$SD/Download" '-iname *.zip -o -iname *.tar -o -iname *.tar.gz -o -iname *.rar -o -iname *.7z -o -iname *.apk'
pull_ext "Archivi" "$SD/Doc" '-iname *.zip -o -iname *.tar -o -iname *.tar.gz'
pull_all "Archivi/Ams_vault" "$SD/Ams_vault"

log "4. Audio"
pull_ext "Audio" "$SD/Music" '-iname *.mp3 -o -iname *.opus -o -iname *.wav -o -iname *.ogg -o -iname *.flac -o -iname *.m4a -o -iname *.aac'
pull_ext "Audio" "$SD/Download" '-iname *.mp3 -o -iname *.opus -o -iname *.wav -o -iname *.ogg -o -iname *.flac -o -iname *.m4a'

log "5. Video"
pull_ext "Video" "$SD/Movies" '-iname *.mp4 -o -iname *.mkv -o -iname *.avi -o -iname *.webm -o -iname *.3gp'

log "6. Progetti"
for d in "01spiral" "02spiral" "A1" "base.phi" "magazzin"; do
    pull_all "Progetti/$d" "$SD/$d"
done

echo ""
log "=== RIEPILOGO ==="
find "$BACKUP_ROOT" -maxdepth 2 -type d | while read d; do
    COUNT=$(find "$d" -maxdepth 1 -type f 2>/dev/null | wc -l)
    [ "$COUNT" -gt 0 ] && echo "  $(echo $d | sed "s|$BACKUP_ROOT/||"): $COUNT file"
done

TOTAL=$(find "$BACKUP_ROOT" -type f 2>/dev/null | wc -l)
SIZE=$(du -sh "$BACKUP_ROOT" 2>/dev/null | cut -f1)
log "TOTALE: $TOTAL file, $SIZE"
echo "Backup in: $BACKUP_ROOT"
