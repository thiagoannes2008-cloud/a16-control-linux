# SPDX-License-Identifier: MIT
"""Paginas de A16 Control, con el mismo orden y textos que la version de Windows."""
import json

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

import a16core as c
import a16hw as hw
import a16ui as u
from a16ui import boton, caja, fila, icono, tarjeta, texto


class Pagina(Gtk.ScrolledWindow):
    titulo = ""

    def __init__(self, v):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, hexpand=True, vexpand=True)
        self.v, self.k = v, v.k
        self.cuerpo = caja(m=(12, 28, 28, 28))
        self.set_child(Adw.Clamp(maximum_size=1240, tightening_threshold=1240, child=self.cuerpo))
        if self.titulo:
            self.pon(texto(self.titulo, "titulo"))
        self.monta()

    def pon(self, w, arriba=0):
        w.set_margin_top(arriba)
        self.cuerpo.append(w)
        return w

    def seccion(self, t, arriba=24):
        return self.pon(texto(t, "seccion", margin_bottom=8), arriba)

    def monta(self): ...
    def estado(self): ...
    def sensores(self): ...


def carta_modo(k, ac, m):
    det = texto("", "detalle")
    cont = caja(u.baldosa(u.ICONO_MODO[m], m), texto(hw.NOMBRES[m], "medio", margin_top=10), texto(c.DESCRIPCIONES[m], "pista", margin_top=2),
                u.margen(det, (6, 0, 0, 0)), m=(10, 11, 10, 11), valign=Gtk.Align.START)
    b = u.Elige(cont, lambda: k.pon_modo(ac, m), f"Modo {hw.NOMBRES[m]}, {'enchufado' if ac else 'con batería'}")
    b.detalle, b.modo = det, m
    return b


def pastilla_modo(k, m, solo_icono=False):
    cont = caja(icono(u.ICONO_MODO[m], 22 if solo_icono else 20, "m-" + m),
                None if solo_icono else texto(hw.NOMBRES[m], "corto", ajusta=False, xalign=.5, ellipsize=Pango.EllipsizeMode.END, margin_top=4),
                m=(9, 0, 8, 0), halign=Gtk.Align.CENTER)
    b = u.Elige(cont, lambda: k.pon_modo(k.ac, m), "Modo " + hw.NOMBRES[m])
    b.set_tooltip_text(hw.NOMBRES[m])
    b.modo = m
    return b


def frase_vatios(k):
    if k.modulo != "activo":
        return "Los vatios necesitan el módulo del kernel (ver el aviso de Inicio)."
    _, _, (spl, sppt, fppt), _, _ = hw.receta(k.a, k.ac)
    return f"La CPU ahora puede usar hasta {fppt} W en ráfagas, {sppt} W sostenidos y {spl} W de media."


def frase_corriente(k):
    p = k.b["porcentaje"]
    return ("Enchufado" if k.ac else "Con batería") + (f" · {p} %" if p is not None else "")


def frase_gpu(k):
    return c.GPU_TEXTO[k.s["nvidia"]["estado"]] if k.s else "Comprobando…"


def frase_rpm(k):
    r = k.s and k.s["rpm"]
    if not r:
        return "—"
    return "Parados" if not any(r) else " · ".join("—" if x is None else str(x) for x in r)


def frase_gpu_temp(k):
    n = k.s["nvidia"] if k.s else {}
    return "Dormida" if n.get("estado") == "dormida" else f"{n['temp']:.0f} °C" if n.get("temp") is not None else "—"


def grados(t):
    return "—" if t is None else f"{t:.0f} °C"


def dato(ic, nombre, nivel=True, color_icono="ok"):
    """Tarjeta con cifra grande, barra de nivel y una o dos lineas."""
    t = caja()
    t.ic, t.cifra = icono(ic, 16, color_icono), texto("—", "cifra", ajusta=False, ellipsize=Pango.EllipsizeMode.END)
    t.nivel, t.l1, t.l2 = u.Nivel() if nivel else None, texto("", "pista"), texto("", "pista")
    c_ = tarjeta(caja(caja(t.ic, texto(nombre, "pista"), v=False, sep=8), u.margen(t.cifra, (8, 0, 0, 0)),
                      t.nivel or caja(height_request=10), u.margen(t.l1, (6, 0, 0, 0)), t.l2))
    for x in ("ic", "cifra", "nivel", "l1", "l2"):
        setattr(c_, x, getattr(t, x))
    return c_


def grafica(titulo, sub, g):
    return tarjeta(caja(texto(titulo, "fuerte") if titulo else None, texto(sub, "pista"), u.margen(g, (8, 0, 0, 0))))


class Inicio(Pagina):
    titulo = "Inicio"

    def monta(self):
        k = self.k
        self.pon(texto(c.equipo(), "pista"), 2)
        self.avisos = self.pon(caja(sep=8), 12)
        self.cpu, self.gpu = dato("temperature", "CPU"), dato("developer-board", "Gráfica NVIDIA")
        self.vent, self.bat = dato("weather-squalls", "Ventiladores", nivel=False, color_icono="acento"), dato("battery-charge", "Batería")
        self.vent.l1.set_text("CPU · GPU (rpm)")
        self.pon(u.rejilla((self.cpu, self.gpu, self.vent, self.bat), 4, 12), 4)

        self.sw, self.auto = u.Interruptor(lambda v: k.pon_gpu(despierta=v)), u.Interruptor(lambda v: k.pon_gpu(auto=v))
        u.nombrar(self.sw, "Mantener despierta la gráfica NVIDIA"), u.nombrar(self.auto, "Gráfica automática")
        self.gpu_est = texto("", "pista")
        izq = tarjeta(caja(caja(caja(texto("Gráfica NVIDIA", "medio"), self.gpu_est, hexpand=True), self.sw, v=False, sep=8),
                           Gtk.Separator(css_classes=["fina"], margin_top=18, margin_bottom=18),
                           caja(caja(texto("Automática", "fuerte"), texto("Duerme con batería, despierta al enchufar", "pista"), hexpand=True), self.auto, v=False, sep=8)),
                      (18, 18, 18, 18), width_request=330)
        self.corriente = texto("", "pista", valign=Gtk.Align.CENTER)
        self.pastillas, self.vatios = caja(), texto("", "pista", margin_top=12)
        der = tarjeta(caja(caja(texto("Modo de rendimiento", "medio", hexpand=True), self.corriente, v=False),
                           u.margen(self.pastillas, (10, 0, 0, 0)), self.vatios), (18, 18, 18, 18), hexpand=True)
        self.pon(caja(izq, der, v=False, sep=14), 12)
        self.g1, self.g2 = u.Grafica("°C", minimo=10), u.Grafica("W", u.BIEN)
        u.nombrar(self.g1, "Gráfica de temperatura"), u.nombrar(self.g2, "Gráfica de consumo")
        self.pon(u.rejilla((grafica("Temperatura de la CPU", "Últimos 5 minutos", self.g1),
                            grafica("Consumo de la batería", "Vatios que entran o salen, últimos 5 minutos", self.g2)), 2, 14), 14)
        self.pie = self.pon(texto("", "pista"), 18)
        self._ac = self._av = None

    def estado(self):
        k = self.k
        if self._ac != k.ac:
            self._ac = k.ac
            u.vaciar(self.pastillas)
            self.ps = [pastilla_modo(k, m) for m in (hw.MODOS if k.ac else hw.MODOS[:2])]
            self.pastillas.append(u.rejilla(self.ps, len(self.ps), 6))
        for p in self.ps:
            p.pon(p.modo == k.modo)
        self.vatios.set_text(frase_vatios(k))
        self.sw.pon(k.gpu_despierta), self.auto.pon(k.a["gpu_auto"])
        self.cpu.l1.set_text("Modo " + hw.NOMBRES[k.modo])
        self.pie.set_text("Atajos: Ctrl+Alt+M cambia de modo · Ctrl+Alt+G duerme o despierta la gráfica · Ctrl+Alt+K enciende o apaga la luz del teclado."
                          if c.atajos_puestos() else "Puedes activar los atajos de teclado en Ajustes.")
        av = (k.problema, k.nueva)
        if av != self._av:
            self._av = av
            u.vaciar(self.avisos)
            if k.problema:
                self.avisos.append(aviso("warning", *k.problema,
                                         boton("Cómo arreglarlo", lambda: dialogo_modulo(self.v), principal=True)))
            if k.nueva:
                self.avisos.append(aviso("arrow-sync", f"Hay una versión nueva: {k.nueva[0]}", "Se descarga de GitHub. Tus ajustes se quedan.",
                                         boton("Descargar", lambda: self.v.abrir(k.nueva[1]), principal=True)))

    def sensores(self):
        k, s, b = self.k, self.k.s, self.k.b
        t = s["cpu_temp"]
        col = u.nivel_temp(t)
        self.cpu.cifra.set_text(grados(t)), self.cpu.nivel.pon(t, col), u.clase_color(self.cpu.ic, col)
        n = s["nvidia"]
        tg = n.get("temp")
        col = u.nivel_temp(tg)
        self.gpu.cifra.set_text(frase_gpu_temp(k)), self.gpu.nivel.pon(tg or 0, col), u.clase_color(self.gpu.ic, col)
        self.gpu.l1.set_text(frase_gpu(k)), self.gpu_est.set_text(frase_gpu(k))
        self.gpu.l2.set_text(f"{n['vatios']:.0f} W de {n['limite']:.0f} W" if n.get("vatios") is not None and n.get("limite") else "")
        self.vent.cifra.set_text(frase_rpm(k))
        pinta_bateria(self.bat, k)
        self.corriente.set_text(frase_corriente(k))
        self.g1.pon(k.cpu), self.g2.pon(k.vatios)


