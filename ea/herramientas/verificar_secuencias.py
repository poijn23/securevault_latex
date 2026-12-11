import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

BASE_EA = 35
LAZO = 44


def filas(ruta):
    texto = pathlib.Path(ruta).read_text(encoding="utf-8-sig")
    raiz = ET.fromstring(texto)
    return [{h.tag: (h.text or "") for h in fila} for fila in raiz.iter("Row")]


def particiones(descripcion):
    salida = []
    for bloque in re.findall(r"@PAR;(.*?)@ENDPAR;", descripcion, flags=re.S):
        campos = dict(re.findall(r"(\w+)=([^;]*);", bloque))
        salida.append((campos.get("Name", ""), int(campos.get("Size", "0"))))
    # EA guarda los operandos de abajo hacia arriba: el último bloque es el operando de arriba.
    return salida[::-1]


def revisar(d, carpeta):
    base = pathlib.Path(carpeta) / pathlib.Path(d["archivo"]).stem
    objetos = filas(f"{base}-objetos.xml")
    xref = {f["Client"]: particiones(f["Description"]) for f in filas(f"{base}-particiones.xml")}
    mensajes = sorted(filas(f"{base}-mensajes.xml"), key=lambda f: int(f["SeqNo"]))
    errores = []

    vidas = {o["clave"]: o for o in d["objetos"] if o["tipo"] != "InteractionFragment"}
    plan_frag = [o for o in d["objetos"] if o["tipo"] == "InteractionFragment"]
    ea_vidas = {}
    ea_frag = {}
    for o in objetos:
        caja = (int(o["RectLeft"]), int(o["RectRight"]), -int(o["RectTop"]), -int(o["RectBottom"]))
        if o["Object_Type"] == "InteractionFragment":
            ea_frag[caja] = o
        else:
            ea_vidas[int(o["Object_ID"])] = (o["Name"], caja)

    frag_ea = []
    for f in plan_frag:
        caja = (f["l"], f["r"], f["t"], f["b"])
        o = ea_frag.pop(caja, None)
        if o is None:
            errores.append(f"{f['clave']}: EA no tiene un fragmento en {caja}")
            continue
        if int(o["NType"]) != f["operador"]:
            errores.append(f"{f['clave']}: operador {o['NType']} en EA, se esperaba {f['operador']}")
        guardadas = xref.get(o["ea_guid"], [])
        esperadas = [(p["guarda"], p["alto"]) for p in f["particiones"]]
        if guardadas != esperadas:
            errores.append(f"{f['clave']}: particiones {guardadas} en EA, se esperaban {esperadas}")
        if sum(s for _, s in guardadas) != f["b"] - f["t"]:
            errores.append(f"{f['clave']}: las particiones suman {sum(s for _, s in guardadas)}, el fragmento mide {f['b'] - f['t']}")
        bordes = [f["t"]]
        for _, s in guardadas:
            bordes.append(bordes[-1] + s)
        frag_ea.append({"clave": f["clave"], "l": caja[0], "r": caja[1], "bordes": bordes})
    for caja in ea_frag:
        errores.append(f"EA tiene un fragmento de más en {caja}")

    if len(mensajes) != len(d["conectores"]):
        errores.append(f"EA tiene {len(mensajes)} mensajes, el plan {len(d['conectores'])}")
    centros = {}
    for oid, (nombre, caja) in ea_vidas.items():
        centros[oid] = (nombre, (caja[0] + caja[1]) / 2)
    y = 100
    for fila, c in zip(mensajes, d["conectores"]):
        sy = int(re.search(r"SY=(-?\d+);", fila["PDATA5"]).group(1))
        y = y + BASE_EA - sy
        de_n, de_x = centros[int(fila["Start_Object_ID"])]
        a_n, a_x = centros[int(fila["End_Object_ID"])]
        nombre = fila["Name"].replace("\r\n", " ").replace("\n", " ")
        if de_n != vidas[c["de"]]["nombre"] or a_n != vidas[c["a"]]["nombre"]:
            errores.append(f"«{nombre}»: va de {de_n} a {a_n}")
        if (fila["PDATA4"] == "1") != (c["pdata4"] == "1"):
            errores.append(f"«{nombre}»: respuesta mal marcada")
        if y != c["y"]:
            errores.append(f"«{nombre}»: y={y} en EA, {c['y']} en el plan")
        izquierda, derecha = min(de_x, a_x), max(de_x, a_x)
        if de_x == a_x:
            derecha += LAZO
        dentro = []
        for f in frag_ea:
            b = f["bordes"]
            for i in range(len(b) - 1):
                if b[i] < y < b[i + 1] and f["l"] < izquierda and derecha < f["r"]:
                    dentro.append([f["clave"], i])
        if sorted(dentro) != sorted(c["ruta"]):
            errores.append(f"«{nombre}» y={y}: en EA cae en {dentro}, debía caer en {c['ruta']}")
    return errores, len(frag_ea), len(mensajes)


if __name__ == "__main__":
    plan = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    total = []
    for d in plan["diagramas"]:
        errores, nf, nm = revisar(d, sys.argv[2])
        estado = "bien" if not errores else f"{len(errores)} errores"
        print(f"{d['nombre']}: {nf} fragmentos y {nm} mensajes leídos de EA, {estado}")
        for e in errores:
            print("   " + e)
        total += errores
    sys.exit(1 if total else 0)
