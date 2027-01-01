# SPDX-License-Identifier: MIT
"""Piezas de la interfaz: estilo Fluent, tarjetas, interruptores, graficas y dibujo del teclado."""
import math

import cairo
from gi.repository import Gdk, GLib, Gtk, Pango

import a16hw as hw

COLOR_MODO = {"silencioso": "#2ECC8F", "equilibrado": "#3AA8FF", "gaming": "#9B7BFF", "turbo": "#FF7043", "personalizado": "#F062C0"}
ICONO_MODO = {"silencioso": "leaf-one", "equilibrado": "circle-half-fill", "gaming": "games", "turbo": "rocket", "personalizado": "toolbox"}
ICONO_EFECTO = {"estatico": "lightbulb", "respiracion": "heart-pulse", "ola": "weather-squalls", "arcoiris": "color", "neon": "sparkle",
                "onda": "drop", "lluvia": "weather-rain", "fundido": "keyboard", "destello": "keyboard", "rotacion": "arrow-clockwise",
                "circular": "arrow-clockwise", "marquesina": "flash", "hedge": "flash"}
BIEN, TIBIO, CALIENTE = "#2ECC8F", "#F2A93B", "#F25C54"
ACENTOS = (("sistema", "Como el sistema"), ("#1FB6FF", "Cian A16"), ("#3B82F6", "Azul"), ("#8B5CF6", "Violeta"), ("#EC4899", "Rosa"),
           ("#EF4444", "Rojo"), ("#F97316", "Naranja"), ("#EAB308", "Ámbar"), ("#10B981", "Verde"))
PALETA = (("#FFFFFF", "Blanco"), ("#FFB4C8", "Rosa claro"), ("#FF3CA0", "Rosa"), ("#FF1E3C", "Rojo"), ("#FF7A00", "Naranja"),
          ("#FFD200", "Amarillo"), ("#76B900", "Verde lima"), ("#00D27A", "Verde"), ("#00E5C8", "Turquesa"), ("#00C8FF", "Cian"),
          ("#2E7DFF", "Azul"), ("#7A3CFF", "Violeta"), ("#C83CFF", "Morado"))
ARCOIRIS = ("#FF1E3C", "#FF7A00", "#FFD200", "#00D27A", "#00C8FF", "#2E7DFF", "#C83CFF")

OSCURO = dict(fondo="#202020", hoja="#272727", tarjeta="#323232", tarjeta2="#3A3A3A", borde="#1D1D1D", texto="#FFFFFF", texto2="#CFCFCF",
              texto3="#A0A0A0", pista="#9F9F9F", hueco="#454545", control="#3A3A3A", control2="#444444", linea="#3F3F3F", nav="#2D2D2D", pulgar="#454545",
              menu="#2C2C2C", sobre="#000000")
CLARO = dict(fondo="#F3F3F3", hoja="#F9F9F9", tarjeta="#FFFFFF", tarjeta2="#F6F6F6", borde="#E5E5E5", texto="#1B1B1B", texto2="#5D5D5D",
             texto3="#767676", pista="#868686", hueco="#E0E0E0", control="#FDFDFD", control2="#F3F3F3", linea="#E3E3E3", nav="#EAEAEA", pulgar="#FFFFFF",
             menu="#FFFFFF", sobre="#FFFFFF")
tema = dict(OSCURO, acento="#60CDFF", boton="#8FDBFF", oscuro=True)


def mezcla(a, b, t):
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(hw.rgb(a), hw.rgb(b)))


def rgba(h, a=1.0):
    return (*(x / 255 for x in hw.rgb(h)), a)