def pinta_bateria(d, k):
    b, p = k.b, k.b["porcentaje"]
    lim = b["limite"] or 100
    col = u.BIEN if k.ac or (p or 0) > 30 else u.TIBIO if (p or 0) > 15 else u.CALIENTE
    d.cifra.set_text("—" if p is None else f"{p} %")
    d.nivel.pon(p or 0, col, lim if lim < 100 else None)
    u.clase_color(d.ic, col)
    v, t = c.textos_bateria(b, lim)
    d.l1.set_text(v), d.l2.set_text(t)


def aviso(ic, titulo, sub, b):
    return tarjeta(caja(icono(ic, 24, "tibio"), caja(texto(titulo, "fuerte"), texto(sub, "pista"), hexpand=True, valign=Gtk.Align.CENTER), b, v=False, sep=14),
                   (12, 16, 12, 16), "aviso")


def dialogo_modulo(v):
    titulo, porque = v.k.problema or ("El módulo ya funciona", "No hace falta hacer nada.")
    orden = "sudo modprobe a16_ec" if v.k.modulo == "no-carga" else "sudo a16ctl activar-modulo"
    pasos = {"falta-clave": "Para registrarla, ejecuta el comando de abajo en la terminal y reinicia: saldrá una pantalla azul una sola vez (Enroll MOK › Continue › Yes › tu contraseña › Reboot).",
             "no-instalado": "Ejecuta el comando de abajo en la terminal. Con el arranque seguro activado, te guiará para aprobar la clave MOK en el siguiente reinicio."}.get(v.k.modulo)
    d = Adw.AlertDialog(heading=titulo, body="\n\n".join(x for x in (porque, pasos, pasos and c.NOTA_ANTICHEAT) if x))
    d.set_extra_child(texto(orden, "mono", selectable=True, xalign=.5))
    d.add_response("no", "Cerrar"), d.add_response("si", "Copiar comando")
    d.set_response_appearance("si", Adw.ResponseAppearance.SUGGESTED)
    d.connect("response", lambda _, r: r == "si" and v.copiar(orden))
    d.present(v)


