# SPDX-License-Identifier: MIT
"""Ajustes, lecturas y controles de A16 Control (comun a la ventana y a la terminal)."""
import copy, glob, json, os, re, signal, subprocess, time, uuid

import gi
from gi.repository import Gio, GLib

import a16hw as hw
from a16hw import BAT, EC, Fallo, entero, leer

VERSION = "2.1.0"
REPO = "thiagoannes2008-cloud/a16-control-linux"
REPO_WINDOWS = "thiagoannes2008-cloud/a16-control"
HELPER = "/usr/libexec/a16-control/a16-helper"
DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "a16-control")
RUTA = DIR + "/ajustes.json"
REGISTRO = DIR + "/registro.txt"
ACENTO = "#1FB6FF"
DESCRIPCIONES = {
    "silencioso": "Ventiladores al mínimo y CPU contenida. Ideal para clase, series o batería.",
    "equilibrado": "El punto medio para el día a día.",
    "gaming": "Más vatios para la NVIDIA y la CPU, con ventiladores automáticos.",
    "turbo": "Todo al máximo: ventiladores fijos al 100\u00a0%.",
    "personalizado": "Tus vatios y tus ventiladores (abajo)."}


def registrar(texto):
    """Registro corto para el diagnostico; nunca pasa de unos 200 KB."""
    try:
        os.makedirs(DIR, exist_ok=True)
        if os.path.exists(REGISTRO) and os.path.getsize(REGISTRO) > 200_000:
            os.replace(REGISTRO, REGISTRO + ".1")
        with open(REGISTRO, "a") as f:
            f.write(GLib.DateTime.new_now_local().format("%F %T ") + texto + "\n")
    except OSError:
        pass


def orden(*args, t=15, entrada=None):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=t, input=entrada,
                           env={**os.environ, "LC_ALL": "C.UTF-8"})
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Fallo(str(e))
    if r.returncode:
        raise Fallo((r.stderr or r.stdout).strip().removeprefix("Error: ") or f"fallo {args[0]}")
    return r.stdout.strip()


def ayudante(*args, entrada=None):
    base = [HELPER] if os.geteuid() == 0 else ["pkexec", HELPER]
    return orden(*base, *args, t=60, entrada=entrada)


# ----------------------------------------------------------------- ajustes
def perfil_nuevo(nombre="Mi perfil"):
    return {"id": uuid.uuid4().hex, "nombre": nombre, **hw.sanear_perfil({})}


def sanear(d):
    """Ajustes completos de la aplicacion: los del hardware y los de la interfaz."""
    d = hw._dic(d)
    a = hw.sanear({**d, "gpu_auto": d.get("gpu_auto"), "personalizado": None})
    k, t = hw._dic(d.get("teclado")), a["teclado"]
    t["conocido"] = hw._bool(k.get("conocido"), False)
    t["recientes"] = [c.upper() for c in (k.get("recientes") or []) if hw.es_color(c)][:8] if isinstance(k.get("recientes"), list) else []
    t["perfiles"] = [{"nombre": str(p.get("nombre") or "Perfil")[:60],
                      **{x: v for x, v in hw.sanear_teclado(p).items() if x in ("efecto", "color", "brillo", "velocidad", "direccion")}}
                     for p in (k.get("perfiles") if isinstance(k.get("perfiles"), list) else []) if isinstance(p, dict)][:40]
    a["perfiles"] = [{"id": str(p.get("id") or uuid.uuid4().hex)[:64], "nombre": (str(p.get("nombre") or "").strip() or "Mi perfil")[:60],
                      **hw.sanear_perfil(p)}
                     for p in (d.get("perfiles") if isinstance(d.get("perfiles"), list) else []) if isinstance(p, dict)][:40]
    ids = [p["id"] for p in a["perfiles"]]
    a["perfil_activo"] = d.get("perfil_activo") if d.get("perfil_activo") in ids else (ids[0] if ids else None)
    for c, v in (("avisar", True), ("avisar_clave", True), ("hz_auto", False), ("buscar_version", True)):
        a[c] = hw._bool(d.get(c), v)
    a["hz_ac"], a["hz_dc"] = hw._num(d.get("hz_ac"), 0, 500, 0), hw._num(d.get("hz_dc"), 0, 500, 60)
    a["tema"] = hw._uno(d.get("tema"), ("sistema", "oscuro", "claro"), "oscuro")
    a["acento"] = d.get("acento") if d.get("acento") == "sistema" else hw._color(d.get("acento"), ACENTO)
    a["ultima_busqueda"] = hw._num(d.get("ultima_busqueda"), 0, 1 << 40, 0)
    a["ventana"] = [hw._num(x, 0, 9999, 0) for x in d["ventana"]][:2] if isinstance(d.get("ventana"), list) and len(d["ventana"]) == 2 else None
    a["lateral"] = hw._bool(d.get("lateral"), True)
    activo = perfil_activo(a)
    a["personalizado"] = hw.sanear_perfil(activo)
    return a


