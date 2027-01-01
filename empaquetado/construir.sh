#!/bin/bash
# Construye el .deb
set -euo pipefail
cd "$(dirname "$0")/.."; V=2.1.0; M=2.0; D=$(mktemp -d); P=$D/p
install -Dm755 app/a16ctl $P/usr/bin/a16ctl
install -Dm755 app/a16-control $P/usr/bin/a16-control
install -Dm644 -t $P/usr/lib/a16-control app/a16*.py
install -Dm644 -t $P/usr/lib/a16-control/iconos app/iconos/*.svg
install -Dm644 app/iconos/LICENSE $P/usr/share/doc/a16-control/LICENCIA-iconos-fluent
install -Dm755 -t $P/usr/libexec/a16-control app/a16-helper app/a16-modulo
install -Dm644 empaquetado/org.a16control.policy -t $P/usr/share/polkit-1/actions
install -Dm644 empaquetado/a16-restaurar.service -t $P/usr/lib/systemd/system
install -Dm644 empaquetado/70-a16-control.rules empaquetado/85-a16-control.rules -t $P/usr/lib/udev/rules.d
install -Dm644 empaquetado/io.github.a16control.A16Control.desktop -t $P/usr/share/applications
install -Dm644 empaquetado/a16-control-clave.desktop -t $P/etc/xdg/autostart
install -Dm644 empaquetado/*.png -t $P/usr/share/icons/hicolor/256x256/apps
install -Dm644 -t $P/usr/src/a16-ec-$M modulo/a16_ec.c modulo/Makefile modulo/dkms.conf
install -Dm644 empaquetado/90_a16-control.gschema.override -t $P/usr/share/glib-2.0/schemas
install -Dm644 README.md LICENSE -t $P/usr/share/doc/a16-control
mkdir -p $P/DEBIAN
echo /etc/xdg/autostart/a16-control-clave.desktop > $P/DEBIAN/conffiles
cat > $P/DEBIAN/control <<C
Package: a16-control
Version: $V
Architecture: all
Maintainer: Thiago <thiagoannes2008-cloud@users.noreply.github.com>
Homepage: https://github.com/thiagoannes2008-cloud/a16-control-linux
Depends: python3, python3-gi, python3-gi-cairo, libnotify-bin, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.7), mokutil, power-profiles-daemon, pkexec, systemd
Recommends: dkms
Section: utils
Priority: optional
Description: Control del GIGABYTE GAMING A16 3WH para Linux
 Modos de rendimiento, ventiladores, grafica NVIDIA, iluminacion del teclado,
 limite de carga, pantalla y suspension, con ventana, bandeja y terminal.
 Alternativa no oficial a GIGABYTE Control Center.
C
cat > $P/DEBIAN/postinst <<'C'
#!/bin/sh
set -e
systemctl daemon-reload || true
udevadm control --reload || true
udevadm trigger --subsystem-match=hidraw --action=change || true
systemctl enable -q a16-restaurar.service || true
# Cerrar la tapa enchufado: bloquear en vez de suspender (solo si no se eligio antes)
[ -e /etc/systemd/logind.conf.d/60-a16-control.conf ] || /usr/libexec/a16-control/a16-helper tapa bloquear || true
# Si el modulo ya estaba puesto, se actualiza con la app
if command -v dkms >/dev/null && [ -n "$(dkms status a16-ec 2>/dev/null)" ]; then
  /usr/libexec/a16-control/a16-modulo actualizar || echo "El módulo no se ha actualizado: sudo a16ctl activar-modulo"
fi
C
cat > $P/DEBIAN/prerm <<'C'
#!/bin/sh
set -e
if [ "$1" = remove ]; then
  /usr/libexec/a16-control/a16-modulo quitar || true
  systemctl disable -q a16-restaurar.service || true
fi
C
cat > $P/DEBIAN/postrm <<'C'
#!/bin/sh
set -e
[ "$1" != purge ] || rm -rf /var/lib/a16-control /etc/systemd/logind.conf.d/60-a16-control.conf
systemctl daemon-reload || true
C
chmod 755 $P/DEBIAN/p*; chmod -R u=rwX,go=rX $P
dpkg-deb --root-owner-group -b $P "a16-control_${V}_all.deb"