class Rendimiento(Pagina):
    titulo = "Rendimiento"

    def monta(self):
        k = self.k
        self.pon(texto("Cada modo ajusta los ventiladores, los vatios de la CPU y de la gráfica y el modo de energía de Linux. Se guarda un modo para cuando está "
                       "enchufado y otro para la batería, y cambia solo al enchufar o desenchufar, aunque la app esté cerrada.", "pista"), 2)
        self.seccion("Enchufado", 20)
        self.ac = [carta_modo(k, True, m) for m in hw.MODOS]
        self.pon(u.rejilla(self.ac, 5))
        self.seccion("Con batería")
        self.dc = [carta_modo(k, False, m) for m in hw.MODOS[:2]]
        self.pon(u.rejilla(self.dc + [caja() for _ in range(3)], 5))
        self.pon(texto("Gaming, Turbo y Personalizado solo funcionan enchufado: la batería no puede dar tanta potencia.", "pista"), 8)
        self.seccion("Ahora mismo")
        self.ahora_ic, self.ahora, self.ahora_c, self.ahora_w = caja(), texto("", "grande", ajusta=False), texto("", "pista", valign=Gtk.Align.CENTER), texto("", "pista", margin_top=10)
        self.pon(tarjeta(caja(caja(self.ahora_ic, self.ahora, self.ahora_c, v=False, sep=12), self.ahora_w)))
        self.energia = u.Interruptor(lambda v: k.pon("energia", v, True))
        self.pon(fila("flash-settings", "Cambiar también el modo de energía de Linux", None, self.energia), 6)
        self._m = None
        self.editor()

    # ------------------------------------------------ perfiles personalizados
    def editor(self):
        self.seccion("Perfiles personalizados", 28).set_margin_bottom(0)
        self.pon(texto("Elige tú los vatios de la CPU, la potencia de la gráfica y los ventiladores. Los límites salen de los valores de fábrica de este portátil: "
                       "no se puede pasar del máximo seguro ni bajar del mínimo.", "pista", margin_bottom=10), 2)
        self.sel = u.Lista([], self.abrir, 220)
        u.nombrar(self.sel, "Perfil que se edita")
        self.uso = texto("En uso", "pista", valign=Gtk.Align.CENTER, hexpand=True, margin_start=10)
        self.b_dup, self.b_del = boton("Duplicar", self.duplicar, "copy"), boton("", self.borrar, "delete", ayuda="Borrar perfil")
        self.pon(caja(self.sel, self.uso, boton("Nuevo", self.nuevo, "add"), self.b_dup, self.b_del, v=False, sep=8))
        self.p, self.nombre = None, Gtk.Entry(placeholder_text="Nombre del perfil", width_request=360, halign=Gtk.Align.START, max_length=60)
        self.nombre.connect("changed", lambda _: self.cambia("nombre", self.nombre.get_text()))
        ed = caja(self.nombre, sep=0)
        self.ctl = {}

        def titulo(t):
            ed.append(texto(t, "medio", margin_top=18, margin_bottom=8))

        def desliza(clave, t, sub, lo, hi, uni):
            val = texto("", "medio", ajusta=False, xalign=1, width_chars=6)
            s = u.Deslizador(lo, hi, lambda v: self.cambia(clave, v))
            u.nombrar(s, t)
            f = caja(caja(texto(t, "fuerte"), texto(sub, "pista"), width_request=220), s, val, v=False, sep=12, m=(4, 0, 4, 0))
            self.ctl[clave] = (s, lambda v: val.set_text(f"{v} {uni}"))
            ed.append(f)
            return f
        titulo("Procesador (AMD Ryzen)")
        desliza("fppt", "Pico (ráfagas cortas)", "fPPT · de 30 a 80 W", 30, 80, "W")
        desliza("sppt", "Sostenido (minutos)", "sPPT · como mucho el pico y 65 W", 30, 65, "W")
        desliza("spl", "Media a largo plazo", "SPL · de 15 a 25 W", 15, 25, "W")
        titulo("Gráfica NVIDIA")
        sw = u.Interruptor(lambda v: self.cambia("gpu_max", v))
        u.nombrar(sw, "Potencia máxima")
        self.ctl["gpu_max"] = (sw, lambda v: None)
        ed.append(caja(caja(texto("Potencia máxima", "fuerte"), texto("Ajuste de la BIOS: unos 70 W en vez de 55 W. Apagado, la RTX gasta y calienta menos.", "pista"), hexpand=True), sw, v=False, sep=12))
        ed.append(texto("El driver de NVIDIA no deja fijar un límite de vatios a mano en este portátil.", "detalle", margin_top=6))
        ls = u.Lista(list(hw.VENT_NOMBRES.items()), lambda v: self.cambia("ventiladores", v), 260)
        u.nombrar(ls, "Ventiladores")
        self.ctl["ventiladores"] = (ls, lambda v: None)
        ed.append(caja(texto("Ventiladores", "medio", hexpand=True), ls, v=False, m=(18, 0, 6, 0)))
        self.f_ref = desliza("refuerzo", "Al máximo a partir de", "Por debajo van en automático. De 60 a 85 °C", 60, 85, "°C")
        self.vent_txt = texto("", "pista", margin_top=4)
        ed.append(self.vent_txt)
        ed.append(Gtk.Separator(css_classes=["fina"], margin_top=18, margin_bottom=14))
        self.sucio = texto("Cambios sin guardar", "pista", hexpand=True, valign=Gtk.Align.CENTER)
        self.b_g, self.b_u = boton("Guardar", lambda: self.salvar(False), "save"), boton("Guardar y usar", lambda: self.salvar(True), "checkmark", True)
        ed.append(caja(self.sucio, self.b_g, self.b_u, v=False, sep=8))
        self.tarj = self.pon(tarjeta(ed, (20, 20, 16, 20)), 12)
        self.vacio = self.pon(texto("Aún no tienes ninguno: pulsa Nuevo para crear el primero.", "pista"), 12)
        self._cargando = False

    TXT = {"automatico": "El portátil decide solo la velocidad, como en Equilibrado.",
           "silencioso": "Casi sin ruido. Si se calienta de verdad, vuelven solos a automático.",
           "refuerzo": "Automáticos y, al llegar a esa temperatura, todo al máximo hasta que se enfría. Lo vigila el propio módulo del kernel.",
           "maximo": "Siempre a tope (unas 6000 rpm). Hace bastante ruido."}

    def lista(self):
        ps = self.k.a["perfiles"]
        self.sel.opciones([(p["id"], p["nombre"]) for p in ps])
        self.sel.set_sensitive(bool(ps)), self.b_dup.set_sensitive(bool(ps)), self.b_del.set_sensitive(bool(ps))
        self.tarj.set_visible(bool(ps)), self.vacio.set_visible(not ps)
        if ps:
            if not self.p or self.p["id"] not in [p["id"] for p in ps]:
                self.abrir(c.perfil_activo(self.k.a)["id"])
            self.sel.pon(self.p["id"])

    def abrir(self, i):
        self.p = dict(next(p for p in self.k.a["perfiles"] if p["id"] == i))
        self.pinta()

    def pinta(self):
        self._cargando = True
        if self.nombre.get_text() != self.p["nombre"]:
            self.nombre.set_text(self.p["nombre"])
        for clave, (w, f) in self.ctl.items():
            w.pon(self.p[clave]), f(self.p[clave])
        v = self.p["ventiladores"]
        self.f_ref.set_visible(v == "refuerzo"), self.vent_txt.set_text(self.TXT[v])
        g = next((p for p in self.k.a["perfiles"] if p["id"] == self.p["id"]), None)
        self.sucio.set_opacity(0 if g == self.p else 1), self.b_g.set_sensitive(g != self.p)
        self.uso.set_opacity(1 if self.k.modo == "personalizado" and self.k.a["perfil_activo"] == self.p["id"] else 0)
        self._cargando = False

    def cambia(self, clave, v):
        if self._cargando or not self.p:
            return
        self.p[clave] = v
        self.p.update(hw.sanear_perfil(self.p))
        self.pinta()

    def nuevo(self, base=None):
        ps = self.k.a["perfiles"]
        p = c.perfil_nuevo("Mi perfil" if not ps else f"Mi perfil {len(ps) + 1}")
        if base:
            p = {**base, "id": p["id"], "nombre": base["nombre"][:50] + " (copia)"}
        ps.append(p)
        self.p = dict(p)
        if not self.k.a["perfil_activo"]:
            self.k.a["perfil_activo"] = p["id"]
        self.k.guardar()

    def duplicar(self):
        self.nuevo(self.p)

    def borrar(self):
        def si():
            a = self.k.a
            a["perfiles"] = [p for p in a["perfiles"] if p["id"] != self.p["id"]]
            en_uso = a["perfil_activo"] == self.p["id"]
            if en_uso:
                a["perfil_activo"] = a["perfiles"][0]["id"] if a["perfiles"] else None
            if not a["perfiles"] and a["modo_ac"] == "personalizado":
                a["modo_ac"] = "equilibrado"
            self.p = None
            self.k.aplicar(forzar=en_uso)
        self.v.pregunta("Borrar perfil", f"¿Borrar «{self.p['nombre']}»?", "Borrar", si, True)

    def salvar(self, usar):
        a = self.k.a
        self.p["nombre"] = self.p["nombre"].strip() or "Mi perfil"
        a["perfiles"] = [dict(self.p) if p["id"] == self.p["id"] else p for p in a["perfiles"]]
        if usar:
            a["perfil_activo"] = self.p["id"]
            self.k.pon_modo(True, "personalizado")
        elif a["modo_ac"] == "personalizado" and a["perfil_activo"] == self.p["id"]:
            self.k.aplicar(forzar=True)
        else:
            self.k.guardar()

    def estado(self):
        k = self.k
        for l, ac in ((self.ac, True), (self.dc, False)):
            for b in l:
                b.pon(b.modo == k.a["modo_ac" if ac else "modo_dc"])
                per = c.perfil_activo(k.a) or {"nombre": "Mi perfil"}
                _, sppt, fppt = hw.receta({**k.a, "modo_ac": b.modo, "modo_dc": b.modo, "personalizado": hw.sanear_perfil(per)}, ac)[2]
                b.detalle.set_text(f"«{per['nombre']}» · CPU {sppt} W" if b.modo == "personalizado" else f"CPU {sppt} W · pico {fppt} W")
        if self._m != k.modo:
            self._m = k.modo
            u.vaciar(self.ahora_ic)
            self.ahora_ic.append(u.baldosa(u.ICONO_MODO[k.modo], k.modo, 44, 24))
        self.ahora.set_text(hw.NOMBRES[k.modo]), self.ahora_c.set_text(frase_corriente(k)), self.ahora_w.set_text(frase_vatios(k))
        self.energia.pon(k.a["energia"])
        self.lista()
        self.uso.set_opacity(0)
        if self.p:
            self.pinta()

    def sensores(self):
        self.ahora_c.set_text(frase_corriente(self.k))


