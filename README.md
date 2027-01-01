<p align="center"><img src="docs/img/logo.png" width="160" alt="Logo de A16 Control"></p>

# A16 Control para Linux

**Alternativa ligera y no oficial a GIGABYTE Control Center** para el portátil **GIGABYTE GAMING A16 3WH**, ahora en Linux.
Es la versión para Linux de [A16 Control](https://github.com/thiagoannes2008-cloud/a16-control) (Windows): mismas páginas, mismo aspecto,
panel rápido en la bandeja y, además, control desde la terminal.

> 🇬🇧 *Unofficial, lightweight GIGABYTE Control Center replacement for the GIGABYTE GAMING A16 3WH laptop on Linux:
> performance modes, fans, CPU/GPU power, keyboard RGB (ITE 8291), charge limit, refresh rate. GTK 4 + a small kernel module.
> Spanish UI. See [docs/modulo.md](docs/modulo.md) for the sysfs interface.*

![Inicio](docs/img/inicio.png)

## Funciones

| | |
|---|---|
| **Rendimiento** | Silencioso, Equilibrado, Gaming, Turbo y Personalizado, con un modo para enchufado y otro para batería. Cada modo ajusta los ventiladores, los vatios de la CPU y de la gráfica y el modo de energía de Linux. Cambia solo al enchufar o desenchufar, **aunque la app esté cerrada**. |
| **Perfiles personalizados** | Vatios de la CPU, potencia de la gráfica y ventiladores (automáticos, silenciosos, al máximo o **refuerzo al llegar a la temperatura que elijas**). Con márgenes que no se pueden saltar: CPU de 30 a 80 W. |
| **Gráfica NVIDIA** | En Linux se apaga sola (sin corriente) cuando nadie la usa. Puedes dejarla siempre despierta o automática según la corriente, y ver qué programas la tienen abierta. |
| **Teclado** | 13 efectos de hardware, cualquier color RGB, brillo, velocidad, dirección y perfiles guardados. El color puede ir **según el modo**, **la temperatura de la CPU** o **la batería**. |
| **Batería** | Límite de carga (60–100 %), salud, capacidad, ciclos y consumo. |
| **Pantalla** | 60 / 165 Hz, a mano o según la corriente, y brillo. |
| **Sistema** | Fn Lock, LEDs, animación de arranque y **suspensión**: cuándo se duerme con corriente y con batería, bloqueo de pantalla y tapa. |
| **Extras** | Panel rápido e icono en la bandeja, avisos, atajos (`Ctrl+Alt+M/G/K`), tema y color de acento, exportar e importar, diagnóstico, aviso de versiones nuevas y `a16ctl` para la terminal. |

<p>
  <img src="docs/img/teclado.png" width="49%" alt="Teclado" />
  <img src="docs/img/rendimiento.png" width="49%" alt="Rendimiento" />
</p>
<p>
  <img src="docs/img/grafica.png" width="49%" alt="Gráfica" />
  <img src="docs/img/bandeja.png" width="25%" alt="Panel de la bandeja" />
</p>

## Instalación

Probado en **Ubuntu 26.04** (GNOME, Wayland). Solo para el modelo **A16 3WH**: en otros, el módulo y el ayudante se niegan a escribir nada.

1. Descarga el `.deb` de la [última versión](../../releases/latest) e instálalo:
   ```bash
   sudo apt install ./a16-control_*_all.deb
   ```
2. Activa el módulo del kernel (ventiladores, vatios, límite de carga y ajustes de la BIOS):
   ```bash
   sudo a16ctl activar-modulo
   ```
   Si tienes el **arranque seguro** activado, te pedirá una contraseña de un solo uso. Al reiniciar saldrá **una vez** una pantalla azul:
   *Enroll MOK › Continue › Yes › esa contraseña › Reboot*.
3. Abre **A16 Control**. En **Sistema** puedes activar que se abra al iniciar sesión.

Si ya no se detecta la clave, la app lo avisa: ver [Arranque seguro y clave MOK](#arranque-seguro-y-clave-mok).

Sin el paso 2 también funcionan el teclado, la pantalla, la suspensión, la gráfica y los sensores básicos.

Al instalar se ponen estos valores de suspensión por defecto (se cambian en **Sistema**): nunca con corriente, a los 15 min con batería, y cerrar
la tapa enchufado solo bloquea.

Para quitarlo: `sudo apt purge a16-control` (retira también el módulo y deja los ventiladores en automático).

## Arranque seguro y clave MOK

Con el **arranque seguro** (Secure Boot) activado, Ubuntu solo carga módulos del kernel firmados con una clave en la que confía. El módulo
`a16_ec` se compila en tu equipo y se firma con una clave propia, la **clave MOK** (*Machine Owner Key*), que apruebas una vez en la pantalla azul.

**Si la clave no está registrada, el módulo no carga** y no se pueden cambiar los ventiladores, los vatios, el límite de carga ni los ajustes de la BIOS.
El teclado, la pantalla, la suspensión y la gráfica siguen funcionando.

Desde la versión 2.1.0, A16 Control lo detecta y avisa:

- **En Ubuntu:** una notificación al iniciar sesión, aunque la app esté cerrada. Se quita en *Ajustes › Avisar si falta la clave MOK*.
- **En la app:** el error «no se detecta la clave MOK» en Inicio, con los pasos para arreglarlo.
- **En la terminal:** `a16ctl clave` muestra el estado y termina con error si el módulo no funciona.

Para registrarla (o volver a hacerlo): `sudo a16ctl activar-modulo`, reinicia y elige *Enroll MOK › Continue › Yes › tu contraseña › Reboot*.
Actualizar la app nunca registra la clave por su cuenta.

### Fortnite y Easy Anti-Cheat

Fortnite en Linux exige el arranque seguro y **no admite claves MOK propias**. Con la de A16 Control registrada no arranca y muestra el error 206:

> This game does not recognize a Machine Owner Key (MOK) enrolled on this system. Remove it.

Por eso **no se pueden usar a la vez** Fortnite en Linux y las funciones del módulo. Si prefieres Fortnite, quita la clave y reinicia:

```bash
sudo mokutil --delete /var/lib/shim-signed/mok/MOK.der   # pide una contraseña de un solo uso
```

En la pantalla azul: *Delete MOK › Continue › Yes › esa contraseña › Reboot*. Si usas BitLocker en Windows, ten a mano la clave de recuperación.
El archivo de la clave no se borra, así que puedes volver a registrarla cuando quieras.

## Terminal

```bash
a16ctl estado                    # todo de un vistazo (--json para scripts)
a16ctl modo turbo                # silencioso, equilibrado, gaming, turbo, personalizado
a16ctl modo --bateria equilibrado
a16ctl siguiente                 # el de Ctrl+Alt+M
a16ctl teclado ola               # un efecto, un color o RRGGBB, y brillo opcional
a16ctl teclado 00c8ff 60
a16ctl nvidia dormir             # despierta, auto, alternar, programas
a16ctl carga 80
a16ctl hz 60
a16ctl suspension --bateria 15 --corriente nunca
a16ctl clave                     # comprueba la clave MOK del arranque seguro
a16ctl diagnostico
```

## Diferencias con la versión de Windows

- **Curva de ventiladores:** no está. En este portátil el controlador acepta los puntos pero no los guarda (se leen como 0 y el ventilador no los sigue).
  En su lugar está el **refuerzo por temperatura**, que vigila el propio módulo.
- **Modo Gaming:** usa los ventiladores automáticos normales. El modo de ventilador «gaming» del firmware deja la CPU en unos 15 W en este equipo.
- **Turbo:** los ventiladores van al 100 % (unas 6000 rpm); el firmware no respeta otros porcentajes fijos.
- **Gráfica:** no se «desconecta»; se duerme sola, que gasta lo mismo que apagada, y despierta cuando un programa la pide.
- **Límite de vatios de la RTX a mano:** el driver de NVIDIA para Linux no lo permite en este portátil. Los modos sí cambian su potencia.
- **MUX:** solo se muestra. Cámbialo desde Windows o la BIOS.
- **Aviso en pantalla (OSD):** se usan las notificaciones del sistema.

Los detalles y las medidas están en [docs/modulo.md](docs/modulo.md).

## Cómo está hecho

| Carpeta | Contenido |
|---|---|
| `app/` | Interfaz GTK 4 / libadwaita en Python, `a16ctl` y el ayudante con privilegios (lista cerrada de acciones validadas, vía polkit) |
| `modulo/` | Módulo del kernel `a16_ec` (DKMS): habla con la BIOS por ACPI‑WMI y expone sysfs y hwmon |
| `empaquetado/` | Servicio que repone los ajustes al arrancar, al despertar y al cambiar de corriente; reglas udev; `construir.sh` genera el `.deb` |
| `pruebas/` | Pruebas que pulsan la ventana real y comprueban el hardware |

```bash
./empaquetado/construir.sh                                   # crea el .deb
pruebas/virtual.sh python3 pruebas/controles.py modos        # también: teclado, resto
python3 pruebas/clave.py                                     # detección de la clave MOK (no toca el equipo)
```

La app dibuja siempre con la gráfica integrada, para no despertar la NVIDIA. Configuración y registro: `~/.config/a16-control/`.

## Aviso legal

Proyecto **no oficial**, sin ninguna relación con GIGABYTE Technology. «GIGABYTE», «AORUS» y «GIGABYTE Control Center» son marcas de sus propietarios.
No se incluye ni se redistribuye código ni archivos de GIGABYTE. Se distribuye **sin garantía**: úsalo bajo tu responsabilidad.

Licencia [MIT](LICENSE), salvo el módulo del kernel (`modulo/`), que es [GPL‑2.0 o posterior](modulo/LICENSE). Los iconos de `app/iconos` son
[Fluent UI System Icons](https://github.com/microsoft/fluentui-system-icons) de Microsoft ([MIT](app/iconos/LICENSE)).