def perfil_activo(a):
    return next((p for p in a["perfiles"] if p["id"] == a["perfil_activo"]), None) or (a["perfiles"][0] if a["perfiles"] else {})


def asegura_perfil(a):
    """Personalizado sin perfiles: se crea uno con los valores de fabrica."""
    if not a["perfiles"]:
        a["perfiles"].append(perfil_nuevo())
        a["perfil_activo"] = a["perfiles"][0]["id"]


def cargar():
    """Ajustes guardados. La primera vez parte de lo que ya tenia el equipo."""
    texto = leer(RUTA)
    if texto is not None:
        try:
            return sanear(json.loads(texto))
        except ValueError:
            try:
                os.replace(RUTA, RUTA + ".corrupto")
            except OSError:
                pass
            registrar("ajustes.json no se podía leer: copia en ajustes.json.corrupto")
    try:
        d = json.loads(leer("/var/lib/a16-control/estado.json", "{}"))
    except ValueError:
        d = {}
    if "modo_ac" not in d:                                 # version 1.x
        viejo = {"silencioso": "silencioso", "gaming": "gaming"}.get(d.get("ventilador")) or \
            {"eco": "silencioso", "turbo": "gaming"}.get(d.get("potencia"), "equilibrado")
        color = d.get("teclado")
        d = {"modo_ac": viejo, "carga": int(d["carga"]) if str(d.get("carga", "")).isdigit() else entero(hw.CARGA) or 100}
        if isinstance(color, str) and re.fullmatch("[0-9a-f]{6}", color):
            d["teclado"] = {"efecto": "estatico", "color": "#" + color, "conocido": True}
    a = sanear(d)
    if not a["teclado"]["conocido"]:
        try:
            with hw.Teclado() as t:
                a["teclado"].update({x: v for x, v in t.leer_efecto().items() if v is not None})
            a["teclado"]["conocido"] = True
            a = sanear(a)
        except Fallo:
            pass
    return a


def guardar(a):
    os.makedirs(DIR, exist_ok=True)
    tmp = f"{RUTA}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(a, f, ensure_ascii=False, indent=1)
    os.replace(tmp, RUTA)


def aplicar(a, forzar=False):
    """Guarda y manda al ayudante la parte del hardware (menos la luz, que no necesita root)."""
    a["personalizado"] = hw.sanear_perfil(perfil_activo(a))
    guardar(a)
    registrar(f"Modo {a['modo_ac']}/{a['modo_dc']} · carga {a['carga']} %")
    ayudante("configurar", entrada=json.dumps({**hw.sanear(a), "forzar": forzar}))


def sincronizado(a):
    """True si lo que se repone al arrancar coincide con los ajustes del usuario."""
    try:
        return json.loads(leer("/var/lib/a16-control/estado.json", "")) == hw.sanear(a)
    except ValueError:
        return False


def aplicar_teclado(a, temp=None, autoapagado=False):
    hw.aplicar_teclado(a, hw.enchufado(), temp, autoapagado)


def modo_actual(a):
    return a["modo_ac"] if hw.enchufado() else a["modo_dc"]


def siguiente_modo(a):
    """Pasa al siguiente modo permitido y devuelve su nombre."""
    ac = hw.enchufado()
    lista = list(hw.MODOS if a["perfiles"] else hw.MODOS[:4]) if ac else list(hw.MODOS[:2])
    c = "modo_ac" if ac else "modo_dc"
    a[c] = lista[(lista.index(a[c]) + 1) % len(lista)]
    return a[c]


# ---------------------------------------------------------------- lecturas
def hwmon():
    return {leer(h + "/name"): h for h in sorted(glob.glob("/sys/class/hwmon/hwmon*"), reverse=True)}


_ultima = {"t": 0.0, "d": None}


