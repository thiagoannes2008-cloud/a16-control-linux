# SPDX-License-Identifier: MIT
"""Icono de la bandeja: StatusNotifierItem con menu (com.canonical.dbusmenu), sin dependencias."""
import os

import cairo
from gi.repository import Gio, GLib

import a16hw as hw

XML = """<node><interface name="org.kde.StatusNotifierItem">
<property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/><property name="Title" type="s" access="read"/>
<property name="Status" type="s" access="read"/><property name="IconName" type="s" access="read"/><property name="IconPixmap" type="a(iiay)" access="read"/>
<property name="ToolTip" type="(sa(iiay)ss)" access="read"/><property name="ItemIsMenu" type="b" access="read"/><property name="Menu" type="o" access="read"/>
<method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
<signal name="NewIcon"/><signal name="NewToolTip"/></interface>
<interface name="com.canonical.dbusmenu">
<property name="Version" type="u" access="read"/><property name="Status" type="s" access="read"/><property name="TextDirection" type="s" access="read"/><property name="IconThemePath" type="as" access="read"/>
<method name="GetLayout"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/><arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/></method>
<method name="GetGroupProperties"><arg type="ai" direction="in"/><arg type="as" direction="in"/><arg type="a(ia{sv})" direction="out"/></method>
<method name="GetProperty"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
<method name="Event"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/><arg type="u" direction="in"/></method>
<method name="EventGroup"><arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/></method>
<method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
<method name="AboutToShowGroup"><arg type="ai" direction="in"/><arg type="ai" direction="out"/><arg type="ai" direction="out"/></method>
<signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal></interface></node>"""
VIG = "org.kde.StatusNotifierWatcher"


