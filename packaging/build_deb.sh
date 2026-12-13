#!/usr/bin/env bash
set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root_dir"

version="${1:-$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml | head -n 1)}"
if [[ -z "$version" ]]; then
    echo "无法从 pyproject.toml 读取版本" >&2
    exit 1
fi

arch="$(dpkg --print-architecture)"
dist_dir="$root_dir/dist"
build_dir="$root_dir/build/deb"
root="$build_dir/root-$arch"

if ! command -v pyinstaller >/dev/null 2>&1; then
    echo "缺少 pyinstaller，请先安装：pip install -e '.[packaging]'" >&2
    exit 1
fi

rm -rf "$root"
mkdir -p "$root/DEBIAN" "$root/opt" "$root/usr/bin" \
    "$root/usr/share/applications" \
    "$root/usr/share/icons/hicolor/scalable/apps" \
    "$root/usr/share/doc/brightctl"

pyinstaller --noconfirm --clean --name brightctl \
    --paths "$root_dir/src" \
    --specpath "$root_dir/build" \
    --workpath "$root_dir/build/pyinstaller" \
    --distpath "$root/opt" \
    "$root_dir/packaging/launcher.py"

ln -s /opt/brightctl/brightctl "$root/usr/bin/brightctl"
install -m 644 "$root_dir/packaging/brightctl.desktop" \
    "$root/usr/share/applications/brightctl.desktop"
install -m 644 "$root_dir/packaging/brightctl.svg" \
    "$root/usr/share/icons/hicolor/scalable/apps/brightctl.svg"
install -m 644 "$root_dir/LICENSE" "$root/usr/share/doc/brightctl/copyright"

cat > "$root/DEBIAN/control" <<EOF
Package: brightctl
Version: $version
Section: utils
Priority: optional
Architecture: $arch
Maintainer: Louisyoung7 <Louisyoung7@users.noreply.github.com>
Installed-Size: $(du -sk --exclude=DEBIAN "$root" | cut -f1)
Depends: ddcutil (>= 1.4), libxcb1, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-shape0, libxcb-xfixes0, libxkbcommon-x11-0, libegl1, libgl1, libfontconfig1, libdbus-1-3, libudev1, libssl3
Description: DDC/CI external monitor control tool
 Brightctl controls brightness, contrast, volume, input source, color
 temperature and RGB gain of external monitors over DDC/CI. It ships
 both a Qt graphical interface and a command line mode.
EOF

cat > "$root/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t /usr/share/icons/hicolor 2>/dev/null || true
fi
exit 0
EOF

cat > "$root/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
exit 0
EOF
chmod 755 "$root/DEBIAN/postinst" "$root/DEBIAN/postrm"

mkdir -p "$dist_dir"
deb="$dist_dir/brightctl_${version}_${arch}.deb"
rm -f "$deb"
dpkg-deb --build --root-owner-group "$root" "$deb" >/dev/null
(
    cd "$dist_dir"
    sha256sum "$(basename "$deb")" > checksums.sha256
)

echo "deb: $deb"