CSS = """
.a16 {{ background:{fondo}; color:{texto}; font-family:"Segoe UI Variable","Segoe UI","Selawik","Adwaita Sans","Inter",sans-serif; font-size:14px; }}
.a16 .hoja {{ background:{hoja}; border-top-left-radius:8px; }}
.a16 .titulo-ventana {{ font-size:12px; }}
.a16 windowcontrols button {{ min-width:44px; min-height:32px; margin:0; padding:0; border-radius:0; background:none; box-shadow:none; color:{texto}; }}
.a16 windowcontrols button > image {{ background:none; box-shadow:none; }}
.a16 windowcontrols button:hover {{ background:{nav}; }}
.a16 windowcontrols button.close:hover {{ background:#C42B1C; color:#FFF; }}
.a16 .nav {{ min-height:38px; padding:0; margin:1px 5px; border-radius:5px; background:none; border:none; box-shadow:none; font-weight:400; color:{texto}; }}
.a16 .nav:hover {{ background:alpha({nav},.7); }}
.a16 .nav:checked {{ background:{nav}; }}
.a16 .nav .barra {{ min-width:3px; min-height:16px; border-radius:2px; background:transparent; }}
.a16 .nav:checked .barra {{ background:{acento}; }}
.a16 separator.fina {{ background:{linea}; min-height:1px; min-width:1px; }}
.a16 .titulo {{ font-size:28px; font-weight:600; }}
.a16 .seccion {{ font-size:14px; font-weight:600; }}
.a16 .pista {{ font-size:12px; color:{texto2}; }}
.a16 .detalle {{ font-size:11.5px; color:{texto3}; }}
.a16 .fuerte {{ font-weight:600; }}
.a16 .medio {{ font-size:15px; font-weight:600; }}
.a16 .grande {{ font-size:20px; font-weight:600; }}
.a16 .cifra {{ font-size:28px; font-weight:600; font-feature-settings:"tnum"; }}
.a16 .tarjeta {{ background:{tarjeta}; border:1px solid {borde}; border-radius:6px; }}
.a16 .aviso {{ background:{tarjeta}; border:1px solid #F0D000; border-radius:8px; }}
.a16 .baldosa {{ background:{tarjeta2}; border-radius:10px; }}
.a16 .elige {{ background:{tarjeta}; border:2px solid {tarjeta}; outline:none; border-radius:8px; box-shadow:none; padding:0; font-weight:400; color:{texto}; }}
.a16 .tarjeta .elige {{ background:{tarjeta2}; border-color:{tarjeta2}; }}
.a16 .elige:hover {{ background:{tarjeta2}; }}
.a16 .tarjeta .elige:hover {{ background:{control2}; }}
.a16 .elige:checked, .a16 .tarjeta .elige:checked {{ border-color:{acento}; background:{tinte}; }}
.a16 .elige:focus-visible, .a16 .nav:focus-visible, .a16 .boton:focus-visible, .a16 switch:focus-visible, .a16 .muestra:focus-visible {{ outline:2px solid {texto}; outline-offset:1px; }}
.a16 .elige:disabled {{ opacity:.75; }}
.a16 .boton {{ background:{control}; border:1px solid {linea}; border-radius:4px; box-shadow:none; padding:5px 11px; min-height:20px; font-weight:400; color:{texto}; }}
.a16 .boton:hover {{ background:{control2}; }}
.a16 .boton:disabled {{ opacity:.45; }}
.a16 .principal {{ background:{boton}; border-color:{boton}; color:{sobre}; }}
.a16 .principal:hover {{ background:alpha({boton},.9); }}
.a16 .fila-boton {{ padding:0; border-radius:6px; }}
.a16 switch {{ min-width:38px; min-height:18px; border-radius:10px; border:1px solid {pista}; background:none; box-shadow:none; padding:0; margin:0; }}
.a16 switch > image {{ opacity:0; margin:0; padding:0; min-width:0; -gtk-icon-size:1px; }}
.a16 switch > slider {{ min-width:12px; min-height:12px; margin:3px 4px; border-radius:6px; background:{pista}; box-shadow:none; }}
.a16 switch:checked {{ background:{acento}; border-color:{acento}; }}
.a16 switch:checked > slider {{ background:{sobre}; }}
.a16 switch:disabled {{ opacity:.4; }}
.a16 scale {{ padding:8px 10px; }}
.a16 scale > trough {{ min-height:4px; border-radius:2px; background:{pista}; }}
.a16 scale > trough > highlight {{ background:none; min-height:4px; }}
.a16 scale > trough > slider {{ min-width:20px; min-height:20px; margin:-8px; border-radius:10px; box-shadow:none; border:none; outline:none;
  background:radial-gradient(circle closest-side, {acento} 56%, {pulgar} 64%); }}
.a16 scale > trough > slider:hover {{ background:radial-gradient(circle closest-side, {acento} 66%, {pulgar} 74%); }}
.a16 scale:focus-visible > trough > slider {{ outline:2px solid {texto}; }}
.a16 scale:disabled {{ opacity:.4; }}
.a16 scale.tono > trough {{ min-height:10px; border-radius:5px; background:linear-gradient(to right,#F00,#FF0,#0F0,#0FF,#00F,#F0F,#F00); }}
.a16 scale.tono > trough > slider, .a16 scale.intensidad > trough > slider {{ margin:-5px; }}
.a16 entry, .a16 dropdown > button {{ background:{control}; border:1px solid {linea}; border-radius:4px; box-shadow:none; min-height:22px; padding:5px 10px; font-weight:400; outline:none; color:{texto}; }}
.a16 dropdown > button:hover {{ background:{control2}; }}
.a16 entry:focus-within {{ border-bottom:2px solid {acento}; }}
.a16 dropdown:disabled {{ opacity:.45; }}
.a16 popover > contents {{ background:{menu}; color:{texto}; border-radius:8px; }}
.a16 .muestra {{ min-width:28px; min-height:28px; padding:0; border-radius:20px; background:none; border:none; box-shadow:none; }}
.a16 .tecla {{ font-weight:600; }}
.a16 .acento {{ color:{acento}; }}
.a16 .corto {{ font-size:12px; font-weight:600; }}
.a16 .mono {{ font-family:monospace; font-size:12px; }}
.a16 .ok {{ color:#2ECC8F; }} .a16 .tibio {{ color:#F2A93B; }} .a16 .caliente {{ color:#F25C54; }}
"""
CSS += "".join(f".a16 .m-{m} {{{{ color:{c}; }}}} .a16 .b-{m} {{{{ background:alpha({c},.2); border-radius:10px; }}}}\n" for m, c in COLOR_MODO.items())