class Grafica(Pagina):
    titulo = "Gráfica NVIDIA"

    def monta(self):
        k = self.k
        self.pon(texto("En Linux la RTX se apaga sola cuando ningún programa la usa: queda sin corriente y deja de gastar batería. La pantalla del portátil "
                       "funciona con la gráfica AMD integrada.", "pista"), 2)
        self.est, self.sw, self.lb = texto("", "pista"), u.Interruptor(lambda v: k.pon_gpu(despierta=v)), texto("", ajusta=False, valign=Gtk.Align.CENTER)
        u.nombrar(self.sw, "Mantener despierta la gráfica NVIDIA")
        self.pon(tarjeta(caja(u.baldosa("developer-board", lado=56, px=28), caja(texto(k.nombre_gpu, "medio"), self.est, hexpand=True, valign=Gtk.Align.CENTER),
                              self.sw, self.lb, v=False, sep=14), (20, 16, 20, 20)), 12)
        self.auto = u.Interruptor(lambda v: k.pon_gpu(auto=v))
        self.pon(fila("battery-saver", "Automática según la corriente",
                      "Con batería duerme en cuanto nadie la usa; enchufado se queda despierta y lista. Nunca cierra ningún programa.", self.auto), 6)
        self.seccion("Programas que la están usando")
        self.lista_p = caja(sep=8)
        self.p_txt = texto("Mira qué programas la tienen abierta.", "pista", hexpand=True, valign=Gtk.Align.CENTER)
        self.pon(tarjeta(caja(caja(self.p_txt, boton("Comprobar", self.programas, "arrow-sync"), v=False), self.lista_p)))
        self.seccion("Abrir un programa con la RTX")
        self.pon(fila("games", "Clic derecho en su icono › Abrir usando la tarjeta gráfica dedicada",
                      "En Steam: Propiedades del juego › Parámetros de lanzamiento › switcherooctl launch %command%"))
        self.seccion("Modo de pantalla (MUX)")
        self.mux = self.pon(fila("desktop", "", "Híbrido: ahorra batería y permite dormir la RTX. Solo dGPU: unos pocos FPS más, pero gasta mucho más. "
                                 "Aquí solo se muestra: cámbialo desde la versión de Windows, que es donde está probado."))
        if GLib.find_program_in_path("nvidia-settings"):
            b = boton("Abrir", lambda: self.v.lanzar("nvidia-settings"), "open")
            self.pon(fila("options", "Configuración de NVIDIA", "Al abrirla despierta la gráfica", b), 6)

    def programas(self):
        def fin(r, e):
            u.vaciar(self.lista_p)
            self.p_txt.set_text("Estos la tienen abierta. Solo la mantienen despierta si le piden trabajo." if r else "Ahora mismo no la usa ningún programa tuyo.")
            for pid, nombre, cerrable in r or []:
                b = boton("Cerrar", lambda pid=pid, n=nombre: self.v.pregunta("Cerrar programa", f"¿Cerrar {n}? Perderás lo que no hayas guardado en él.", "Cerrar",
                                                                                lambda: self.cierra(pid), True)) if cerrable else texto("del sistema", "pista")
                self.lista_p.append(caja(icono("apps", 18), texto(f"{nombre}  (PID {pid})", hexpand=True), b, v=False, sep=10))
            self.lista_p.set_margin_top(10 if r else 0)
        self.k.hilo(c.programas_nvidia, fin)

    def cierra(self, pid):
        self.k.hilo(lambda: c.cerrar(pid))
        GLib.timeout_add(1200, lambda: self.programas() and False)

    def estado(self):
        k = self.k
        self.sw.pon(k.gpu_despierta), self.auto.pon(k.a["gpu_auto"])
        self.lb.set_text("Siempre despierta" if k.gpu_despierta else "Duerme sola")
        self.mux.tit.set_text({"hibrido": "Híbrido (Optimus)", "dgpu": "Solo dGPU"}.get(k.mux, "Desconocido"))

    def sensores(self):
        n = self.k.s["nvidia"]
        self.est.set_text(frase_gpu(self.k) + "".join(f" · {n[a]:.0f} {b}" for a, b in (("temp", "°C"), ("vatios", "W"), ("uso", "%")) if n.get(a) is not None))


