#!/bin/bash
# Create "Erasmus Expenses.app": a double-clickable icon that opens the dashboard in its
# own window, with the icon from icons/erasmus-expenses.icns.
#
#   conda activate expenses          # the env with the dashboard installed
#   bash scripts/make_mac_app.sh     # -> "./Erasmus Expenses.app" (drag it to Applications / the Dock)
#
# Run it again if you move the project folder or recreate the conda env.
# Output (errors included) goes to "~/Library/Logs/Erasmus Expenses.log"
set -euo pipefail

PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${CONDA_PREFIX:-}/bin/python"
if [ -z "${CONDA_PREFIX:-}" ] || [ ! -x "$PYTHON" ]; then
  echo "Activate the conda env first:  conda activate expenses" >&2
  exit 1
fi
"$PYTHON" -c "import webview" 2>/dev/null || {
  echo "pywebview is missing:  pip install -e \".[desktop]\"" >&2
  exit 1
}

NAME="Erasmus Expenses"
APP="$PROJECT/$NAME.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$PROJECT/icons/erasmus-expenses.icns" "$APP/Contents/Resources/AppIcon.icns"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>$NAME</string>
  <key>CFBundleDisplayName</key><string>$NAME</string>
  <key>CFBundleIdentifier</key><string>local.erasmus-expenses</string>
  <key>CFBundleExecutable</key><string>Expenses</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

cat > "$APP/Contents/MacOS/Expenses" <<LAUNCHER
#!/bin/bash
cd "$PROJECT"
exec "$PYTHON" desktop.py >> "\$HOME/Library/Logs/$NAME.log" 2>&1
LAUNCHER
chmod +x "$APP/Contents/MacOS/Expenses"

echo "Created $APP"
