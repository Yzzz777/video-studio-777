#!/bin/bash
# Crea .deb, .rpm y AppImage. Se ejecuta en Linux, normalmente en GitHub Actions: ./empaquetar.sh SALIDA
set -euo pipefail
SKILL="$(cd "$(dirname "$0")/../.." && pwd)"; OUT="$(mkdir -p "$1" && cd "$1" && pwd)"; T="$(mktemp -d)"
V="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$SKILL/scripts/vscore/__init__.py")"; N=video-studio-777; O="$T/raiz/opt/$N"
baja() { curl -fsSL --retry 3 "$1" -o "$2"; [ -z "${3:-}" ] || echo "$3  $2" | sha256sum -c -; }
mkdir -p "$O/motor/ffmpeg" "$O/skill"
(cd "$SKILL/assets/app" && cargo build --release --locked --target-dir "$T/rust"); install -m755 "$T/rust/release/VideoStudio777" "$O/VideoStudio777"
install -m755 "$SKILL/assets/linux/lanzar.sh" "$O/lanzar.sh"
echo "$V" > "$O/version.txt"
baja "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.14.11%2B20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz" "$T/py.tgz" af8720bd1e0d71d84f3da6cbf0d8ac93fc1bc381e868f173c880a3f134bd0b19
tar -xzf "$T/py.tgz" -C "$O/motor"
F=https://github.com/BtbN/FFmpeg-Builds/releases/download/latest; G=ffmpeg-master-latest-linux64-gpl.tar.xz
baja "$F/$G" "$T/$G"; baja "$F/checksums.sha256" "$T/sumas"; (cd "$T" && grep " $G\$" sumas | sha256sum -c -)
tar -xJf "$T/$G" -C "$T"; D="$T/${G%.tar.xz}"; install -m755 "$D/bin/ffmpeg" "$D/bin/ffprobe" "$O/motor/ffmpeg/"; cp "$D/LICENSE.txt" "$O/motor/ffmpeg/"
rsync -a --exclude __pycache__ --exclude assets/app --exclude assets/instalador --exclude carpeta.txt "$SKILL/" "$O/skill/$N/"
R="$T/raiz/usr"; install -Dm644 "$SKILL/assets/linux/$N.desktop" "$R/share/applications/$N.desktop"; install -Dm644 "$SKILL/assets/app/icono.png" "$R/share/icons/hicolor/256x256/apps/$N.png"
install -Dm644 "$SKILL/assets/app/iconos-linux.LICENSE.txt" "$R/share/doc/$N/material-icons-LICENSE.txt"
mkdir -p "$R/bin"; ln -s "/opt/$N/lanzar.sh" "$R/bin/$N"
# .deb
B="$T/deb"; cp -a "$T/raiz" "$B"; mkdir -p "$B/DEBIAN"
cat > "$B/DEBIAN/control" <<X
Package: $N
Version: $V
Architecture: amd64
Maintainer: Yzzzzz <noreply@jrsystem7777.com>
Installed-Size: $(du -sk "$T/raiz" | cut -f1)
Depends: libc6 (>= 2.35), libgl1, libegl1, libxkbcommon0, libxkbcommon-x11-0, libx11-6, libx11-xcb1, libxcursor1, libxi6, libxrandr2, libwayland-client0, libwayland-egl1, libasound2 | libasound2t64
Recommends: chromium | google-chrome-stable | microsoft-edge-stable, zenity | kdialog, fonts-noto-core | fonts-dejavu-core
Section: video
Priority: optional
Homepage: https://jrsystem7777.com
Description: Editor de vídeo local con IA
 Edita y crea vídeos en tu equipo, con tu propia IA. Necesita Chrome, Chromium o Edge para dibujar las animaciones.
X
dpkg-deb --root-owner-group -Zxz --build "$B" "$OUT/${N}_${V}_amd64.deb"
# .rpm
cat > "$T/$N.spec" <<X
Name: $N
Version: $V
Release: 1
Summary: Editor de vídeo local con IA
License: MIT AND GPL-3.0-or-later AND Apache-2.0
URL: https://jrsystem7777.com
AutoReqProv: no
Requires: libxkbcommon.so.0()(64bit), libxkbcommon-x11.so.0()(64bit), libX11.so.6()(64bit), libX11-xcb.so.1()(64bit), libXcursor.so.1()(64bit), libXi.so.6()(64bit), libGL.so.1()(64bit), libEGL.so.1()(64bit), libwayland-client.so.0()(64bit), libasound.so.2()(64bit)
Recommends: chromium, zenity
%global debug_package %{nil}
%global __os_install_post %{nil}
%description
Edita y crea vídeos en tu equipo, con tu propia IA. Necesita Chrome, Chromium o Edge.
%install
cp -a $T/raiz/. %{buildroot}/
%files
/opt/$N
/usr/bin/$N
/usr/share/applications/$N.desktop
/usr/share/icons/hicolor/256x256/apps/$N.png
/usr/share/doc/$N
X
rpmbuild -bb --define "_topdir $T/rpm" --define "_binary_payload w9.xzdio" "$T/$N.spec"; cp "$T"/rpm/RPMS/x86_64/*.rpm "$OUT/"
# AppImage
A="$T/AppDir"; mkdir -p "$A"; cp -a "$O/." "$A/"; cp "$SKILL/assets/linux/$N.desktop" "$A/"; cp "$SKILL/assets/app/icono.png" "$A/$N.png"; ln -s lanzar.sh "$A/AppRun"
mkdir -p "$A/lib"; for l in libxkbcommon-x11.so.0 libxcb-xkb.so.1 libXcursor.so.1; do cp -L "/usr/lib/x86_64-linux-gnu/$l" "$A/lib/"; done # solo se usan si faltan en el equipo
baja https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage "$T/ait"; chmod +x "$T/ait"
ARCH=x86_64 "$T/ait" --appimage-extract-and-run "$A" "$OUT/VideoStudio777-$V-x86_64.AppImage"
(cd "$OUT" && sha256sum ./*.deb ./*.rpm ./*.AppImage > SHA256SUMS && ls -la)