class Teclado(Pagina):
    titulo = "Iluminación del teclado"

    def monta(self):
        k = self.k
        self.info = self.pon(texto("", "pista"), 2)
        self.vista = u.VistaTeclado()
        self.br_t, self.br = texto("", ajusta=False, width_chars=6, xalign=1), u.Deslizador(0, 100, lambda v: self.cambia("brillo", v))
        self.vel, self.dir = u.Deslizador(0, 100, lambda v: self.cambia("velocidad", v)), u.Lista(
            [(1, "Hacia la derecha"), (2, "Hacia la izquierda"), (3, "Hacia arriba"), (4, "Hacia abajo")], lambda v: self.cambia("direccion", v), 220)
        for w, n in ((self.br, "Brillo"), (self.vel, "Velocidad"), (self.dir, "Dirección")):
            u.nombrar(w, n)
        self.f_vel, self.f_dir = caja(texto("Velocidad", "fuerte"), self.vel), caja(texto("Dirección", "fuerte", margin_bottom=4), self.dir)
        self.b_luz = boton("Apagar la luz", self.apagar, "lightbulb-filament")
        der = tarjeta(caja(texto("Brillo", "fuerte"), caja(self.br, self.br_t, v=False), self.f_vel, self.f_dir, self.b_luz, sep=10), (18, 18, 18, 18), width_request=290, hexpand=False)
        self.pon(caja(tarjeta(self.vista, (18, 18, 18, 18), hexpand=True), der, v=False, sep=14), 12)
        self.seccion("¿Qué decide el color?")
        self.fuentes = []
        for f, ic, t, s in (("efecto", "paint-brush", "Efecto y color", "Elige efecto y color"), ("modo", "top-speed", "Según el modo", "Un color por modo"),
                            ("temperatura", "temperature", "Temperatura CPU", "De azul a rojo"), ("bateria", "battery-charge", "Batería", "De verde a rojo")):
            e = u.Elige(caja(icono(ic, 20, "acento"), caja(texto(t, "fuerte"), texto(s, "pista")), v=False, sep=10, m=(8, 12, 8, 12)),
                        lambda f=f: self.cambia("fuente", f), t)
            e.v = f
            self.fuentes.append(e)
        self.pon(u.rejilla(self.fuentes, 4))
        self.nota = self.pon(texto("La temperatura y la batería se siguen mientras A16 Control esté abierto o en la bandeja.", "pista"), 8)

        self.z_ef = self.pon(caja())
        self.z_ef.append(texto("Efecto", "seccion", margin_top=24, margin_bottom=8))
        self.efs = []
        for n, e in hw.EFECTOS.items():
            b = u.Elige(caja(icono(u.ICONO_EFECTO[n], 22), texto(e[1], "pista", xalign=.5, justify=Gtk.Justification.CENTER, margin_top=8), m=(12, 4, 10, 4), valign=Gtk.Align.CENTER),
                        lambda n=n: self.cambia("efecto", n), e[1])
            b.set_size_request(110, 76)
            b.v = n
            self.efs.append(b)
        self.z_ef.append(u.fluido(self.efs))
        self.z_ef.append(texto("Los efectos se guardan en el propio teclado: siguen funcionando aunque cierres la app.", "pista", margin_top=8))

        self.z_col = self.pon(caja())
        self.z_col.append(texto("Color", "seccion", margin_top=24, margin_bottom=8))
        self.mu = [u.Muestra(h, n, self.color) for h, n in u.PALETA]
        self.rec, self.z_rec = caja(v=False, sep=8), None
        self.z_rec = caja(texto("Recientes", "pista", margin_top=8), self.rec)
        self.tono, self.sat = u.Deslizador(0, 360, lambda v: self.hs(), css=("tono",)), u.Deslizador(0, 100, lambda v: self.hs(), css=("intensidad",))
        self.tono.set_tooltip_text("Tono"), self.sat.set_tooltip_text("Intensidad del color (a la izquierda, más blanco)")
        u.nombrar(self.tono, "Tono"), u.nombrar(self.sat, "Intensidad del color")
        self._css_sat = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self._css_sat, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.hex = Gtk.Entry(placeholder_text="#RRGGBB", width_chars=9, max_length=7, valign=Gtk.Align.CENTER)
        u.nombrar(self.hex, "Color en hexadecimal")
        self.hex.connect("changed", lambda _: not self._mudo and hw.es_color(self.hex.get_text()) and self.color(self.hex.get_text().upper()))
        self.bola = u.Muestra("#FFFFFF", "Color elegido", lambda _: None, 48)
        self.z_col.append(tarjeta(caja(u.fluido(self.mu), self.z_rec, texto("Color a medida", "pista", margin_top=14),
                                       caja(caja(self.tono, self.sat, hexpand=True, sep=2), self.bola, self.hex, v=False, sep=14))))

        self.z_modo = self.pon(caja())
        self.z_modo.append(texto("Color de cada modo", "seccion", margin_top=24, margin_bottom=8))
        self.cm, l = {}, caja(sep=10)
        for m in hw.MODOS:
            d = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False, title="Color de " + hw.NOMBRES[m]), valign=Gtk.Align.CENTER)
            d.connect("notify::rgba", lambda d, _, m=m: self._mudo or self.color_modo(m, d.get_rgba()))
            u.nombrar(d, "Color de " + hw.NOMBRES[m])
            l.append(caja(icono(u.ICONO_MODO[m], 20, "m-" + m), texto(hw.NOMBRES[m], hexpand=True), d, v=False, sep=12))
            self.cm[m] = d
        self.z_modo.append(tarjeta(l))
        self.z_modo.append(texto("Al cambiar de modo (o al enchufar y desenchufar) el teclado cambia de color. Usa el efecto Estático o Respiración.", "pista", margin_top=8))

        self.seccion("Con batería")
        self.off, self.brb, self.aoff = u.Interruptor(lambda v: self.cambia("apagar_bateria", v)), u.Deslizador(0, 100, lambda v: self.cambia("brillo_bateria", v)), u.Interruptor(
            lambda v: self.cambia("autoapagado", v))
        self.brb.set_size_request(230, -1), self.brb.set_hexpand(False)
        self.pon(fila("battery-saver", "Apagar la luz al desenchufar", "Se vuelve a encender sola al enchufar", self.off))
        self.f_brb = self.pon(fila("brightness-low", "Brillo máximo con batería", "", self.brb), 6)
        self.pon(fila("timer", "Apagar la luz tras un rato sin escribir", "Lo gestiona el propio teclado; se enciende al pulsar una tecla", self.aoff), 6)

        self.seccion("Mis perfiles")
        self.nom = Gtk.Entry(placeholder_text="Nombre del perfil (p. ej. Clase, Gaming, Noche)", hexpand=True, max_length=60)
        self.nom.connect("activate", lambda _: self.salvar())
        self.pres = caja()
        self.pon(tarjeta(caja(caja(self.nom, boton("Guardar actual", self.salvar, "save", True), v=False, sep=8), self.pres, sep=10)))
        self.seccion("Si el teclado no hace caso")
        self.pon(tarjeta(caja(texto("Vuelve a buscar el controlador y a mandarle los ajustes.", "pista", hexpand=True, valign=Gtk.Align.CENTER),
                              boton("Reconectar teclado", self.reconectar, "arrow-clockwise"), v=False, sep=12)))
        self._mudo, self._rec, self._pre = False, None, None

    # ------------------------------------------------ acciones
    def cambia(self, clave, v):
        self.k.a["teclado"][clave] = v
        self.k.luz(autoapagado=clave == "autoapagado")

    def apagar(self):
        self.cambia("brillo", 0 if self.k.a["teclado"]["brillo"] else 100)

    def color(self, h):
        self.k.a["teclado"]["color"] = h
        self.k.luz()
        if h not in [x for x, _ in u.PALETA]:
            self.k.luego("reciente", 1500, lambda: self.reciente(h))

    def reciente(self, h):
        t = self.k.a["teclado"]
        t["recientes"] = ([h] + [x for x in t["recientes"] if x != h])[:8]
        self.k.guardar()

    def hs(self):
        if not self._mudo:
            self._propio = True
            self.color(u.hsv(self.tono.get_value(), self.sat.get_value()))
            self._propio = False

    def color_modo(self, m, c_):
        self.k.a["teclado"]["colores_modo"][m] = "#%02X%02X%02X" % tuple(round(x * 255) for x in (c_.red, c_.green, c_.blue))
        self.k.luz()

    def salvar(self):
        t = self.k.a["teclado"]
        t["perfiles"].append({"nombre": self.nom.get_text().strip() or f"{hw.EFECTOS[t['efecto']][1]} {len(t['perfiles']) + 1}",
                              **{x: t[x] for x in ("efecto", "color", "brillo", "velocidad", "direccion")}})
        self.nom.set_text("")
        self.k.guardar()

    def aplica_pre(self, p):
        self.k.a["teclado"].update({x: p[x] for x in ("efecto", "color", "brillo", "velocidad", "direccion")}, fuente="efecto")
        self.k.luz()

    def borra_pre(self, i):
        del self.k.a["teclado"]["perfiles"][i]
        self.k.guardar()

    def reconectar(self):
        self.k.luz(0, True)
        self.k.refrescar()

    # ------------------------------------------------ pintar
    _propio = False

    def estado(self):
        k, t = self.k, self.k.a["teclado"]
        self._mudo = True
        self.info.set_text(f"Controlador ITE detectado (firmware {k.firmware})" if k.firmware else "No se ha encontrado el controlador de iluminación")
        _, _, con_color, con_vel, con_dir = hw.EFECTOS[t["efecto"]]
        ef = t["fuente"] == "efecto"
        self.br.pon(t["brillo"]), self.br_t.set_text(f"{t['brillo']} %"), self.vel.pon(t["velocidad"]), self.dir.pon(t["direccion"])
        self.f_vel.set_visible(bool(ef and con_vel)), self.f_dir.set_visible(bool(ef and con_dir))
        self.b_luz.get_child().get_last_child().set_text("Apagar la luz" if t["brillo"] else "Encender la luz")
        for x in self.fuentes:
            x.pon(x.v == t["fuente"])
        for x in self.efs:
            x.pon(x.v == t["efecto"])
        self.z_ef.set_visible(ef), self.z_col.set_visible(bool(ef and con_color)), self.z_modo.set_visible(t["fuente"] == "modo")
        self.nota.set_visible(t["fuente"] in ("temperatura", "bateria"))
        for x in self.mu:
            x.pon(x.color == t["color"])
        if self._rec != t["recientes"]:
            self._rec = list(t["recientes"])
            u.vaciar(self.rec)
            for h in self._rec:
                self.rec.append(u.Muestra(h, h, self.color))
        x = self.rec.get_first_child()
        while x:
            x.pon(x.color == t["color"])
            x = x.get_next_sibling()
        self.z_rec.set_visible(bool(self._rec))
        h, s = u.tono_sat(t["color"])
        if not self._propio:
            if s > 0:
                self.tono.pon(h)
            self.sat.pon(s)
        puro = u.hsv(self.tono.get_value(), 100)
        self._css_sat.load_from_string(f".a16 scale.intensidad > trough {{ min-height:10px; border-radius:5px; background:linear-gradient(to right,#FFF,{puro}); }}")
        self.bola.pon(False, t["color"])
        if self.hex.get_text().upper() != t["color"] and not self.hex.has_focus() and not (self.hex.get_first_child() and self.hex.get_first_child().has_focus()):
            self.hex.set_text(t["color"])
        for m, d in self.cm.items():
            r = Gdk.RGBA()
            r.parse(t["colores_modo"][m])
            if not d.get_rgba().equal(r):
                d.set_rgba(r)
        self.off.pon(t["apagar_bateria"]), self.brb.pon(t["brillo_bateria"]), self.aoff.pon(t["autoapagado"])
        self.f_brb.sub.set_text(f"Hasta el {t['brillo_bateria']} %")
        if self._pre != t["perfiles"]:
            self._pre = c.copy.deepcopy(t["perfiles"])
            u.vaciar(self.pres)
            if self._pre:
                self.pres.append(u.fluido([self.tarj_pre(i, p) for i, p in enumerate(self._pre)]))
        self._mudo = False
        self.pinta_vista()

    def tarj_pre(self, i, p):
        cont = hw.EFECTOS[p["efecto"]]
        return tarjeta(caja(u.Muestra(p["color"] if cont[2] else "#C83CFF", p["nombre"], lambda _: self.aplica_pre(p), 26),
                            caja(texto(p["nombre"], "fuerte", ajusta=False), texto(f"{cont[1]} · {p['brillo']} %", "detalle", ajusta=False)),
                            boton("Aplicar", lambda: self.aplica_pre(p)), boton("", lambda: self.borra_pre(i), "delete", ayuda="Borrar perfil"), v=False, sep=8),
                       (8, 8, 8, 8), "baldosa")

    def pinta_vista(self):
        k, t = self.k, self.k.a["teclado"]
        ef, col, br, *_ = hw.resolver_teclado(t, k.ac, k.modo, (k.s or {}).get("cpu_temp"), k.b["porcentaje"])
        self.vista.pon(u.ARCOIRIS if not hw.EFECTOS[ef][2] else (col,), br / 100)

    def sensores(self):
        if self.k.a["teclado"]["fuente"] in ("temperatura", "bateria"):
            self.pinta_vista()


