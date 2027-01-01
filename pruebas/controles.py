"""Pulsa los controles de la ventana y comprueba el hardware. Al final lo deja como estaba.
Uso: virtual.sh python3 controles.py modos|teclado|resto"""
import faulthandler; faulthandler.dump_traceback_later(50, exit=True)
import importlib.machinery, importlib.util, json, os, sys
sys.dont_write_bytecode = True
l = importlib.machinery.SourceFileLoader("app", os.environ.get("A16_BIN") or "/usr/bin/a16-control"); sp = importlib.util.spec_from_loader("app", l); m = importlib.util.module_from_spec(sp); l.exec_module(m)
from gi.repository import GLib
c, hw = m.c, m.P.hw; EC = hw.EC; fallos = 0
app = m.App(f"io.github.a16control.Prueba{os.getpid()}")
L = lambda f: hw.leer(EC + "/" + f)
def ok(n, v, q):
    global fallos; b = v == q; fallos += not b; print("OK " if b else "MAL", n, "" if b else f"{v!r} != {q!r}", flush=True)
def luz():
    with hw.Teclado() as t: return t.leer_efecto()
def modos(w):
    w.ir("rendimiento"); p = w.pags["rendimiento"]; yield 300
    for b, q in zip(p.ac, (("silent", "eco", "20 45 65", "power-saver"), ("normal", "balanced", "25 65 80", "balanced"), ("normal", "turbo", "25 65 80", "performance"), ("max", "turbo", "25 65 80", "performance"))):
        b.emit("clicked"); yield 2600
        ok("modo " + b.modo, (L("fan_mode"), L("power_mode"), L("cpu_limits"), c.orden("powerprofilesctl", "get")), q); ok("  seleccionado", b.get_active(), True)
    p.ac[4].emit("clicked"); yield 2600
    ok("personalizado crea perfil", (app.k.modo, len(app.k.a["perfiles"]) >= 1, L("cpu_limits")), ("personalizado", True, "25 65 80"))
    p.ctl["fppt"][0].set_value(40); yield 100
    ok("sostenido no pasa del pico", (p.p["fppt"], p.p["sppt"]), (40, 40)); ok("aviso sin guardar", p.sucio.get_opacity(), 1.0)
    p.ctl["ventiladores"][0].set_selected(2); p.ctl["refuerzo"][0].set_value(70); p.ctl["gpu_max"][0].set_active(False); yield 100
    p.salvar(True); yield 2600
    ok("perfil aplicado", (L("fan_mode"), L("boost_temp"), L("cpu_limits"), L("power_mode")), ("boost", "70", "25 40 40", "balanced"))
    ok("guardado para el arranque", json.load(open("/var/lib/a16-control/estado.json"))["personalizado"]["refuerzo"], 70)
    p.dc[1].emit("clicked"); yield 1500; ok("modo de batería no toca el actual", (app.k.a["modo_dc"], L("cpu_limits")), ("equilibrado", "25 40 40"))
def teclado(w):
    w.ir("teclado"); p = w.pags["teclado"]; yield 300
    for b in p.efs:
        b.emit("clicked"); yield 450; ok("efecto " + b.v, luz()["efecto"], b.v)
    p.cambia("efecto", "estatico"); p.mu[3].emit("clicked"); yield 500; ok("color rojo", (app.k.a["teclado"]["color"], p.hex.get_text()), ("#FF1E3C", "#FF1E3C"))
    p.tono.set_value(120); p.sat.set_value(100); yield 300; ok("color a medida", app.k.a["teclado"]["color"], "#00FF00")
    p.hex.set_text("#12abEF"); yield 1900; ok("hex y recientes", (app.k.a["teclado"]["color"], app.k.a["teclado"]["recientes"][0]), ("#12ABEF", "#12ABEF"))
    p.br.set_value(40); yield 400; ok("brillo 40", luz()["brillo"], 40)
    p.apagar(); yield 400; ok("apagar", luz()["brillo"], 0); p.apagar(); yield 400; ok("encender", luz()["brillo"], 100)
    for f in ("modo", "temperatura", "bateria"):
        p.cambia("fuente", f); yield 500; ok("fuente " + f, luz()["efecto"], "estatico")
    p.nom.set_text("Prueba"); p.salvar(); yield 200; n = len(app.k.a["teclado"]["perfiles"]); ok("perfil guardado", app.k.a["teclado"]["perfiles"][-1]["nombre"], "Prueba")
    p.aplica_pre(app.k.a["teclado"]["perfiles"][-1]); yield 500; ok("perfil aplicado", app.k.a["teclado"]["fuente"], "efecto"); p.borra_pre(n - 1); yield 1500
    ok("guardado para el arranque", json.load(open("/var/lib/a16-control/estado.json"))["teclado"]["color"], "#12ABEF")
