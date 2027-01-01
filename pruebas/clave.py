"""Deteccion de la clave MOK con respuestas simuladas de mokutil: no toca el equipo."""
import importlib.machinery, importlib.util, os, sys, types
sys.dont_write_bytecode = True
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"); sys.path.insert(0, APP)
import a16core as c, a16hw as hw
l = importlib.machinery.SourceFileLoader("a16ctl", APP + "/a16ctl"); sp = importlib.util.spec_from_loader("a16ctl", l); ctl = importlib.util.module_from_spec(sp); l.exec_module(ctl)
# a16ctl antepone la ruta instalada, pero los modulos ya estan cargados desde app/
assert os.path.samefile(hw.__file__, APP + "/a16hw.py") and ctl.hw is hw
fallos = 0
def ok(n, v, q):
    global fallos; b = v == q; fallos += not b; print("OK " if b else "MAL", n, "" if b else f"{v!r} != {q!r}")
SI, K = "SecureBoot enabled\n", hw.CLAVE
avisos, ajustes = [], {"avisar_clave": True}
def orden(*a, **_):
    if a[0] == "notify-send": avisos.append(a)
    return ""
c.orden, c.cargar, hw.modelo_ok = orden, lambda: ajustes, lambda: True
def caso(n, sb, test, existe, clave, modulo, titulo):
    hw._mokutil = lambda *a: sb if a[0] == "--sb-state" else test
    hw.os = types.SimpleNamespace(**{**vars(os), "path": types.SimpleNamespace(**{**vars(os.path), "exists": lambda p: existe if p == K else os.path.exists(p)})})
    c.EC = "/no-existe"; pr = c.problema()
    ok(n, (hw.clave(), c.modulo(), pr[0]), (clave, modulo, titulo))
    avisos.clear(); ctl.clave(types.SimpleNamespace(avisar=True)); ok("  notifica", len(avisos), 1)
    try: ctl.clave(types.SimpleNamespace(avisar=False)); ok("  la terminal da error", False, True)
    except c.Fallo: pass
FALTA = "Error: no se detecta la clave MOK"; NOCARGA = "Error: el módulo del kernel no carga"
caso("no registrada", SI, K + " is not enrolled\n", True, "no-registrada", "falta-clave", FALTA)
ok("  error al escribir", "clave MOK no está registrada" in str(hw.falta_modulo()), True)
ajustes["avisar_clave"] = False; avisos.clear(); ctl.clave(types.SimpleNamespace(avisar=True)); ok("  aviso desactivado", avisos, []); ajustes["avisar_clave"] = True
caso("pendiente", SI, K + " is already in the enrollment request\n", True, "pendiente", "falta-clave", "Falta aprobar la clave MOK")
caso("sin archivo de clave", SI, "", False, "sin-clave", "falta-clave", FALTA)
caso("registrada pero no carga", SI, K + " is already enrolled\n", True, "registrada", "no-carga", NOCARGA)
caso("arranque seguro desactivado", "SecureBoot disabled\n", "", True, "no-hace-falta", "no-carga", NOCARGA)
caso("sin mokutil", "", "", True, "desconocida", "no-carga", NOCARGA)
ok("modulo activo: sin problema", c.problema("activo"), None)
def falla(*a, **_): raise c.Fallo("no esta")
c.orden = falla; avisos.clear(); ctl.clave(types.SimpleNamespace(avisar=True)); ok("nunca activado: no molesta", (c.modulo(), avisos), ("no-instalado", []))
print("FALLOS:", fallos); sys.exit(bool(fallos))
