# Módulo `a16_ec`

Habla con la BIOS por la misma interfaz ACPI‑WMI que documenta la versión de Windows
([docs/wmi.md](https://github.com/thiagoannes2008-cloud/a16-control/blob/main/docs/wmi.md)). Solo se carga si el equipo se identifica
exactamente como `GIGABYTE` / `GIGABYTE GAMING A16 3WH`, y nunca escribe en el EC directamente.

Con el arranque seguro activado solo carga si la clave MOK que lo firma está registrada
([explicación](../README.md#arranque-seguro-y-clave-mok)); si no, `modprobe` responde `Key was rejected by service`.

## Archivos

En `/sys/devices/platform/a16_ec/`:

| Archivo | Valores | |
|---|---|---|
| `fan_mode` | `normal` `silent` `gaming` `max` `boost` | Modo de ventiladores |
| `boost_temp` | 60–85 | En `boost`: °C a partir de los que se ponen al máximo |
| `fan_duty` | (lectura) | % pedido por el firmware |
| `power_mode` | `eco` `balanced` `turbo` `max` | Reparto de potencia con la NVIDIA |
| `cpu_limits` | `SPL sPPT fPPT` en W | 15–25, 30–80 (≤ fPPT), 30–80. La BIOS no deja leerlos: muestra lo último escrito |
| `gpu_boost` | 0/1 (escritura) | Potencia alta de la dGPU |
| `mux` | (lectura) | 0 híbrido, 1 solo dGPU |
| `fn_lock` `power_led` `battery_led` `boot_animation` | 0/1 | Ajustes de la BIOS |

Además, `hwmon` (`a16_ec`: `fan1/2_input`, `temp1/2_input`) y `/sys/class/power_supply/BAT1/charge_control_end_threshold` (60–100).

## Seguridad

- El módulo vigila la temperatura cada 2 s en `silent` y `boost`. Si los ventiladores se paran con 55 °C o más, vuelve a `normal`.
- Al pasar a `silent` espera a que los ventiladores hayan bajado: si se cambia de golpe desde el máximo, este firmware puede **pararlos** varios segundos.
- Al suspender, apagar o descargar el módulo, los ventiladores vuelven a `normal`.

## Lo que se ha medido en un A16 3WH (BIOS FB07)

| | |
|---|---|
| `fan_mode=gaming` | La CPU se queda en unos 15 W, aunque se escriban límites mayores. Con `normal`, unos 62 W sostenidos |
| `cpu_limits` | Funciona: 30 → 30 W, 45 → 45 W, 54 → 54 W, 65 → 62 W |
| Límite de la RTX 5070 | `eco` 50 W, `balanced` 55 W, `turbo` 70–75 W |
| `fan_mode=max` | 5950–6250 rpm. El porcentaje fijo que se pida se ignora: siempre va al 100 % |
| Curva por puntos | El controlador acepta las órdenes, pero los puntos se leen como 0 y el ventilador se queda al 22 %. **No se ofrece** |
| Límite de carga | Al 80 % la corriente de carga baja a 0 mA |

## Teclado

La iluminación no pasa por el módulo: la app habla con el controlador ITE 8291 por `hidraw`, con el protocolo descrito en
[docs/teclado.md](https://github.com/thiagoannes2008-cloud/a16-control/blob/main/docs/teclado.md) de la versión de Windows.
La regla udev solo da acceso a las interfaces de iluminación (3 y 4), que no ven las pulsaciones.
