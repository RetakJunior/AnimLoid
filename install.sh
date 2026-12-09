#!/usr/bin/env bash
# AnimLoid kolay kurulum betiği (PyQt5 veya Python paketi kurmaya gerek kalmadan kurar)
set -Eeuo pipefail

PROJECT_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BIN_DIR="$HOME/.local/bin"
SHARE_DIR="$HOME/.local/share/animloid"
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/256x256/apps"

mkdir -p "$BIN_DIR" "$SHARE_DIR" "$APP_DIR" "$ICON_DIR"

BUILD_STANDALONE=0
if [[ "${1:-}" == "--build" ]]; then
  BUILD_STANDALONE=1
fi

if [[ "$BUILD_STANDALONE" -eq 1 ]]; then
  echo "📦 Tek-dosya bağımsız sürüm derleniyor..."
  bash "$PROJECT_ROOT/packaging/linux/build-standalone.sh" "$PROJECT_ROOT/dist"
fi

if [[ -x "$PROJECT_ROOT/dist/AnimLoid" ]]; then
  echo "🚀 Bağımsız AnimLoid çalıştırılabilir dosyası kuruluyor..."
  install -m 755 "$PROJECT_ROOT/dist/AnimLoid" "$BIN_DIR/animloid"
else
  echo "🐍 İzole Python sanal ortamı hazırlanıyor (sistem Python'una dokunulmaz)..."
  python3 -m venv "$SHARE_DIR/venv"
  "$SHARE_DIR/venv/bin/pip" install --upgrade pip -q
  "$SHARE_DIR/venv/bin/pip" install -e "$PROJECT_ROOT" -q

  cat > "$BIN_DIR/animloid" <<EOF
#!/usr/bin/env bash
export QT_QPA_PLATFORM="\${QT_QPA_PLATFORM:-xcb}"
exec "$SHARE_DIR/venv/bin/python" "$PROJECT_ROOT/gui_main.py" "\$@"
EOF
  chmod +x "$BIN_DIR/animloid"
fi

# Logo ve masaüstü kısayolu kurulumu
ICON_SRC="$PROJECT_ROOT/weeb_cli/assets/animloid-avatar.jpeg"
if [[ -f "$ICON_SRC" ]]; then
  cp "$ICON_SRC" "$ICON_DIR/animloid.jpg"
  ICON_NAME="$ICON_DIR/animloid.jpg"
else
  ICON_NAME="animloid"
fi

cat > "$APP_DIR/AnimLoid.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=AnimLoid
Comment=Anime izle ve indir
Exec=$BIN_DIR/animloid
Icon=$ICON_NAME
Categories=AudioVideo;Video;Network;
Terminal=false
StartupWMClass=AnimLoid
EOF

update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true

echo ""
echo "✅ Kurulum tamamlandı!"
echo "   • Uygulama menüsünden 'AnimLoid' yazarak veya terminalden 'animloid' komutuyla başlatabilirsiniz."
echo ""

# Medya araçlarını kontrol et
MISSING_TOOLS=()
for tool in mpv ffmpeg aria2c yt-dlp; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    MISSING_TOOLS+=("$tool")
  fi
done

if [[ ${#MISSING_TOOLS[@]} -gt 0 ]]; then
  echo "ℹ️  İsteğe bağlı medya araçlarından bazıları eksik: ${MISSING_TOOLS[*]}"
  echo "   Uygulama içindeki Ayarlar -> Bağımlılıklar bölümünden veya paket yöneticinizden kurabilirsiniz."
else
  echo "✓ Tüm medya araçları (mpv, ffmpeg, aria2c, yt-dlp) hazır."
fi
