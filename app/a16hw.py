# SPDX-License-Identifier: MIT
"""Hardware de A16 Control: tablas, validacion y escritura.

Lo usan el ayudante con privilegios y la aplicacion. Solo biblioteca estandar:
el ayudante se ejecuta como root y no debe cargar nada mas.
"""
import fcntl, glob, json, os, re, subprocess, time

MODELO = "GIGABYTE GAMING A16 3WH"
EC = "/sys/devices/platform/a16_ec"
BAT = "/sys/class/power_supply/BAT1"
CARGA = BAT + "/charge_control_end_threshold"
CORRIENTE = "/sys/class/power_supply/ACAD/online"
CLAVE = "/var/lib/shim-signed/mok/MOK.der"          # la clave propia con la que DKMS firma el modulo

MODOS = ("silencioso", "equilibrado", "gaming", "turbo", "personalizado")
NOMBRES = dict(zip(MODOS, ("Silencioso", "Equilibrado", "Gaming", "Turbo", "Personalizado")))
VENTILADORES = {"automatico": "normal", "silencioso": "silent", "refuerzo": "boost", "maximo": "max"}
VENT_NOMBRES = {"automatico": "Automáticos", "silencioso": "Silenciosos",
                "refuerzo": "Refuerzo por temperatura", "maximo": "Al máximo"}
INTERRUPTORES = ("fn_lock", "power_led", "battery_led", "boot_animation")
FUENTES = ("efecto", "modo", "temperatura", "bateria")
# nombre: (codigo, texto, tiene color, tiene velocidad, tiene direccion)
EFECTOS = {"estatico": (1, "Estático", 1, 0, 0), "respiracion": (2, "Respiración", 1, 1, 0), "ola": (3, "Ola", 0, 1, 1),
           "neon": (8, "Neón", 0, 1, 0), "arcoiris": (9, "Arcoíris", 0, 1, 1), "onda": (6, "Onda", 1, 1, 0),
           "marquesina": (5, "Marquesina", 1, 1, 1), "circular": (11, "Circular", 1, 1, 1),
           "rotacion": (13, "Rotación", 1, 1, 1), "lluvia": (10, "Lluvia", 1, 1, 0),
           "fundido": (4, "Fundido al pulsar", 1, 1, 0), "destello": (7, "Destello al pulsar", 1, 1, 0),
           "hedge": (12, "Hedge", 1, 1, 0)}
COLORES_MODO = {"silencioso": "#2E7DFF", "equilibrado": "#FFFFFF", "gaming": "#FF7A00",
                "turbo": "#FF1E3C", "personalizado": "#C83CFF"}


class Fallo(Exception):
    pass


def leer(ruta, defecto=None):
    try:
        with open(ruta) as f:
            return f.read().strip()
    except OSError:
        return defecto


def entero(ruta, div=1):
    try:
        v = int(leer(ruta))
        return v if div == 1 else v / div
    except (TypeError, ValueError):
        return None


def modelo_ok():
    return leer("/sys/class/dmi/id/sys_vendor") == "GIGABYTE" and leer("/sys/class/dmi/id/product_name") == MODELO


def enchufado():
    return leer(CORRIENTE) != "0"


