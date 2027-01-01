"""Abre la app instalada, recorre las paginas y guarda capturas: capturas.py DIRECTORIO [claro] [pagina...]"""
import faulthandler; faulthandler.dump_traceback_later(40 + int(__import__("os").environ.get("ESPERA", 0)), exit=True)
import importlib.machinery, importlib.util, sys
sys.dont_write_bytecode = True
l = importlib.machinery.SourceFileLoader("app", (__import__("os").environ.get("A16_BIN") or "/usr/bin/a16-control")); sp = importlib.util.spec_from_loader("app", l); m = importlib.util.module_from_spec(sp); l.exec_module(m)
from gi.repository import GLib, Gtk, Graphene
out, claro = sys.argv[1], "claro" in sys.argv
app = m.App(f"io.github.a16control.Prueba{__import__('os').getpid()}"); cuales = [a for a in sys.argv[2:] if a != "claro"]
def foto(w, n, resto=20):
    p = Gtk.WidgetPaintable(widget=w); s = Gtk.Snapshot(); a, b = w.get_width(), w.get_height(); p.snapshot(s, a, b); nodo = s.to_node()
    if nodo is None:
        if resto: w.queue_draw(); GLib.timeout_add(100, lambda: foto(w, n, resto - 1))
        else: print("sin captura", n)
        return False
    w.get_native().get_renderer().render_texture(nodo, Graphene.Rect().init(0, 0, a, b)).save_to_png(f"{out}/{n}.png"); print("captura", n, a, b)
    return False
def pasos():
    if claro: app.k.a["tema"] = "claro"; app.tema()
    yield 2500 + 1000 * int(__import__('os').environ.get('ESPERA', 0))
    w = app.v; w.pila.set_transition_type(0)
    for p in m.P.PAGINAS:
        if cuales and p[0] not in cuales: continue
        w.ir(p[0]); yield 700; foto(w, p[0]); yield 200
        aj = w.pags[p[0]].get_vadjustment()
        for i in range(1, 4):
            if aj.get_upper() - aj.get_page_size() - aj.get_value() < 40: break
            aj.set_value(aj.get_value() + aj.get_page_size() - 60); yield 400; foto(w, f"{p[0]}-{i+1}"); yield 200
    app.p = app.p or m.P.Panel(app); app.p.pinta(); app.p.present(); yield 900; foto(app.p, "bandeja"); yield 300
    print("bandeja registrada:", app.bandeja.hay); app.quit()
def sigue(g):
    try: t = next(g); GLib.timeout_add(t, lambda: sigue(g) and False)
    except StopIteration: pass
    return False
GLib.timeout_add(300, lambda: sigue(pasos())); app.run(["a16-control"])