def dibujo(despierta, modo, n=44):
    """Verde con la grafica despierta, gris dormida; la letra es el modo (como en Windows)."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n)
    cr = cairo.Context(s)
    r, l = n * .26, n - 2
    for x, y, a in ((l - r, 1 + r, -90), (l - r, l - r, 0), (1 + r, l - r, 90), (1 + r, 1 + r, 180)):
        cr.arc(x, y, r, a * 3.14159 / 180, (a + 90) * 3.14159 / 180)
    cr.close_path()
    cr.set_source_rgb(*((118 / 255, 185 / 255, 0) if despierta else (112 / 255, 122 / 255, 140 / 255)))
    cr.fill()
    letra = dict(zip(hw.MODOS, "SEGTP"))[modo]
    cr.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(n * .62)
    e = cr.text_extents(letra)
    cr.move_to((n - e.width) / 2 - e.x_bearing, (n - e.height) / 2 - e.y_bearing)
    cr.set_source_rgb(1, 1, 1)
    cr.show_text(letra)
    s.flush()
    d = bytearray(s.get_data())                      # BGRA nativo -> ARGB en orden de red
    d[0::4], d[1::4], d[2::4], d[3::4] = d[3::4], d[2::4], d[1::4], d[0::4]
    return (n, n, bytes(d))


class Bandeja:
    def __init__(self, app):
        self.app, self.k, self.rev, self.hay = app, app.k, 1, False
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        n = Gio.DBusNodeInfo.new_for_xml(XML)
        self.nombre = f"org.kde.StatusNotifierItem-{os.getpid()}-1"
        for ruta, i in (("/StatusNotifierItem", n.interfaces[0]), ("/MenuBar", n.interfaces[1])):
            self.bus.register_object(ruta, i, self._llama, self._lee, None)
        Gio.bus_own_name_on_connection(self.bus, self.nombre, 0, None, None)
        Gio.bus_watch_name_on_connection(self.bus, VIG, 0, self._vigila, lambda *_: setattr(self, "hay", False))
        self._firma = None
        self.menu()
        self.k.connect("estado", lambda _: self.cambia())
        self.k.connect("sensores", lambda _: self.cambia())

    def _vigila(self, *_):
        def fin(b, r):
            try:
                b.call_finish(r)
                self.hay = True
            except GLib.Error:
                self.hay = False
        self.bus.call(VIG, "/StatusNotifierWatcher", VIG, "RegisterStatusNotifierItem", GLib.Variant("(s)", (self.nombre,)), None, 0, -1, None, fin)

    @property
    def despierta(self):
        return bool(self.k.s and self.k.s["nvidia"]["estado"] == "activa")

    def menu(self):
        k, V = self.k, lambda s: GLib.Variant("s", s)
        self.items, ids = {}, iter(range(1, 99))

        def pon(t, f=None, marca=None, radio=False, activo=True):
            p = {"label": V(t.replace("_", "__"))}
            if marca is not None:
                p.update({"toggle-type": V("radio" if radio else "checkmark"), "toggle-state": GLib.Variant("i", int(marca))})
            if not activo:
                p["enabled"] = GLib.Variant("b", False)
            self.items[next(ids)] = (p, f)

        def raya():
            self.items[next(ids)] = ({"type": V("separator")}, None)
        pon(("Enchufado" if k.ac else "Con batería") + f" · {k.b['porcentaje']} %", activo=False)
        raya()
        for m in (hw.MODOS if k.ac else hw.MODOS[:2]):
            pon(hw.NOMBRES[m], lambda m=m: k.pon_modo(k.ac, m), m == k.modo, True)
        raya()
        pon("Mantener despierta la NVIDIA", lambda: k.pon_gpu(despierta=not k.gpu_despierta), k.gpu_despierta)
        pon("Luz del teclado", self.luz, bool(k.a["teclado"]["brillo"]))
        raya()
        pon("Panel rápido", self.app.panel_rapido)
        pon("Abrir A16 Control", self.app.abrir)
        pon("Salir", self.app.salir)

    def luz(self):
        t = self.k.a["teclado"]
        t["brillo"] = 0 if t["brillo"] else 100
        self.k.luz(0)

    def cambia(self):
        k = self.k
        f = (k.ac, k.modo, k.gpu_despierta, self.despierta, bool(k.a["teclado"]["brillo"]), k.b["porcentaje"])
        if f == self._firma:
            return
        self._firma = f
        self.menu()
        self.rev += 1
        for ruta, i, s, a in (("/MenuBar", "com.canonical.dbusmenu", "LayoutUpdated", GLib.Variant("(ui)", (self.rev, 0))),
                              ("/StatusNotifierItem", "org.kde.StatusNotifierItem", "NewIcon", None), ("/StatusNotifierItem", "org.kde.StatusNotifierItem", "NewToolTip", None)):
            self.bus.emit_signal(None, ruta, i, s, a)

    def _lee(self, _b, _s, _o, _i, p):
        pix = GLib.Variant("a(iiay)", [dibujo(self.despierta, self.k.modo)]) if p == "IconPixmap" else None
        return pix or {"Category": GLib.Variant("s", "Hardware"), "Id": GLib.Variant("s", "a16-control"), "Title": GLib.Variant("s", "A16 Control"),
                       "Status": GLib.Variant("s", "Active" if _i.endswith("Item") else "normal"), "IconName": GLib.Variant("s", ""),
                       "ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], "A16 Control", "Modo " + hw.NOMBRES[self.k.modo])),
                       "ItemIsMenu": GLib.Variant("b", False), "Menu": GLib.Variant("o", "/MenuBar"), "Version": GLib.Variant("u", 3),
                       "TextDirection": GLib.Variant("s", "ltr"), "IconThemePath": GLib.Variant("as", [])}.get(p)

    def _evento(self, i, que):
        f = self.items.get(i, (None, None))[1]
        if que == "clicked" and f:
            GLib.idle_add(lambda: f() and False)

    def _llama(self, _b, _s, _o, _i, m, a, inv):
        x, r = a.unpack(), None
        if m == "GetLayout":
            hijos = [GLib.Variant("(ia{sv}av)", (i, p, [])) for i, (p, _) in self.items.items()] if x[0] == 0 else []
            r = GLib.Variant("(u(ia{sv}av))", (self.rev, (x[0], {"children-display": GLib.Variant("s", "submenu")} if x[0] == 0 else self.items.get(x[0], ({},))[0], hijos)))
        elif m == "GetGroupProperties":
            r = GLib.Variant("(a(ia{sv}))", ([(i, self.items[i][0]) for i in (x[0] or self.items) if i in self.items],))
        elif m == "GetProperty":
            r = GLib.Variant("(v)", (self.items.get(x[0], ({},))[0].get(x[1], GLib.Variant("s", "")),))
        elif m == "Event":
            self._evento(x[0], x[1])
        elif m == "EventGroup":
            for e in x[0]:
                self._evento(e[0], e[1])
            r = GLib.Variant("(ai)", ([],))
        elif m == "AboutToShow":
            r = GLib.Variant("(b)", (False,))
        elif m == "AboutToShowGroup":
            r = GLib.Variant("(aiai)", ([], []))
        elif m == "Activate":
            self.app.abrir()
        elif m in ("SecondaryActivate", "ContextMenu"):
            self.app.panel_rapido()
        inv.return_value(r)