class Bateria(Pagina):
    titulo = "Batería"

    def monta(self):
        self.sub = self.pon(texto("", "pista"), 2)
        self.carga, self.salud, self.ciclos = dato("battery-charge", "Carga"), dato("heart-pulse", "Salud", color_icono="acento"), dato("arrow-repeat-all", "Ciclos de carga", False, "acento")
        self.salud.l2.set_text("Capacidad real frente a la de fábrica")
        self.ciclos.l1.set_text("Una batería de portátil suele aguantar entre 500 y 1000 ciclos")
        self.pon(u.rejilla((self.carga, self.salud, self.ciclos), 3, 12), 12)
        self.seccion("Cargar hasta")
        self.ops = []
        for v in (60, 70, 80, 90, 100):
            s = {80: "Recomendado", 100: "Sin límite"}.get(v)
            b = u.Elige(caja(texto(f"{v} %", "fuerte", xalign=.5), texto(s, "detalle", xalign=.5) if s else None, m=(6, 12, 6, 12), valign=Gtk.Align.CENTER),
                        lambda v=v: self.k.pon("carga", v, True), f"Cargar hasta el {v} %")
            b.set_size_request(82, 48)
            b.v = v
            self.ops.append(b)
        self.pon(u.fluido(self.ops))
        self.pon(texto("Si casi siempre lo tienes enchufado, cargar hasta el 80 % alarga mucho la vida de la batería. Antes de un viaje, ponlo al 100 %. "
                       "Lo aplica la propia BIOS, así que funciona aunque cierres la app.", "pista"), 10)
        self.seccion("Consumo")
        self.g = u.Grafica("W", u.BIEN, 150)
        u.nombrar(self.g, "Gráfica de consumo")
        self.pon(grafica(None, "Vatios que entran (cargando) o salen (con batería), últimos 5 minutos", self.g))

    def estado(self):
        for b in self.ops:
            b.pon(b.v == self.k.a["carga"]), b.set_sensitive(self.k.modulo == "activo")

    def sensores(self):
        k, b = self.k, self.k.b
        self.sub.set_text(frase_corriente(k))
        pinta_bateria(self.carga, k)
        s = b["salud"]
        self.salud.cifra.set_text("—" if s is None else f"{s} %"), self.salud.nivel.pon(s or 0, u.BIEN if (s or 0) > 70 else u.TIBIO)
        if b["wh"]:
            self.salud.l1.set_text("{} de {} Wh".format(*(str(x).replace(".", ",") for x in b["wh"])))
        self.ciclos.cifra.set_text("—" if b["ciclos"] is None else str(b["ciclos"]))
        self.g.pon(k.vatios)


class Pantalla(Pagina):
    titulo = "Pantalla"

    def monta(self):
        k = self.k
        self.sub = self.pon(texto("", "pista"), 2)
        self.seccion("Frecuencia de refresco", 16)
        self.z, self._d = self.pon(caja()), None
        self.ops = []
        self.pon(texto("165 Hz se ve mucho más fluido; 60 Hz ahorra batería.", "pista"), 8)
        self.auto = u.Interruptor(self.pon_auto)
        self.pon(fila("flash-auto", "Cambiar sola según la corriente", "Al enchufar y al desenchufar se aplica la frecuencia elegida abajo (con A16 Control en la bandeja)", self.auto), 12)
        self.lac, self.ldc = u.Lista([], lambda v: self.frec("hz_ac", v), 140), u.Lista([], lambda v: self.frec("hz_dc", v), 140)
        self.pon(u.rejilla((fila("plug-connected", "Enchufado", None, self.lac), fila("battery-saver", "Con batería", None, self.ldc)), 2, 10), 6)
        self.seccion("Brillo")
        self.br, self.br_t = u.Deslizador(5, 100, self.brillo), texto("", "fuerte", ajusta=False, width_chars=6, xalign=1)
        u.nombrar(self.br, "Brillo de la pantalla")
        self.pon(tarjeta(caja(icono("brightness-high", 20), self.br, self.br_t, v=False, sep=10), (10, 16, 10, 16)))

    def brillo(self, v):
        self.br_t.set_text(f"{v} %")
        self.k.pon_brillo(v)

    def pon_auto(self, v):
        self.k.pon("hz_auto", v)
        if v:
            self.k.hz_segun_corriente()

    def frec(self, cual, v):
        self.k.pon(cual, v)
        if self.k.a["hz_auto"]:
            self.k.hz_segun_corriente()

    def estado(self):
        k = self.k
        self.sub.set_text(f"Pantalla del portátil: {k.tam} a {k.hz} Hz" if k.hz else "La pantalla del portátil está apagada")
        if self._d != k.hz_disp:
            self._d = k.hz_disp
            self.ops = []
            for h in k.hz_disp:
                b = u.Elige(texto(f"{h} Hz", "fuerte", xalign=.5), lambda h=h: k.pon_hz(h), f"{h} hercios")
                b.set_size_request(84, 34)
                b.v = h
                self.ops.append(b)
            u.vaciar(self.z)
            self.z.append(u.fluido(self.ops))
            for l in (self.lac, self.ldc):
                l.opciones([(0, "La máxima")] + [(h, f"{h} Hz") for h in k.hz_disp])
        for b in self.ops:
            b.pon(b.v == k.hz)
        self.auto.pon(k.a["hz_auto"]), self.lac.pon(k.a["hz_ac"]), self.ldc.pon(k.a["hz_dc"])
        self.lac.set_sensitive(k.a["hz_auto"]), self.ldc.set_sensitive(k.a["hz_auto"])
        if k.brillo is not None and "brillo" not in k._pend:
            self.br.pon(k.brillo), self.br_t.set_text(f"{k.brillo} %")


