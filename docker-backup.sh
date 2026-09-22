#!/bin/bash
set -e

# PROMEAT ERP - Ma'lumotlar bazasini arxivlash (Backup) skripti
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_DIR="$DIR/backups/backup_$TIMESTAMP"
mkdir -p "$BACKUP_DIR"

echo "========================================================="
echo "📦 PROMEAT ERP ma'lumotlar bazasi arxivlanmoqda..."
echo "Vaqt: $TIMESTAMP"
echo "Manzil: $BACKUP_DIR"
echo "========================================================="

if [ -d "$DIR/data" ]; then
    cp -r "$DIR/data" "$BACKUP_DIR/"
    echo "✅ SQLite ma'lumotlar bazalari (erp.db, germes.db) nusxalandi."
fi

if [ -d "$DIR/exports" ]; then
    cp -r "$DIR/exports" "$BACKUP_DIR/"
    echo "✅ 1C eksport fayllari nusxalandi."
fi

# ZIP arxiv yaratish
cd "$DIR/backups"
tar -czf "backup_$TIMESTAMP.tar.gz" "backup_$TIMESTAMP"
rm -rf "backup_$TIMESTAMP"

echo ""
echo "🎉 Zaxira nusxa muvaffaqiyatli yaratildi:"
echo "📁 $DIR/backups/backup_$TIMESTAMP.tar.gz"
echo "Hajmi: $(du -sh "$DIR/backups/backup_$TIMESTAMP.tar.gz" | cut -f1)"
echo "========================================================="