_css = Gtk.CssProvider()
_dibujos = set()


def aplicar_tema(oscuro, acento):
    """Calcula los tonos igual que Windows: acento aclarado en oscuro, oscurecido en claro."""
    t = OSCURO if oscuro else CLARO
    tema.update(t, oscuro=oscuro, acento=mezcla(acento, "#FFFFFF", .34) if oscuro else mezcla(acento, "#000000", .22),
                boton=mezcla(acento, "#FFFFFF", .5) if oscuro else mezcla(acento, "#000000", .3))
    tema["tinte"] = mezcla(t["tarjeta"], acento, .14)
    _css.load_from_string(CSS.format(**tema))
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), _css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    for d in list(_dibujos):
        d.queue_draw()


# ------------------------------------------------------------------ piezas
def caja(*hijos, v=True, sep=0, css=(), m=None, **kw):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if v else Gtk.Orientation.HORIZONTAL, spacing=sep, css_classes=list(css), **kw)
    for h in hijos:
        if h is not None:
            b.append(h)
    return margen(b, m)


def margen(w, m):
    """m = (arriba, derecha, abajo, izquierda)"""
    if m is not None:
        a, d, b, i = m if isinstance(m, tuple) else (m,) * 4
        w.set_margin_top(a), w.set_margin_end(d), w.set_margin_bottom(b), w.set_margin_start(i)
    return w


def texto(t="", *css, ajusta=True, **kw):
    kw.setdefault("xalign", 0)
    lb = Gtk.Label(label=t, css_classes=list(css), **kw)
    if ajusta:
        lb.set_wrap(True)
        lb.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lb.set_natural_wrap_mode(Gtk.NaturalWrapMode.NONE)
    return lb


def icono(nombre, px=20, *css):
    return Gtk.Image(icon_name=f"a16-{nombre}-symbolic", pixel_size=px, css_classes=list(css), accessible_role=Gtk.AccessibleRole.PRESENTATION)


def tarjeta(hijo, m=(16, 16, 16, 16), css="tarjeta", **kw):
    return caja(margen(hijo, m), css=(css,), **kw)


def baldosa(nombre, modo=None, lado=40, px=22):
    c = Gtk.CenterBox(width_request=lado, height_request=lado, halign=Gtk.Align.START, valign=Gtk.Align.CENTER,
                      css_classes=["b-" + modo] if modo else ["baldosa"])
    c.set_center_widget(icono(nombre, px, *(["m-" + modo] if modo else ["acento"])))
    return c


def nombrar(w, nombre):
    w.update_property([Gtk.AccessibleProperty.LABEL], [nombre])
    return w


