# SPDX-License-Identifier: MIT
"""Controlador: un hilo para el hardware, sondeo de sensores y reaccion a la corriente."""
import os, queue, threading, time

from gi.repository import Gio, GLib, GObject

import a16core as c
import a16hw as hw


class Control(GObject.Object):
    __gsignals__ = {"estado": (GObject.SignalFlags.RUN_FIRST, None, ()),      # ajustes o equipo han cambiado
                    "sensores": (GObject.SignalFlags.RUN_FIRST, None, ()),
                    "fallo": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
                    "novedad": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self):
        super().__init__()
        self.a = c.cargar()
        self.ac = hw.enchufado()
        self.s, self.b = None, c.bateria()
        self.cpu, self.vatios = [], []
        self.modulo, self.mux, self.hz, self.hz_disp, self.tam = c.modulo(), c.mux(), None, [], ""
        self.problema = c.problema(self.modulo)
        self.inter = {i: c.interruptor(i) for i in hw.INTERRUPTORES}
        self.brillo, self.susp = c.brillo(), c.suspension()
        self.nombre_gpu, self.firmware = c.nombre_nvidia(), None
        self.nueva = None
        self.visible, self._temp_luz, self._pend, self._leyendo = False, None, {}, False
        self._cola = queue.Queue()
        threading.Thread(target=self._trabaja, daemon=True).start()
        self.hilo(self._equipo, self._pon_equipo)
        self._tic = 0
        GLib.timeout_add_seconds(2, self._pulso)
        self._vigila_corriente()
        self._vigila_ajustes()
        if not c.sincronizado(self.a):
            self.aplicar()

    # ---------------------------------------------------------- hilo del hardware
    def _trabaja(self):
        while True:
            f, fin = self._cola.get()
            try:
                r, e = f(), None
            except Exception as x:                       # un fallo no puede parar el hilo
                r, e = None, x
                c.registrar(f"Error: {x}")
            GLib.idle_add(self._fin, fin, r, e)

    def _fin(self, fin, r, e):
        if fin:
            fin(r, e)
        elif e:
            self.emit("fallo", str(e))
        return False

    def hilo(self, f, fin=None):
        self._cola.put((f, fin))

    def luego(self, clave, ms, f):
        """Agrupa cambios seguidos (arrastrar un control)."""
        if clave in self._pend:
            GLib.source_remove(self._pend[clave])

        def ya():
            self._pend.pop(clave, None)
            f()
            return False
        self._pend[clave] = GLib.timeout_add(ms, ya)

    # ---------------------------------------------------------- equipo
    def _equipo(self):
        d = {"modulo": c.modulo(), "mux": c.mux(), "inter": {i: c.interruptor(i) for i in hw.INTERRUPTORES}, "brillo": c.brillo()}
        d["problema"] = c.problema(d["modulo"])
        try:
            d["hz"], d["hz_disp"] = c.hz()
            x = c._panel()[5]
            d["tam"] = f"{x[1]} × {x[2]}"
        except c.Fallo:
            d["hz"], d["hz_disp"] = None, self.hz_disp
        try:
            with hw.Teclado() as t:
                d["firmware"] = t.firmware()
        except c.Fallo:
            d["firmware"] = None
        return d

    def _pon_equipo(self, d, e):
        if d:
            for k, v in d.items():
                setattr(self, k, v)
        self.susp = c.suspension()
        self.emit("estado")

    def refrescar(self):
        self.hilo(self._equipo, self._pon_equipo)

    def _pulso(self):
        self._tic += 1
        temp = self.a["teclado"]["fuente"] == "temperatura"
        if (self.visible or self._tic % (2 if temp else 10) == 0) and not self._leyendo:
            self._leyendo = True
            self.hilo(lambda: (c.sensores(self.visible), c.bateria()), self._pon_sensores)
        if self._tic % 10 == 0 and self.visible:
            self.refrescar()
        if self._tic % 1800 == 15:
            self.buscar_version(False)
        return True

    def _pon_sensores(self, r, e):
        self._leyendo = False
        if not r:
            return
        self.s, self.b = r
        if self.visible:
            self.cpu = (self.cpu + [self.s["cpu_temp"]])[-150:]
            self.vatios = (self.vatios + [abs(self.b["vatios"])])[-150:]
        if self.b["enchufado"] != self.ac:
            self.cambio_corriente()
        k = self.a["teclado"]["fuente"]
        luz = self.s["cpu_temp"] if k == "temperatura" else self.b["porcentaje"] if k == "bateria" else None
        if luz is not None and (self._temp_luz is None or abs(luz - self._temp_luz) >= (2 if k == "temperatura" else 1)):
            self._temp_luz = luz
            a, t = self.a, self.s["cpu_temp"]
            self.hilo(lambda: c.aplicar_teclado(a, t), lambda *_: None)
        self.emit("sensores")

    # ---------------------------------------------------------- corriente
    def _vigila_corriente(self):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
            bus.signal_subscribe("org.freedesktop.UPower", "org.freedesktop.DBus.Properties", "PropertiesChanged",
                                 "/org/freedesktop/UPower", None, 0, lambda *_: self.cambio_corriente())
            bus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep",
                                 "/org/freedesktop/login1", None, 0,
                                 lambda *x: None if x[-1].unpack()[0] else GLib.timeout_add_seconds(3, self._desperto))
        except GLib.Error:
            pass                                        # queda el sondeo

    def _desperto(self):
        self._temp_luz = None
        self.refrescar()
        return False

    def cambio_corriente(self):
        """Los modos, la grafica y la luz los repone el servicio del sistema; aqui, la pantalla y el aviso."""
        ac = hw.enchufado()
        if ac == self.ac:
            return
        self.ac, self._temp_luz = ac, None
        c.registrar("Enchufado" if ac else "Desenchufado")
        if self.a["hz_auto"]:
            self.hz_segun_corriente()
        if self.a["avisar"]:
            m = hw.NOMBRES[self.modo]
            dormida = not (ac if self.a["gpu_auto"] else self.a["gpu_despierta"])
            self.avisar("Enchufado" if ac else "Con batería", f"Modo {m} · gráfica {'dormida cuando nadie la usa' if dormida else 'despierta'}")
        GLib.timeout_add(1500, lambda: self.refrescar() and False)
        self.emit("estado")

    def hz_segun_corriente(self):
        v = self.a["hz_ac"] if self.ac else self.a["hz_dc"]

        def f():
            act, disp = c.hz()
            quiero = v if v in disp else disp[-1]
            if quiero != act:
                c.pon_hz(quiero, 1)                     # sin dialogo de confirmacion; se repone al iniciar sesion
        self.hilo(f, lambda r, e: self.refrescar())

    def avisar(self, titulo, cuerpo):
        try:
            Gio.bus_get_sync(Gio.BusType.SESSION).call(
                "org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications", "Notify",
                GLib.Variant("(susssasa{sv}i)", ("A16 Control", 0, "io.github.a16control.A16Control", titulo, cuerpo, [],
                                                 {"transient": GLib.Variant("b", True), "x-canonical-private-synchronous": GLib.Variant("s", "a16"),
                                                  "desktop-entry": GLib.Variant("s", "io.github.a16control.A16Control")}, 4000)),
                None, 0, -1, None, None)
        except GLib.Error:
            pass

    # ---------------------------------------------------------- ajustes
    def _vigila_ajustes(self):
        os.makedirs(c.DIR, exist_ok=True)
        self._mon = Gio.File.new_for_path(c.RUTA).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self._mon.connect("changed", lambda *_: self.luego("ajustes", 200, self._relee))

    def _relee(self):
        """La terminal o un atajo ha cambiado algo."""
        if "aplicar" in self._pend or "luz" in self._pend or not os.path.exists(c.RUTA):
            return
        a = c.cargar()
        if a != self.a:
            self.a, self._temp_luz = a, None
            self.emit("estado")

    @property
    def modo(self):
        return self.a["modo_ac"] if self.ac else self.a["modo_dc"]

    def guardar(self):
        c.guardar(self.a)
        self.emit("estado")

    def aplicar(self, forzar=False):
        a = c.copy.deepcopy(self.a)
        c.guardar(a)
        self.emit("estado")

        def fin(r, e):
            if e:
                self.emit("fallo", str(e))
            self.refrescar()
        self.hilo(lambda: c.aplicar(a, forzar), fin)

    def pon_modo(self, ac, m):
        if m == "personalizado":
            c.asegura_perfil(self.a)
        self.a["modo_ac" if ac else "modo_dc"] = m
        if self.a["teclado"]["fuente"] == "modo" and ac == self.ac:
            self.luz(0)
        self.aplicar(forzar=ac == self.ac)

    def pon(self, clave, v, aplica=False):
        self.a[clave] = v
        self.aplicar() if aplica else self.guardar()

    def luz(self, ms=120, autoapagado=False):
        """Aplica la luz al momento y apunta el cambio (para el arranque) un poco despues."""
        self.emit("estado")

        def ya():
            a, t = c.copy.deepcopy(self.a), (self.s or {}).get("cpu_temp")
            self.hilo(lambda: c.aplicar_teclado(a, t, autoapagado))
            self.luego("aplicar", 1200, self.aplicar)
        self._temp_luz = None
        self.luego("luz", ms, ya)

    def pon_gpu(self, despierta=None, auto=None):
        if auto is not None:
            self.a["gpu_auto"] = auto
        else:
            self.a["gpu_auto"], self.a["gpu_despierta"] = False, despierta
        self.aplicar()
        GLib.timeout_add_seconds(3, lambda: self.hilo(lambda: (c.sensores(self.visible), c.bateria()), self._pon_sensores) or False)

    @property
    def gpu_despierta(self):
        return self.ac if self.a["gpu_auto"] else self.a["gpu_despierta"]

    def pon_inter(self, cual, si):
        def fin(r, e):
            if e:
                self.emit("fallo", str(e))
            self.inter[cual] = c.interruptor(cual)
            self.emit("estado")
        self.hilo(lambda: c.pon_interruptor(cual, si), fin)

    def pon_brillo(self, v):
        self.brillo = v
        self.luego("brillo", 60, lambda: self.hilo(lambda: c.pon_brillo(v)))

    def pon_hz(self, v):
        self.hilo(lambda: c.pon_hz(v), lambda r, e: (self.emit("fallo", str(e)) if e else None, self.refrescar()))

    def pon_suspension(self, **kw):
        try:
            c.pon_suspension(**{k: v for k, v in kw.items() if k != "tapa"})
        except GLib.Error as e:
            self.emit("fallo", e.message)
        if "tapa" in kw:
            self.hilo(lambda: c.ayudante("tapa", kw["tapa"]), lambda r, e: (self.emit("fallo", str(e)) if e else None, self.refrescar()))
        self.susp = c.suspension()
        self.emit("estado")

    def buscar_version(self, a_mano=True, fin=None):
        if not a_mano and (not self.a["buscar_version"] or time.time() - self.a["ultima_busqueda"] < 86400):
            return

        def ya(r, e):
            if not e:
                self.nueva = r
                self.a["ultima_busqueda"] = int(time.time())
                c.guardar(self.a)
                if r and not a_mano and self.a["avisar"]:
                    self.avisar(f"A16 Control {r[0]} disponible", "Ábrelo para descargarla.")
            self.emit("novedad")
            if fin:
                fin(r, e)
        # En su propio hilo: la red no debe hacer esperar al hardware
        threading.Thread(target=lambda: self._red(ya), daemon=True).start()

    def _red(self, ya):
        try:
            r, e = c.version_nueva(), None
        except Exception as x:
            r, e = None, x
        GLib.idle_add(lambda: ya(r, e) and False)