MINUTOS = [(0, "Nunca")] + [(m, f"{m} min") for m in (5, 10, 15, 20, 30, 45, 60, 120)]


def con_valor(v):
    return sorted(set(MINUTOS) | {(v, f"{v} min")}) if v not in dict(MINUTOS) else MINUTOS


class Sistema(Pagina):
    titulo = "Sistema"
    INTER = (("fn_lock", "Fn Lock", "Las teclas F1–F12 hacen su función especial sin pulsar Fn"),
             ("power_led", "LED de encendido", "Luz del botón de encendido"), ("battery_led", "LED de batería", "Luz de estado de carga"),
             ("boot_animation", "Animación de arranque", "Logo animado al encender el portátil"))

    def monta(self):
        k = self.k
        self.pon(texto("Ajustes de la BIOS del portátil y de la suspensión. Solo aparecen los que tu modelo admite.", "pista"), 2)
        self.z = self.pon(caja())
        self.z.append(texto("Teclado y luces", "seccion", margin_top=16, margin_bottom=8))
        self.sw = {}
        for i, t, s in self.INTER:
            self.sw[i] = u.Interruptor(lambda v, i=i: k.pon_inter(i, v))
            f = fila(None, t, s, self.sw[i])
            f.set_margin_bottom(6)
            self.sw[i].f = f
            self.z.append(f)
        self.seccion("Suspensión y bloqueo", 18)
        L = lambda clave: u.Lista(MINUTOS, lambda v: k.pon_suspension(**{clave: v}), 150)
        self.sus = {x: L(x) for x in ("corriente", "bateria", "pantalla")}
        self.tapa = u.Lista([("bloquear", "Bloquear"), ("suspender", "Suspender")], lambda v: k.pon_suspension(tapa=v), 150)
        for i, (ic, t, s, w) in enumerate((("plug-connected", "Suspender enchufado", "Si no lo usas durante este tiempo", self.sus["corriente"]),
                                           ("sleep", "Suspender con batería", "Si no lo usas durante este tiempo", self.sus["bateria"]),
                                           ("lock-closed", "Apagar y bloquear la pantalla", "Solo la pantalla: el equipo sigue encendido", self.sus["pantalla"]),
                                           ("laptop", "Al cerrar la tapa enchufado", "Con batería siempre se suspende", self.tapa))):
            self.pon(fila(ic, t, s, w), 6 if i else 0)
        self.seccion("Inicio")
        self.arr = u.Interruptor(self.arranque)
        self.pon(fila("power", "Abrir al iniciar sesión", "Se queda en la bandeja. Los modos, la luz y la carga se reponen al arrancar aunque no lo actives", self.arr))

    def arranque(self, v):
        try:
            c.pon_arranque(v)
        except OSError as e:
            self.k.emit("fallo", str(e))
        self.estado()

    def estado(self):
        k = self.k
        for i, w in self.sw.items():
            w.f.set_visible(k.inter[i] is not None), w.pon(k.inter[i])
        self.z.set_visible(any(v is not None for v in k.inter.values()))
        for x, w in self.sus.items():
            v = k.susp[x]
            if v not in w.valores:
                w.opciones(con_valor(v))
            w.pon(v)
        self.tapa.pon(k.susp["tapa"]), self.arr.pon(c.arranca_sola())


class Ajustes(Pagina):
    titulo = "Ajustes"

    def monta(self):
        k, v = self.k, self.v
        self.seccion("Apariencia y avisos", 16)
        self.tema = u.Lista([("sistema", "Como el sistema"), ("oscuro", "Oscuro"), ("claro", "Claro")], lambda x: (k.pon("tema", x), v.app.tema()))
        self.pon(fila("dark-theme", "Tema", None, self.tema))
        self.ac = [u.Muestra(v.app.acento_sistema() if h == "sistema" else h, n, lambda _, h=h: (k.pon("acento", h), v.app.tema())) for h, n in u.ACENTOS]
        for m, (h, _) in zip(self.ac, u.ACENTOS):
            m.v = h
        self.pon(tarjeta(caja(icono("color", 20),
                              caja(texto("Color de acento", "fuerte"), texto("Botones, selecciones e interruptores. Los colores salen del logo; el primero es el del sistema.", "pista"),
                                   u.margen(u.fluido(self.ac), (8, 0, 0, 0)), hexpand=True), v=False, sep=14)), 6)
        self.av = u.Interruptor(lambda x: k.pon("avisar", x))
        self.pon(fila("alert", "Avisar al enchufar y desenchufar", "Muestra qué modo se ha puesto y qué ha pasado con la gráfica", self.av), 6)
        self.avc = u.Interruptor(lambda x: k.pon("avisar_clave", x))
        self.pon(fila("warning", "Avisar si falta la clave MOK", "Al iniciar sesión, si el arranque seguro bloquea el módulo de ventiladores y potencia", self.avc), 6)
        self.seccion("Atajos de teclado")
        self.at = u.Interruptor(self.atajos)
        self.pon(fila("keyboard", "Usar los atajos", "Se añaden a los atajos personalizados de Ubuntu; funcionan aunque la app esté cerrada", self.at))
        g = Gtk.Grid(row_spacing=10, column_spacing=40)
        for i, (l, n, _) in enumerate(c.ATAJOS):
            g.attach(texto(f"Ctrl + Alt + {l.upper()}", "tecla"), 0, i, 1, 1), g.attach(texto(n), 1, i, 1, 1)
        self.pon(tarjeta(g, (18, 16, 18, 16)), 6)
        self.seccion("Copia de seguridad")
        self.pon(caja(boton("Exportar ajustes…", self.exportar, "arrow-upload"), boton("Importar ajustes…", self.importar, "arrow-download"), v=False, sep=8))
        self.seccion("Si algo falla")
        self.pon(caja(boton("Diagnóstico", self.diagnostico, "bug"), boton("Abrir carpeta del registro", lambda: v.abrir(GLib.filename_to_uri(c.DIR)), "folder-open"),
                      boton("Volver a aplicar todo", lambda: (k.aplicar(True), k.luz(0, True)), "arrow-clockwise"), v=False, sep=8))
        self.seccion("Actualizaciones")
        self.bu = u.Interruptor(lambda x: k.pon("buscar_version", x))
        self.pon(fila("arrow-sync", "Buscar versiones nuevas cada día", "Solo mira la última versión publicada en GitHub; no envía ningún dato tuyo.", self.bu))
        self.ver = texto(f"Tienes la versión {c.VERSION}", "pista", hexpand=True, valign=Gtk.Align.CENTER)
        self.pon(caja(boton("Buscar ahora", self.buscar, "arrow-sync"), self.ver, v=False, sep=12), 10)
        self.seccion("Acerca de")
        self.pon(tarjeta(caja(texto(f"A16 Control para Linux {c.VERSION}", "fuerte"),
                              texto("Proyecto no oficial, sin relación con GIGABYTE. Es la versión para Linux de A16 Control. Úsalo bajo tu responsabilidad. "
                                    "Probado en el GIGABYTE GAMING A16 3WH con Ubuntu 26.04.", "pista"), texto(f"Este equipo: {c.equipo()}", "pista"),
                              caja(boton("Página en GitHub", lambda: v.abrir(f"https://github.com/{c.REPO}"), "open"),
                                   boton("Novedades", lambda: v.abrir(f"https://github.com/{c.REPO}/releases"), "document-text"),
                                   boton("Versión para Windows", lambda: v.abrir(f"https://github.com/{c.REPO_WINDOWS}"), "window"), v=False, sep=8, margin_top=10), sep=4)))

    def atajos(self, si):
        c.pon_atajos(si)
        self.k.emit("estado")

    def buscar(self):
        self.ver.set_text("Buscando…")
        self.k.buscar_version(True, lambda r, e: self.ver.set_text(str(e) if e else f"Hay una versión nueva: {r[0]} (botón en Inicio)" if r else f"Tienes la última versión ({c.VERSION})"))

    def _filtro(self):
        f = Gtk.FileFilter(name="Ajustes (*.json)")
        f.add_suffix("json")
        l = Gio.ListStore.new(Gtk.FileFilter)
        l.append(f)
        return l

    def exportar(self):
        def fin(d, r):
            try:
                with open(d.save_finish(r).get_path(), "w") as f:
                    json.dump({x: y for x, y in self.k.a.items() if x not in ("ventana", "ultima_busqueda")}, f, ensure_ascii=False, indent=1)
                self.v.decir("Ajustes exportados")
            except GLib.Error:
                pass
            except OSError as e:
                self.k.emit("fallo", str(e))
        Gtk.FileDialog(initial_name="A16Control-ajustes.json", filters=self._filtro()).save(self.v, None, fin)

    def importar(self):
        def fin(d, r):
            try:
                with open(d.open_finish(r).get_path()) as f:
                    d = hw.cargar_json(f.read(200_000))
            except GLib.Error:
                return
            except (OSError, ValueError, c.Fallo) as e:
                return self.k.emit("fallo", f"El archivo no es válido ({e})")
            if "modo_ac" not in d:
                return self.k.emit("fallo", "El archivo no es de A16 Control para Linux")
            self.k.a = c.sanear(d)
            self.v.app.tema()
            self.k.luz(0, True), self.k.aplicar(True)
            self.v.decir("Ajustes importados y aplicados")
        Gtk.FileDialog(filters=self._filtro()).open(self.v, None, fin)

    def diagnostico(self):
        a = c.copy.deepcopy(self.k.a)

        def fin(t, e):
            t = t or str(e)
            d = Adw.Dialog(title="Diagnóstico", content_width=760, content_height=560)
            tv = Gtk.TextView(editable=False, monospace=True, left_margin=14, right_margin=14, top_margin=10, bottom_margin=10, wrap_mode=Gtk.WrapMode.WORD_CHAR)
            tv.get_buffer().set_text(t)
            hb = Adw.HeaderBar()
            hb.pack_start(boton("Copiar", lambda: self.v.copiar(t), "copy"))
            tb = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=tv, vexpand=True), css_classes=["a16"])
            tb.add_top_bar(hb)
            d.set_child(tb)
            d.present(self.v)
        self.k.hilo(lambda: c.diagnostico(a), fin)

    def estado(self):
        a = self.k.a
        self.tema.pon(a["tema"]), self.av.pon(a["avisar"]), self.avc.pon(a["avisar_clave"]), self.bu.pon(a["buscar_version"]), self.at.pon(c.atajos_puestos())
        for m in self.ac:
            m.pon(m.v == a["acento"])