def boton(t, al_pulsar, ic=None, principal=False, ayuda=None):
    b = Gtk.Button(css_classes=["boton"] + (["principal"] if principal else []), valign=Gtk.Align.CENTER)
    b.set_child(caja(icono(ic, 16) if ic else None, Gtk.Label(label=t) if t else None, v=False, sep=8, halign=Gtk.Align.CENTER))
    b.connect("clicked", lambda _: al_pulsar())
    if ayuda or t:
        nombrar(b, ayuda or t)
    if ayuda:
        b.set_tooltip_text(ayuda)
    return b


def fila(ic, titulo, sub=None, control=None, **kw):
    """Tarjeta de ajuste: icono, titulo, explicacion y control a la derecha."""
    t = texto(titulo, "fuerte" if sub is not None else "normal")
    s = texto(sub or "", "pista") if sub is not None else None
    col = caja(t, s, sep=1, hexpand=True, valign=Gtk.Align.CENTER)
    if control is not None:
        control.set_valign(Gtk.Align.CENTER)
        nombrar(control, titulo)
    f = tarjeta(caja(icono(ic, 20) if ic else None, col, control, v=False, sep=16), (16, 14, 16, 16 if ic else 14), **kw)
    f.sub, f.tit = s, t
    return f


class Interruptor(Gtk.Switch):
    """Interruptor que distingue entre lo que pulsa el usuario y lo que pone el programa."""

    def __init__(self, al_cambiar, valor=False):
        super().__init__(active=valor, valign=Gtk.Align.CENTER, halign=Gtk.Align.END)
        self._f, self._mudo = al_cambiar, False
        self.connect("notify::active", lambda *_: self._mudo or self._f(self.get_active()))

    def pon(self, v):
        if v is not None and v != self.get_active():
            self._mudo = True
            self.set_active(v)
            self._mudo = False


class Lista(Gtk.DropDown):
    def __init__(self, opciones, al_cambiar, ancho=180):
        super().__init__(width_request=ancho, valign=Gtk.Align.CENTER)
        self._f, self._mudo, self.valores = al_cambiar, False, []
        self.opciones(opciones)
        self.connect("notify::selected", lambda *_: self._cambio())

    def opciones(self, opciones):
        self._mudo = True
        self.valores = [v for v, _ in opciones]
        self.set_model(Gtk.StringList.new([t for _, t in opciones]))
        self._mudo = False

    def _cambio(self):
        i = self.get_selected()
        if not self._mudo and i < len(self.valores):
            self._f(self.valores[i])

    def pon(self, v):
        if v in self.valores and self.valores.index(v) != self.get_selected():
            self._mudo = True
            self.set_selected(self.valores.index(v))
            self._mudo = False


class Deslizador(Gtk.Scale):
    """Sin rueda: desplazar la pagina no debe cambiar ajustes."""

    def __init__(self, lo, hi, al_cambiar, paso=1, css=(), **kw):
        kw.setdefault("hexpand", True)
        super().__init__(draw_value=False, css_classes=list(css), valign=Gtk.Align.CENTER,
                         adjustment=Gtk.Adjustment(lower=lo, upper=hi, step_increment=paso, page_increment=paso * 10), **kw)
        for c in list(self.observe_controllers()):
            if isinstance(c, Gtk.EventControllerScroll):
                self.remove_controller(c)
        self._f, self._mudo = al_cambiar, False
        self.connect("value-changed", lambda *_: self._mudo or self._f(round(self.get_value())))

    def pon(self, v):
        if round(self.get_value()) != v:
            self._mudo = True
            self.set_value(v)
            self._mudo = False


class Elige(Gtk.ToggleButton):
    """Tarjeta seleccionable: el borde indica el valor guardado, no el ultimo clic."""

    def __init__(self, contenido, al_pulsar, nombre, css="elige"):
        super().__init__(css_classes=[css])
        self.set_child(contenido)
        self._sel = False
        nombrar(self, nombre)
        self.connect("clicked", lambda _: (self.set_active(self._sel), al_pulsar()))

    def pon(self, si):
        self._sel = si
        self.set_active(si)


class Dibujo(Gtk.DrawingArea):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.set_draw_func(lambda _, cr, w, h: self.dibuja(cr, w, h))
        self.connect("map", lambda *_: _dibujos.add(self))
        self.connect("unmap", lambda *_: _dibujos.discard(self))