def nvidia(consultar=True):
    """Sin despertar la grafica: si esta dormida no se le pregunta nada, y si esta
    despierta pero ociosa se le pregunta cada 30 s, para que pueda dormirse."""
    d = hw.pci_nvidia()
    if not d:
        return {"estado": "ausente"}
    if not os.path.exists(d + "/driver") or os.path.basename(os.path.realpath(d + "/driver")) != "nvidia":
        return {"estado": "sin-driver"}
    if leer(d + "/power/runtime_status") == "suspended":
        _ultima["d"] = None
        return {"estado": "dormida"}
    if not consultar:
        return {"estado": "activa"}
    u = _ultima["d"]
    if u and not u["uso"] and time.monotonic() - _ultima["t"] < 30 and leer(d + "/power/control") == "auto":
        return dict(u)
    try:
        t, w, u, lim = (x.strip() for x in orden("nvidia-smi", "--query-gpu=temperature.gpu,power.draw,utilization.gpu,enforced.power.limit",
                                                 "--format=csv,noheader,nounits", t=5).split(","))

        def n(x):
            try:
                return float(x)
            except ValueError:
                return None
        _ultima.update(t=time.monotonic(), d={"estado": "activa", "temp": n(t), "vatios": n(w), "uso": n(u), "limite": n(lim)})
        return dict(_ultima["d"])
    except (Fallo, ValueError):
        return {"estado": "activa"}


GPU_TEXTO = {"ausente": "No encontrada", "sin-driver": "Driver sin activar: reinicia", "dormida": "Dormida · ahorrando batería",
             "activa": "Despierta · modo híbrido"}


def nombre_nvidia():
    d = hw.pci_nvidia()
    t = leer(f"/proc/driver/nvidia/gpus/{os.path.basename(d)}/information", "") if d else ""
    m = re.search(r"^Model:\s*(.+)$", t, re.M)
    return (m[1].replace(" GPU", "") if m and "Unknown" not in m[1] else "NVIDIA GeForce RTX 5070 Laptop")


def programas_nvidia():
    """[(pid, nombre, se puede cerrar)] mirando quien la tiene abierta; no la despierta."""
    d = hw.pci_nvidia()
    nodos = set(glob.glob("/dev/nvidia[0-9]*"))
    sal = []
    for p in glob.glob("/proc/[0-9]*"):
        try:
            if not any(os.readlink(f) in nodos for f in glob.glob(p + "/fd/*")):
                continue
            pid, nombre = int(p[6:]), leer(p + "/comm", "?")
            exe = os.path.basename((leer(p + "/cmdline") or "").split("\0")[0].split(" ")[0]) or nombre
        except OSError:
            continue
        sal.append((pid, exe if exe.startswith(nombre) else nombre,
                    nombre not in ("gnome-shell", "Xwayland", "gdm-x-session", "mutter-x11-fram") and pid != os.getpid()))
    return sorted(sal, key=lambda x: x[1].lower()) if d else []


def cerrar(pid):
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError as e:
        raise Fallo(f"no he podido cerrarlo ({e.strerror})")