def resto(w):
    w.ir("bateria"); yield 200; p = w.pags["bateria"]; p.ops[1].emit("clicked"); yield 1500; ok("carga 70", hw.entero(hw.CARGA), 70); p.ops[2].emit("clicked"); yield 1500; ok("carga 80", hw.entero(hw.CARGA), 80)
    w.ir("grafica"); p = w.pags["grafica"]; d = hw.pci_nvidia() + "/power/control"
    p.sw.set_active(True); yield 1500; ok("NVIDIA despierta", hw.leer(d), "on"); p.auto.set_active(True); yield 1500; ok("automática enchufado", (hw.leer(d), app.k.a["gpu_auto"]), ("on", True))
    p.sw.set_active(False); yield 1500; ok("NVIDIA duerme sola", (hw.leer(d), p.auto.get_active()), ("auto", False)); p.programas(); yield 1500
    ok("lista de programas", p.p_txt.get_text() != "", True); print("   ", c.programas_nvidia())
    w.ir("pantalla"); yield 200; p = w.pags["pantalla"]; b0 = c.brillo(); p.br.set_value(50); yield 700; ok("brillo pantalla 50", abs(c.brillo() - 50) <= 1, True); p.br.set_value(b0); yield 700; ok("brillo vuelve", abs(c.brillo() - b0) <= 1, True)
    w.ir("sistema"); yield 200; p = w.pags["sistema"]
    for i, s in p.sw.items():
        v = L(i); s.set_active(v == "0"); yield 900; ok(i + " cambia", L(i) != v, True); s.set_active(v == "1"); yield 900; ok(i + " vuelve", L(i), v)
    s0 = c.suspension(); p.sus["bateria"].set_selected(p.sus["bateria"].valores.index(20)); yield 300; ok("suspensión 20 min", c.suspension()["bateria"], 20); c.pon_suspension(bateria=s0["bateria"]); ok("suspensión vuelve", c.suspension(), s0)
    p.arr.set_active(True); yield 100; ok("autoarranque", c.arranca_sola(), True); p.arr.set_active(False); yield 100; ok("autoarranque fuera", c.arranca_sola(), False)
    w.ir("ajustes"); p = w.pags["ajustes"]; yield 200
    for t in (1, 2): p.tema.set_selected(t); yield 200; ok(f"tema {t}", app.sm.get_dark(), t == 1)
    p.ac[5].emit("clicked"); yield 100; ok("acento", app.k.a["acento"], "#EF4444"); t = c.diagnostico(app.k.a); ok("diagnóstico sin nombre de usuario", os.environ["USER"] in t.replace("thiagoannes", ""), False)
    w.close(); yield 300; ok("cerrar la deja en la bandeja", (app.bandeja.hay, w.get_visible()), (True, False))
def pasos():
    yield 2500; w = app.v; a0 = c.copy.deepcopy(app.k.a)
    yield from globals()[sys.argv[1]](w)
    app.k.a = a0; c.aplicar(a0, True); c.aplicar_teclado(a0, autoapagado=True); yield 300
    print("FALLOS:", fallos); app.quit()
def sigue(g):
    try: t = next(g); GLib.timeout_add(t, lambda: sigue(g) and False)
    except StopIteration: pass
    except Exception: import traceback; traceback.print_exc(); app.quit()
    return False
GLib.timeout_add(300, lambda: sigue(pasos())); app.run(["a16-control"])