def redondo(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        cr.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
    cr.close_path()


class Nivel(Dibujo):
    """Barra fina de nivel con marca opcional (limite de carga)."""

    def __init__(self):
        super().__init__(height_request=10, hexpand=True)
        self.v, self.color, self.marca = 0, BIEN, None

    def pon(self, v, color, marca=None):
        if (v, color, marca) != (self.v, self.color, self.marca):
            self.v, self.color, self.marca = v, color, marca
            self.queue_draw()

    def dibuja(self, cr, w, h):
        y = h / 2 - 2
        redondo(cr, 0, y, w, 4, 2)
        cr.set_source_rgba(*rgba(tema["hueco"]))
        cr.fill()
        f = max(0, min(100, self.v or 0)) / 100
        if f:
            redondo(cr, 0, y, max(4, w * f), 4, 2)
            cr.set_source_rgba(*rgba(self.color))
            cr.fill()
        if self.marca:
            redondo(cr, w * self.marca / 100 - 1, 0, 2, h, 1)
            cr.set_source_rgba(*rgba(tema["texto"]))
            cr.fill()


class Grafica(Dibujo):
    """Ultimos 5 minutos (150 muestras)."""

    def __init__(self, unidad, color=None, alto=130, minimo=4):
        super().__init__(height_request=alto, hexpand=True, accessible_role=Gtk.AccessibleRole.IMG)
        self.datos, self.unidad, self.color, self.minimo = [], unidad, color, minimo

    def pon(self, datos):
        self.datos = datos
        if self.get_mapped():
            self.queue_draw()

    def dibuja(self, cr, w, h):
        arriba, abajo, der = 24, 20, 8
        cr.set_line_width(1)
        for i in range(1, 4):
            y = round(arriba + (h - arriba - abajo) * i / 4) + .5
            cr.move_to(0, y), cr.line_to(w - der, y)
            cr.set_source_rgba(*rgba(tema["texto"], .07))
            cr.stroke()
        d = [x for x in self.datos if x is not None]
        if len(d) < 2:
            self.rotulo(cr, "Recogiendo datos…", 4, 14)
            return
        lo, hi = min(d), max(d)
        centro, medio = (lo + hi) / 2, max(hi - lo, self.minimo) / 2
        color = self.color or tema["acento"]
        ancho = w - der
        pts = [(ancho * (i + 150 - len(d)) / 149, arriba + (h - arriba - abajo) * (.5 - (v - centro) / medio / 2)) for i, v in enumerate(d)]
        cr.move_to(*pts[0])
        for p in pts[1:]:
            cr.line_to(*p)
        linea = cr.copy_path()
        cr.line_to(pts[-1][0], h - 4), cr.line_to(pts[0][0], h - 4), cr.close_path()
        g = cairo.LinearGradient(0, arriba, 0, h - 4)
        g.add_color_stop_rgba(0, *rgba(color, .42))
        g.add_color_stop_rgba(1, *rgba(color, 0))
        cr.set_source(g)
        cr.fill()
        cr.append_path(linea)
        cr.set_source_rgba(*rgba(color))
        cr.set_line_width(2)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.stroke()
        for r, col in ((5.5, tema["tarjeta"]), (3.5, color)):
            cr.arc(*pts[-1], r, 0, 7)
            cr.set_source_rgba(*rgba(col))
            cr.fill()
        self.rotulo(cr, f"{hi:.0f} {self.unidad}", 4, 14)
        self.rotulo(cr, f"{lo:.0f} {self.unidad}", 4, h - 6)

    def rotulo(self, cr, t, x, y):
        cr.select_font_face("sans-serif")
        o = cairo.FontOptions()
        o.set_antialias(cairo.ANTIALIAS_GRAY)
        cr.set_font_options(o)
        cr.set_font_size(11)
        cr.set_source_rgba(*rgba(tema["texto2"]))
        cr.move_to(x, y)
        cr.show_text(t)


class VistaTeclado(Dibujo):
    FILAS = ([1] * 18, [1] * 13 + [2, 1, 1, 1, 1], [1.5] + [1] * 12 + [1.5, 1, 1, 1, 1], [1.8] + [1] * 11 + [2.2, 1, 1, 1, 1],
             [2.3] + [1] * 10 + [2.7, 1, 1, 1, 1], [1.2, 1.2, 1.2, 1.2, 5.6, 1.2, 1.2, 1, 1, 1, 2, 1])

    def __init__(self):
        super().__init__(hexpand=True, height_request=190, accessible_role=Gtk.AccessibleRole.IMG)
        nombrar(self, "Vista previa de la luz del teclado")
        self.colores, self.brillo = ("#FFFFFF",), 1

    def pon(self, colores, brillo):
        if (colores, brillo) != (self.colores, self.brillo):
            self.colores, self.brillo = colores, brillo
            self.queue_draw()

    def luz(self, w, a):
        if len(self.colores) == 1:
            return cairo.SolidPattern(*rgba(self.colores[0], a))
        g = cairo.LinearGradient(0, 0, w, 0)
        for i, c in enumerate(self.colores):
            g.add_color_stop_rgba(i / (len(self.colores) - 1), *rgba(c, a))
        return g

    def dibuja(self, cr, w0, h0):
        w = min(w0, h0 / .34)
        h = min(h0, w * .34)
        cr.translate((w0 - w) / 2, (h0 - h) / 2)
        i = max(.12, min(1, self.brillo))
        redondo(cr, .5, .5, w - 1, h - 1, 14)
        cr.set_source_rgb(22 / 255, 24 / 255, 30 / 255)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, .16)
        cr.set_line_width(1)
        cr.stroke()
        pad, sep = w * .035, max(2, w * .006)
        redondo(cr, pad * .6, pad * .6, w - pad * 1.2, h - pad * 1.2, 10)
        cr.set_source(self.luz(w, i * .55))
        cr.fill()
        alto = (h - pad * 2 - sep * 5) / 6
        uni = (w - pad * 2 - sep * 17) / max(map(sum, self.FILAS))
        borde, y = self.luz(w, .25 + .75 * i), pad
        cr.set_line_width(1.4)
        for f in self.FILAS:
            x = pad
            for k in f:
                an = k * uni + (k - 1) * sep
                redondo(cr, x, y, an, alto, 4)
                cr.set_source_rgb(14 / 255, 15 / 255, 19 / 255)
                cr.fill_preserve()
                cr.set_source(borde)
                cr.stroke()
                x += an + sep
            y += alto + sep