# ------------------------------------------------------------------ ajustes
def _num(v, lo, hi, d):
    return max(lo, min(hi, int(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e9 else d


def _uno(v, validos, d):
    return v if isinstance(v, str) and v in validos else d


def _bool(v, d):
    return v if isinstance(v, bool) else d


def es_color(v):
    return isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v) is not None


def _color(v, d):
    return v.upper() if es_color(v) else d


def _dic(v):
    return v if isinstance(v, dict) else {}


def sanear_perfil(p):
    """Vatios de fabrica de este modelo: nada puede pasar del maximo ni bajar del minimo."""
    p = _dic(p)
    fppt = _num(p.get("fppt"), 30, 80, 80)
    return {"fppt": fppt, "sppt": _num(p.get("sppt"), 30, min(65, fppt), min(65, fppt)),
            "spl": _num(p.get("spl"), 15, 25, 25), "gpu_max": _bool(p.get("gpu_max"), True),
            "ventiladores": _uno(p.get("ventiladores"), VENTILADORES, "automatico"),
            "refuerzo": _num(p.get("refuerzo"), 60, 85, 75)}


def sanear_teclado(k):
    k = _dic(k)
    cm = _dic(k.get("colores_modo"))
    return {"efecto": _uno(k.get("efecto"), EFECTOS, "ola"), "color": _color(k.get("color"), "#00B4FF"),
            "brillo": _num(k.get("brillo"), 0, 100, 100), "velocidad": _num(k.get("velocidad"), 0, 100, 50),
            "direccion": _num(k.get("direccion"), 1, 4, 1), "fuente": _uno(k.get("fuente"), FUENTES, "efecto"),
            "apagar_bateria": _bool(k.get("apagar_bateria"), False),
            "brillo_bateria": _num(k.get("brillo_bateria"), 0, 100, 100),
            "autoapagado": _bool(k.get("autoapagado"), False),
            "colores_modo": {m: _color(cm.get(m), c) for m, c in COLORES_MODO.items()}}


def sanear(d):
    """La parte de los ajustes que toca el hardware, siempre completa y dentro de limites."""
    d = _dic(d)
    return {"modo_ac": _uno(d.get("modo_ac"), MODOS, "equilibrado"),
            "modo_dc": _uno(d.get("modo_dc"), MODOS[:2], "silencioso"),
            "personalizado": sanear_perfil(d.get("personalizado")),
            "energia": _bool(d.get("energia"), True),
            "gpu_auto": _bool(d.get("gpu_auto"), False), "gpu_despierta": _bool(d.get("gpu_despierta"), False),
            "carga": _num(d.get("carga"), 60, 100, 100),
            "teclado": sanear_teclado(d.get("teclado"))}


def receta(a, ac):
    """Que se escribe en cada modo. Los vatios son los de fabrica con la NVIDIA presente."""
    m = a["modo_ac"] if ac else a["modo_dc"]
    p = a["personalizado"]
    return {
        ("silencioso", True): ("silencioso", "eco", (20, 45, 65), 0, "power-saver"),
        ("silencioso", False): ("silencioso", "eco", (15, 30, 30), 0, "power-saver"),
        ("equilibrado", True): ("automatico", "balanced", (25, 65, 80), 1, "balanced"),
        ("equilibrado", False): ("automatico", "balanced", (20, 54, 54), 0, "balanced"),
        # El modo de ventilador "gaming" del firmware deja la CPU en 15 W: se usa el normal
        ("gaming", True): ("automatico", "turbo", (25, 65, 80), 1, "performance"),
        ("turbo", True): ("maximo", "turbo", (25, 65, 80), 1, "performance"),
        ("personalizado", True): (p["ventiladores"], "turbo" if p["gpu_max"] else "balanced",
                                  (p["spl"], p["sppt"], p["fppt"]), int(p["gpu_max"]), "performance"),
    }[m, ac]


# ------------------------------------------------------------------ arranque seguro
def _mokutil(*args):
    try:
        r = subprocess.run(["/usr/bin/mokutil", *args], capture_output=True, text=True, timeout=10, env={"LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout + r.stderr                     # el codigo de salida no distingue los casos


def clave():
    """no-hace-falta | registrada | pendiente | no-registrada | sin-clave | desconocida (no necesita root)"""
    sb = _mokutil("--sb-state")
    if "SecureBoot enabled" not in sb:
        return "no-hace-falta" if "SecureBoot disabled" in sb or "not supported" in sb else "desconocida"
    if not os.path.exists(CLAVE):
        return "sin-clave"
    t = _mokutil("--test-key", CLAVE)
    return ("no-registrada" if "is not enrolled" in t else "pendiente" if "enrollment request" in t
            else "registrada" if "is already" in t else "desconocida")


def falta_modulo():
    e = clave()
    if e == "pendiente":
        return Fallo("la clave MOK está pendiente: reinicia y apruébala en la pantalla azul")
    if e == "no-registrada":
        return Fallo("el arranque seguro bloquea el módulo porque su clave MOK no está registrada (más información: a16ctl clave)")
    return Fallo("hace falta activar el módulo: sudo a16ctl activar-modulo")


# ------------------------------------------------------------------ escritura (root)
def escribir(ruta, valor):
    if not os.path.exists(ruta):
        raise falta_modulo()
    try:
        with open(ruta, "w") as f:
            f.write(str(valor))
    except OSError as e:
        raise Fallo(f"el firmware ha rechazado el cambio ({e.strerror})")


def aplicar_modo(a, ac):
    vent, pot, (spl, sppt, fppt), boost, ppd = receta(a, ac)
    fallo = None
    if a["energia"]:
        r = subprocess.run(["/usr/bin/powerprofilesctl", "set", ppd], capture_output=True, text=True, timeout=10)
        if r.returncode:
            fallo = Fallo("no he podido cambiar el modo de energía de Linux")
    if not os.path.exists(EC + "/fan_mode"):
        raise falta_modulo()
    if vent == "refuerzo":
        escribir(EC + "/boost_temp", a["personalizado"]["refuerzo"])
    escribir(EC + "/fan_mode", VENTILADORES[vent])
    escribir(EC + "/power_mode", pot)
    escribir(EC + "/cpu_limits", f"{spl} {sppt} {fppt}")
    try:
        escribir(EC + "/gpu_boost", boost)
    except Fallo:
        pass                                   # la BIOS solo lo admite con la grafica a la vista
    if fallo:
        raise fallo


def pci_nvidia():
    for d in glob.glob("/sys/bus/pci/devices/*"):
        if leer(d + "/vendor") == "0x10de" and (leer(d + "/class") or "").startswith("0x03"):
            return d
    return None


def aplicar_gpu(a, ac):
    """auto = duerme sola cuando nadie la usa; on = siempre despierta."""
    d = pci_nvidia()
    if d:
        escribir(d + "/power/control", "on" if (ac if a["gpu_auto"] else a["gpu_despierta"]) else "auto")


def aplicar_carga(a):
    if entero(CARGA) != a["carga"]:
        escribir(CARGA, a["carga"])


# ------------------------------------------------------------------ teclado (ITE 8291)
def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def gradiente(v, puntos):
    if v <= puntos[0][0]:
        return puntos[0][1]
    for (a, ca), (b, cb) in zip(puntos, puntos[1:]):
        if v <= b:
            t = (v - a) / (b - a)
            return "#%02X%02X%02X" % tuple(int(x + (y - x) * t) for x, y in zip(rgb(ca), rgb(cb)))
    return puntos[-1][1]


def color_cpu(t):
    return gradiente(t, ((45, "#1E64FF"), (60, "#00D27A"), (75, "#FFC800"), (90, "#FF1E1E")))


def color_bateria(p):
    return gradiente(p, ((15, "#FF1E1E"), (35, "#FF8C00"), (60, "#FFD200"), (85, "#00D27A")))


def resolver_teclado(k, ac, modo, temp=None, bat=None):
    """(efecto, color, brillo %, velocidad, direccion, guardar en el teclado)"""
    br = 0 if not ac and k["apagar_bateria"] else k["brillo"] if ac else min(k["brillo"], k["brillo_bateria"])
    ef, color, guardar = k["efecto"], k["color"], True
    if k["fuente"] == "modo":
        ef, color = ef if ef == "respiracion" else "estatico", k["colores_modo"][modo]
    elif k["fuente"] == "temperatura":
        ef, color, guardar = "estatico", color_cpu(50 if temp is None else temp), False
    elif k["fuente"] == "bateria":
        ef, color, guardar = "estatico", color_bateria(100 if bat is None else bat), False
    return ef, color, br, k["velocidad"], k["direccion"], guardar


class Teclado:
    """Controlador de la luz por informes HID. Protocolo propio del chip, documentado en docs/teclado.md."""

    def __init__(self):
        self.fd = None
        for d in glob.glob("/sys/class/hidraw/hidraw*"):
            try:
                with open(d + "/device/report_descriptor", "rb") as f:
                    desc = f.read(5)
            except OSError:
                continue
            uevent = leer(d + "/device/uevent", "")
            if "0003:00000414:00008105" not in uevent:
                continue
            if desc[:2] == b"\x05\x59":          # LampArray: devolver el mando al chip
                self._lamparray = "/dev/" + os.path.basename(d)
            elif desc == b"\x06\x01\xff\x09\x01":
                self.ruta = "/dev/" + os.path.basename(d)
        if not hasattr(self, "ruta"):
            raise Fallo("no encuentro el controlador de iluminación del teclado")
        try:
            self.fd = os.open(self.ruta, os.O_RDWR | os.O_CLOEXEC)
        except OSError as e:
            raise Fallo(f"no puedo abrir el teclado ({e.strerror})")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        os.close(self.fd)

    def _io(self, b, nr):
        b = bytearray(b)
        for intento in range(3):
            try:
                fcntl.ioctl(self.fd, (3 << 30) | (len(b) << 16) | (0x48 << 8) | nr, b)
                return b
            except OSError as e:
                if intento == 2:
                    raise Fallo(f"el teclado no responde ({e.strerror})")
                time.sleep(0.05)

    def orden(self, cmd, *a):
        b = bytearray(9)
        b[1], b[2:2 + len(a)] = cmd, bytes(a)
        b[8] = 0xFF - (sum(b[1:8]) & 0xFF)
        self._io(b, 6)

    def pregunta(self, cmd):
        self.orden(cmd)
        time.sleep(0.02)
        return self._io(bytes(9), 7)

    def firmware(self):
        r = self.pregunta(0x80)
        return f"{r[2]:02X}{r[3]:02X}"

    def soltar_lamparray(self):
        if hasattr(self, "_lamparray"):
            try:
                fd = os.open(self._lamparray, os.O_RDWR | os.O_CLOEXEC)
                try:
                    fcntl.ioctl(fd, (3 << 30) | (2 << 16) | (0x48 << 8) | 6, bytearray((6, 1)))
                finally:
                    os.close(fd)
            except OSError:
                pass

    def efecto(self, efecto, color, brillo, velocidad, direccion, guardar=True):
        codigo, _, con_color, _, _ = EFECTOS[efecto]
        self.orden(0x14, 0, 1, *(rgb(color) if con_color else (255, 0, 0)))
        self.orden(0x08, 2 if guardar else 0, codigo, max(1, min(11, 11 - velocidad // 10)),
                   brillo // 2, 1, direccion)

    def leer_efecto(self):
        r = self.pregunta(0x88)
        ef = next((n for n, e in EFECTOS.items() if e[0] == r[3]), None)
        return {"efecto": ef, "velocidad": max(0, min(100, (11 - r[4]) * 10)), "brillo": min(100, r[5] * 2),
                "direccion": r[7]}

    def autoapagado(self, si):
        self.orden(0x0A, 1 if si else 0)


def aplicar_teclado(a, ac, temp=None, autoapagado=False):
    k = a["teclado"]
    args = resolver_teclado(k, ac, a["modo_ac"] if ac else a["modo_dc"], temp, entero(BAT + "/capacity"))
    with Teclado() as t:
        t.soltar_lamparray()
        t.efecto(*args)
        if autoapagado:
            t.autoapagado(k["autoapagado"])


def temp_cpu():
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        if leer(h + "/name") == "k10temp":
            return entero(h + "/temp1_input", 1000)
    return None


def cargar_json(texto):
    try:
        d = json.loads(texto)
    except ValueError:
        raise Fallo("ajustes no válidos")
    if not isinstance(d, dict):
        raise Fallo("ajustes no válidos")
    return d