def sensores(gpu=True):
    h = hwmon()
    ec, amd = h.get("a16_ec", "/nada"), h.get("amdgpu", "/nada")
    frec = [int(x) for x in map(leer, glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")) if x]
    return {"cpu_temp": entero(h.get("k10temp", "/nada") + "/temp1_input", 1000),
            "cpu_mhz": round(sum(frec) / len(frec) / 1000) if frec else None,
            "chip_vatios": entero(amd + "/power1_input", 1e6), "igpu_temp": entero(amd + "/temp1_input", 1000),
            "ssd_temp": entero(h.get("nvme", "/nada") + "/temp1_input", 1000),
            "rpm": [entero(ec + "/fan1_input"), entero(ec + "/fan2_input")] if "a16_ec" in h else None,
            "nvidia": nvidia(gpu)}


def bateria():
    lleno, diseno = entero(BAT + "/charge_full"), entero(BAT + "/charge_full_design")
    ma, mv, vd = entero(BAT + "/current_now"), entero(BAT + "/voltage_now"), entero(BAT + "/voltage_min_design")
    estado = leer(BAT + "/status")
    w = (ma or 0) * (mv or 0) / 1e12
    return {"porcentaje": entero(BAT + "/capacity"), "estado": estado, "ciclos": entero(BAT + "/cycle_count"),
            "salud": min(100, round(100 * lleno / diseno)) if lleno and diseno else None,
            "wh": [round(x * (vd or 15.4e6) / 1e12, 1) for x in (lleno, diseno)] if lleno and diseno else None,
            "vatios": -w if estado == "Discharging" else w if estado == "Charging" else 0.0,
            "enchufado": hw.enchufado(), "limite": entero(hw.CARGA)}


def duracion(seg):
    h, m = int(seg // 3600), int(seg % 3600 // 60)
    return f"{h} h {m:02d} min" if h else f"{max(1, m)} min"


def textos_bateria(b, limite):
    """(vatios, tiempo) con las mismas frases que la version de Windows."""
    w, p, lleno = b["vatios"], b["porcentaje"], (b["wh"] or [0])[0]
    num = f"{abs(w):.1f}".replace(".", ",")
    vat = (f"+{num} W cargando" if w > 0 else f"{num} W de consumo") if abs(w) >= 0.5 else "Enchufado" if b["enchufado"] else ""
    if p is None:
        return vat, ""
    if not b["enchufado"]:
        return vat, f"Quedan {duracion(p / 100 * lleno / -w * 3600)}" if w < -0.5 and lleno else ""
    if p >= limite:
        return vat, f"Se mantiene en el {limite} % para cuidar la batería" if limite < 100 else "Carga completa"
    if w > 1 and lleno:
        h = (limite - p) / 100 * lleno / w
        if h <= 12:
            return vat, f"Al {limite} % en unos {duracion(h * 3600)}" if limite < 100 else f"Llena en unos {duracion(h * 3600)}"
    return vat, f"Cargando hasta el {limite} %" if limite < 100 else "Cargando"


def equipo():
    return f"{leer('/sys/class/dmi/id/product_name', '?')} · BIOS {leer('/sys/class/dmi/id/bios_version', '?')}"


def modulo():
    """activo | falta-clave | no-carga | no-instalado"""
    if os.path.exists(EC + "/cpu_limits"):
        return "activo"
    try:
        orden("modinfo", "a16_ec")
    except Fallo:
        return "no-instalado"
    return "falta-clave" if hw.clave() in ("no-registrada", "pendiente", "sin-clave") else "no-carga"


SIN_MODULO = "No se pueden cambiar los ventiladores, los vatios, el límite de carga ni los ajustes de la BIOS."
NOTA_ANTICHEAT = ("Ojo si juegas: Fortnite (Easy Anti-Cheat) no arranca en Linux con una clave MOK propia registrada (error 206). "
                  "Mientras juegues a Fortnite en Linux, no la registres.")


def problema(m=None):
    """Por que no esta el modulo: (titulo, explicacion), o None si funciona."""
    m = m or modulo()
    if m == "activo":
        return None
    if m == "no-instalado":
        return "Falta activar el módulo del kernel", SIN_MODULO
    if m == "no-carga":
        return "Error: el módulo del kernel no carga", SIN_MODULO + " No parece un problema de la clave MOK. Para ver la causa: sudo modprobe a16_ec"
    if hw.clave() == "pendiente":
        return "Falta aprobar la clave MOK", SIN_MODULO + " Reinicia y, en la pantalla azul, elige Enroll MOK › Continue › Yes › tu contraseña › Reboot."
    return "Error: no se detecta la clave MOK", SIN_MODULO + " El arranque seguro bloquea el módulo porque su clave no está registrada."


def interruptor(cual):
    return {"1": True, "0": False}.get(leer(f"{EC}/{cual}"))


def pon_interruptor(cual, si):
    ayudante("interruptor", cual, "1" if si else "0")
    return interruptor(cual)


def mux():
    return {"0": "hibrido", "1": "dgpu"}.get(leer(EC + "/mux"))


def diagnostico(a):
    """Informe para pegar en una incidencia: sin nombres, rutas personales ni numeros de serie."""
    s, b = sensores(), bateria()
    try:
        h = "{} de {}".format(*hz())
    except Fallo as e:
        h = str(e)
    try:
        with hw.Teclado() as t:
            tec = f"ITE {t.ruta} firmware {t.firmware()} · {t.leer_efecto()}"
    except Fallo as e:
        tec = str(e)
    ec = "\n".join(f"  {os.path.basename(f):<16}{leer(f, '—')}" for f in sorted(glob.glob(EC + "/*"))
                   if os.path.isfile(f) and os.path.basename(f) not in ("uevent", "modalias", "driver_override", "gpu_boost"))
    reg = "\n".join((leer(REGISTRO) or "").splitlines()[-40:]).replace(os.path.expanduser("~"), "~")
    so = re.search(r'PRETTY_NAME="(.+)"', leer("/etc/os-release", "")) or ["", "?"]
    return f"""A16 Control para Linux {VERSION} · diagnóstico
Equipo: {equipo()} · {so[1]} · kernel {os.uname().release}
Módulo a16_ec: {modulo()} {leer('/sys/module/a16_ec/version', '')}
Clave MOK: {hw.clave()}
Corriente: {'enchufado' if b['enchufado'] else 'batería'} · {b['porcentaje']} % · límite {b['limite']} %
NVIDIA: {s['nvidia']} · MUX {mux()}
Usan la NVIDIA: {', '.join(f'{n} ({p})' for p, n, _ in programas_nvidia()) or 'nadie'}
CPU {s['cpu_temp']} °C · chip {s['chip_vatios']} W · ventiladores {s['rpm']}
Pantalla: {h} Hz · brillo {brillo()} %
Teclado: {tec}
Batería: salud {b['salud']} % · {b['ciclos']} ciclos · {b['wh']} Wh
Modos: AC={a['modo_ac']} batería={a['modo_dc']} · luz {a['teclado']['fuente']}/{a['teclado']['efecto']}

Valores del módulo:
{ec or '  (no disponible)'}

Últimas líneas del registro:
{reg}"""


# ---------------------------------------------------------------- pantalla
def retro():
    """La luz real del panel es la de la tarjeta que tiene el eDP."""
    d = sorted(glob.glob("/sys/class/drm/card*-eDP-*/amdgpu_bl*")) or sorted(glob.glob("/sys/class/backlight/amdgpu_bl*"))
    return d[0] if d else None


def brillo():
    d = retro()
    if not d:
        return None
    return round(100 * entero(d + "/brightness") / entero(d + "/max_brightness"))


def pon_brillo(pct):
    d = retro()
    if not d:
        raise Fallo("no encuentro el control de brillo de la pantalla")
    pct = max(5, min(100, int(pct)))          # nunca a oscuras
    val = int(entero(d + "/max_brightness") * pct / 100)
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
    try:
        bus.call_sync("org.freedesktop.login1", "/org/freedesktop/login1/session/auto",
                      "org.freedesktop.login1.Session", "SetBrightness",
                      GLib.Variant("(ssu)", ("backlight", os.path.basename(d), val)),
                      None, Gio.DBusCallFlags.NONE, 5000, None)
    except GLib.Error as e:
        raise Fallo(e.message)


def _mutter(metodo, args=None):
    try:
        return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
            "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
            "org.gnome.Mutter.DisplayConfig", metodo, args, None,
            Gio.DBusCallFlags.NONE, 10000, None)
    except GLib.Error as e:
        raise Fallo(e.message)


def _panel():
    serie, monitores, logicos, props = _mutter("GetCurrentState").unpack()
    for m in monitores:
        if m[2].get("is-builtin"):
            act = next((x for x in m[1] if x[6].get("is-current")), None)
            return serie, monitores, logicos, props, m, act
    raise Fallo("la pantalla del portatil no esta activa")


def hz():
    """(actual, [disponibles]) a la resolucion en uso."""
    *_, m, act = _panel()
    if not act:
        raise Fallo("la pantalla del portatil esta apagada")
    return round(act[3]), sorted({round(x[3]) for x in m[1] if x[1:3] == act[1:3]})


def pon_hz(valor, metodo=2):
    """metodo 2 = permanente (GNOME pide confirmar); 1 = hasta cerrar sesion."""
    serie, monitores, logicos, props, panel, act = _panel()
    if not act:
        raise Fallo("la pantalla del portatil esta apagada")
    vrr = act[6].get("refresh-rate-mode")
    cand = [x for x in panel[1] if x[1:3] == act[1:3] and round(x[3]) == valor]
    if not cand:
        raise Fallo("frecuencia no disponible a esta resolucion")
    nuevo = next((x for x in cand if x[6].get("refresh-rate-mode") == vrr), cand[0])
    actuales = {m[0][0]: next((x[0] for x in m[1] if x[6].get("is-current")), None) for m in monitores}
    actuales[panel[0][0]] = nuevo[0]
    conf = [(x, y, esc, tr, prim, [(s[0], actuales[s[0]], {}) for s in specs])
            for x, y, esc, tr, prim, specs, _ in logicos]
    extra = {}
    if "layout-mode" in props and props.get("supports-changing-layout-mode"):
        extra["layout-mode"] = GLib.Variant("u", props["layout-mode"])
    _mutter("ApplyMonitorsConfig", GLib.Variant("(uua(iiduba(ssa{sv}))a{sv})", (serie, metodo, conf, extra)))


# -------------------------------------------------------------- suspension
ENERGIA, SESION = "org.gnome.settings-daemon.plugins.power", "org.gnome.desktop.session"


def suspension():
    """Minutos (0 = nunca) y accion de la tapa con corriente, tal y como estan en el sistema."""
    g, s = Gio.Settings.new(ENERGIA), Gio.Settings.new(SESION)

    def minutos(x):
        t = g.get_int(f"sleep-inactive-{x}-timeout")
        return 0 if g.get_string(f"sleep-inactive-{x}-type") == "nothing" else -(-t // 60)
    try:
        v = Gio.bus_get_sync(Gio.BusType.SYSTEM).call_sync(
            "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.DBus.Properties", "GetAll",
            GLib.Variant("(s)", ("org.freedesktop.login1.Manager",)), None, Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
        t = v.get("HandleLidSwitchExternalPower") or v.get("HandleLidSwitch")
    except GLib.Error:
        t = None
    return {"corriente": minutos("ac"), "bateria": minutos("battery"),
            "pantalla": -(-s.get_uint("idle-delay") // 60),
            "tapa": {"lock": "bloquear", "suspend": "suspender"}.get(t, t)}


def pon_suspension(corriente=None, bateria=None, pantalla=None, tapa=None):
    g = Gio.Settings.new(ENERGIA)
    for x, m in (("ac", corriente), ("battery", bateria)):
        if m is not None:
            g.set_int(f"sleep-inactive-{x}-timeout", m * 60)
            g.set_string(f"sleep-inactive-{x}-type", "suspend" if m else "nothing")
    if pantalla is not None:
        Gio.Settings.new(SESION).set_uint("idle-delay", pantalla * 60)
    Gio.Settings.sync()
    if tapa is not None:
        ayudante("tapa", tapa)


# ------------------------------------------------- inicio, atajos, novedades
AUTO = os.path.join(os.path.dirname(DIR), "autostart", "io.github.a16control.A16Control.desktop")
TECLAS, RUTA_TECLAS = "org.gnome.settings-daemon.plugins.media-keys", "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
ATAJOS = (("m", "Siguiente modo de rendimiento", "a16ctl siguiente"),
          ("g", "Dormir o despertar la gráfica NVIDIA", "a16ctl nvidia alternar"),
          ("k", "Encender o apagar la luz del teclado", "a16ctl luz"))


def arranca_sola():
    return os.path.exists(AUTO)


def pon_arranque(si):
    if si:
        os.makedirs(os.path.dirname(AUTO), exist_ok=True)
        with open(AUTO, "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=A16 Control\nExec=a16-control --oculto\n"
                    "Icon=io.github.a16control.A16Control\nX-GNOME-Autostart-Delay=3\n")
    elif arranca_sola():
        os.remove(AUTO)


def _atajo(letra):
    return f"{RUTA_TECLAS}a16-control-{letra}/"


def atajos_puestos():
    return _atajo("m") in Gio.Settings.new(TECLAS).get_strv("custom-keybindings")


def pon_atajos(si):
    """Atajos personalizados de GNOME; no toca los que ya tenga el usuario."""
    g = Gio.Settings.new(TECLAS)
    lista = [x for x in g.get_strv("custom-keybindings") if "/a16-control-" not in x]
    for letra, nombre, cmd in ATAJOS:
        k = Gio.Settings.new_with_path(TECLAS + ".custom-keybinding", _atajo(letra))
        if si:
            k.set_string("name", nombre)
            k.set_string("command", cmd)
            k.set_string("binding", f"<Control><Alt>{letra}")
            lista.append(_atajo(letra))
        else:
            for c in ("name", "command", "binding"):
                k.reset(c)
    g.set_strv("custom-keybindings", lista)
    Gio.Settings.sync()


def version_nueva():
    """(version, pagina) si en GitHub hay una mas nueva. No envia ningun dato."""
    import urllib.request
    p = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest",
                               headers={"User-Agent": "a16-control-linux", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(p, timeout=10) as r:
            d = json.load(r)
    except (OSError, ValueError) as e:
        raise Fallo(f"no he podido consultar GitHub ({e})")

    def n(v):
        return [int(x) for x in re.findall(r"\d+", v)[:3]]
    v = str(d.get("tag_name", "")).lstrip("v")
    return (v, f"https://github.com/{REPO}/releases/latest") if n(v) > n(VERSION) else None