PAGINAS = (("inicio", "Inicio", "home", Inicio), ("rendimiento", "Rendimiento", "top-speed", Rendimiento), ("grafica", "Gráfica", "developer-board", Grafica),
           ("teclado", "Teclado", "keyboard", Teclado), ("bateria", "Batería", "battery-charge", Bateria), ("pantalla", "Pantalla", "desktop", Pantalla),
           ("sistema", "Sistema", "wrench", Sistema), ("ajustes", "Ajustes", "settings", Ajustes))


class Panel(Gtk.Window):
    """Panel rapido de la bandeja."""

    def __init__(self, app):
        super().__init__(application=app, title="A16 Control", decorated=False, resizable=False, css_classes=["a16", "panel"])
        self.k = k = app.k
        self.corr = texto("", "pista", valign=Gtk.Align.CENTER)
        self.d = [texto("—", "medio", ajusta=False) for _ in range(3)]
        mini = [tarjeta(caja(texto(n, "pista"), w), (8, 10, 8, 10)) for n, w in zip(("CPU", "GPU", "Ventiladores"), self.d)]
        self.est, self.sw, self.auto = texto("", "pista"), u.Interruptor(lambda v: k.pon_gpu(despierta=v)), u.Interruptor(lambda v: k.pon_gpu(auto=v))
        u.nombrar(self.sw, "Mantener despierta la gráfica NVIDIA"), u.nombrar(self.auto, "Gráfica automática")
        gpu = tarjeta(caja(caja(caja(texto("Gráfica NVIDIA", "fuerte"), self.est, hexpand=True), self.sw, v=False),
                           caja(texto("Automática según la corriente", "pista", hexpand=True, valign=Gtk.Align.CENTER), self.auto, v=False, margin_top=10)), (12, 12, 12, 12))
        self.modo, self.zm, self._ac = texto("", "pista", ajusta=False), caja(), None
        self.br, self.br_t = u.Deslizador(0, 100, self.luz), texto("", ajusta=False, width_chars=6, xalign=1)
        u.nombrar(self.br, "Luz del teclado")
        b = boton("Abrir A16 Control", lambda: (self.set_visible(False), app.abrir()), "open", True)
        self.set_child(caja(caja(texto("A16 Control", "medio", hexpand=True), self.corr, v=False), u.margen(u.rejilla(mini, 3, 6), (12, 0, 0, 0)), u.margen(gpu, (8, 0, 0, 0)),
                            caja(texto("Modo", "fuerte", hexpand=True), self.modo, v=False, m=(12, 0, 6, 0)), self.zm, texto("Luz del teclado", "fuerte", margin_top=14),
                            caja(self.br, self.br_t, v=False), u.margen(b, (10, 0, 0, 0)), m=(16, 16, 16, 16), width_request=340))
        b.set_valign(Gtk.Align.FILL)
        self.connect("notify::is-active", lambda *_: self.is_active() or self.set_visible(False))
        self.connect("close-request", lambda *_: self.set_visible(False) or True)
        e = Gtk.EventControllerKey()
        e.connect("key-pressed", lambda _, t, *x: t == Gdk.KEY_Escape and (self.set_visible(False) or True))
        self.add_controller(e)
        self._h = [k.connect("estado", lambda _: self.pinta()), k.connect("sensores", lambda _: self.pinta())]

    def luz(self, v):
        self.k.a["teclado"]["brillo"] = v
        self.k.luz()

    def pinta(self):
        k = self.k
        self.corr.set_text(frase_corriente(k))
        for w, t in zip(self.d, (grados(k.s["cpu_temp"]) if k.s else "—", frase_gpu_temp(k), frase_rpm(k))):
            w.set_text(t)
        self.est.set_text(frase_gpu(k)), self.sw.pon(k.gpu_despierta), self.auto.pon(k.a["gpu_auto"]), self.modo.set_text(hw.NOMBRES[k.modo])
        if self._ac != k.ac:
            self._ac = k.ac
            u.vaciar(self.zm)
            self.ps = [pastilla_modo(k, m, True) for m in (hw.MODOS if k.ac else hw.MODOS[:2])]
            self.zm.append(u.rejilla(self.ps, len(self.ps)))
        for p in self.ps:
            p.pon(p.modo == k.modo)
        v = k.a["teclado"]["brillo"]
        self.br.pon(v), self.br_t.set_text(f"{v} %")