class Muestra(Gtk.Button):
    """Circulo de color con anillo cuando esta elegido."""

    def __init__(self, color, nombre, al_pulsar, lado=34):
        super().__init__(css_classes=["muestra"], tooltip_text=nombre)
        nombrar(self, nombre)
        self.color, self.sel, yo = color, False, self

        class D(Dibujo):
            def dibuja(self, cr, w, h):
                cr.arc(w / 2, h / 2, lado / 2 - 4.5, 0, 7)
                cr.set_source_rgba(*rgba(yo.color))
                cr.fill()
                if yo.sel:
                    cr.arc(w / 2, h / 2, lado / 2 - 1.5, 0, 7)
                    cr.set_source_rgba(*rgba(tema["texto"]))
                    cr.set_line_width(2)
                    cr.stroke()
        self.d = D(width_request=lado, height_request=lado)
        self.set_child(self.d)
        self.connect("clicked", lambda _: al_pulsar(self.color))

    def pon(self, sel, color=None):
        self.sel, self.color = sel, color or self.color
        self.d.queue_draw()


def rejilla(hijos, columnas, sep=8):
    g = Gtk.Grid(column_spacing=sep, row_spacing=sep, column_homogeneous=True)
    for i, h in enumerate(hijos):
        h.set_hexpand(True)
        g.attach(h, i % columnas, i // columnas, 1, 1)
    return g


def fluido(hijos, sep=8):
    """Se reparte en lineas segun el ancho."""
    from gi.repository import Adw
    b = Adw.WrapBox(child_spacing=sep, line_spacing=sep)
    for h in hijos:
        b.append(h)
    return b


def vaciar(b):
    while h := b.get_first_child():
        b.remove(h)


def nivel_temp(t):
    return CALIENTE if (t or 0) >= 90 else TIBIO if (t or 0) >= 78 else BIEN


def clase_color(w, color):
    for c in ("ok", "tibio", "caliente"):
        w.remove_css_class(c)
    w.add_css_class({BIEN: "ok", TIBIO: "tibio"}.get(color, "caliente"))


def hsv(h, s):
    import colorsys
    return "#%02X%02X%02X" % tuple(round(x * 255) for x in colorsys.hsv_to_rgb((h % 360) / 360, s / 100, 1))


def tono_sat(c):
    import colorsys
    h, s, _ = colorsys.rgb_to_hsv(*(x / 255 for x in hw.rgb(c)))
    return round(h * 360), round(s * 100)
