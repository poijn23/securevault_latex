import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from medida_gdi import ancho_gdi

MEDIDA_EA = 0.84
MEDIDA_DIBUJO = 0.86
ALTO_LINEA = 14
SEPARACION = 35
ANCHO_VIDA = 100
IZQUIERDA = 20


def medir(texto):
    return MEDIDA_DIBUJO * ancho_gdi(texto)


def medir_ea(texto):
    return MEDIDA_EA * ancho_gdi(texto)


def particiones(palabras, cuantas):
    if cuantas == 1:
        yield [" ".join(palabras)]
        return
    for corte in range(1, len(palabras) - cuantas + 2):
        for resto in particiones(palabras[corte:], cuantas - 1):
            yield [" ".join(palabras[:corte])] + resto


def envolver(texto, disponible):
    palabras = texto.split(" ")
    cuantas = 1
    while True:
        if cuantas > len(palabras):
            return palabras
        mejor = min(particiones(palabras, cuantas), key=lambda ls: max(medir(l) for l in ls))
        if max(medir(l) for l in mejor) <= disponible:
            return mejor
        cuantas += 1


def caja(lineas, centrado, etiqueta="LMT", oy=None, mover=0):
    ancho = math.ceil(max(medir_ea(l) for l in lineas)) + 12
    alto = ALTO_LINEA * len(lineas)
    completo = medir_ea(" ".join(lineas))
    ox = round((completo - ancho) / 2) if centrado else 0
    if mover:
        ox += mover * (ancho // 2 + 6)
    if oy is None:
        oy = -ALTO_LINEA * (len(lineas) - 1)
    return f"{etiqueta}=CX={ancho}:CY={alto}:OX={ox}:OY={oy}:HDN=0:BLD=0:ITA=0:UND=0:CLR=-1:ALN={1 if centrado else 0}:DIR=0:ROT=0;"


def grupos(texto, inicio, cuantos):
    salida = []
    i = inicio
    while len(salida) < cuantos:
        while texto[i] != "{":
            i += 1
        nivel = 0
        j = i
        while True:
            if texto[j] == "\\" and texto[j + 1] in "{}":
                j += 2
                continue
            if texto[j] == "{":
                nivel += 1
            elif texto[j] == "}":
                nivel -= 1
                if nivel == 0:
                    break
            j += 1
        salida.append(texto[i + 1:j])
        i = j + 1
    return salida, i


def limpiar(texto):
    texto = texto.replace("\\\\", " ")
    texto = re.sub(r"\\text(?:it|tt)\{([^{}]*)\}", r"\1", texto)
    texto = texto.replace("$\\pm$", "±").replace("\\_", "_").replace("\\{", "{").replace("\\}", "}")
    return re.sub(r"\s+", " ", texto).strip()


def leer_secuencias(tex):
    partes = re.split(r"\\subsection\{(SD-\d) ([^}]*)\}", tex)
    salida = []
    for k in range(1, len(partes), 3):
        codigo, titulo, cuerpo = partes[k], partes[k + 1], partes[k + 2]
        cuerpo = cuerpo.split("\\end{tikzpicture}")[0]
        vidas, mensajes = [], []
        for m in re.finditer(r"\\sd(caja|actor|msg|ret|self)(?=\{)", cuerpo):
            tipo = m.group(1)
            n = {"caja": 2, "actor": 2, "msg": 4, "ret": 4, "self": 3}[tipo]
            args, _ = grupos(cuerpo, m.end(), n)
            if tipo in ("caja", "actor"):
                vidas.append({"x": float(args[0]), "nombre": limpiar(args[1]), "actor": tipo == "actor"})
            elif tipo == "self":
                mensajes.append({"y": float(args[0]), "de": float(args[1]), "a": float(args[1]), "texto": limpiar(args[2]), "tipo": "self"})
            else:
                mensajes.append({"y": float(args[0]), "de": float(args[1]), "a": float(args[2]), "texto": limpiar(args[3]), "tipo": tipo})
        vidas.sort(key=lambda v: v["x"])
        posicion = {v["x"]: i for i, v in enumerate(vidas)}
        mensajes.sort(key=lambda m: -m["y"])
        for m in mensajes:
            m["de"], m["a"] = posicion[m["de"]], posicion[m["a"]]
        salida.append({"codigo": codigo, "titulo": titulo, "vidas": vidas, "mensajes": mensajes})
    return salida


def maquetar_secuencia(sd, ajustes):
    paso = 250 if len(sd["vidas"]) == 3 else ajustes["paso"]
    centros = [IZQUIERDA + ANCHO_VIDA // 2 + paso * i for i in range(len(sd["vidas"]))]
    objetos = []
    for i, v in enumerate(sd["vidas"]):
        objetos.append({"clave": f"v{i}", "tipo": "Actor" if v["actor"] else "Sequence", "nombre": v["nombre"],
                        "l": centros[i] - ANCHO_VIDA // 2, "r": centros[i] + ANCHO_VIDA // 2, "t": 50, "b": 0})
    previo = 100
    cursor = 100
    lineas_propio = 0
    conectores = []
    for m in sd["mensajes"]:
        propio = m["de"] == m["a"]
        if propio:
            libre = (paso if m["de"] < len(centros) - 1 else 230) - ajustes["margen_propio"]
            lineas = envolver(m["texto"], libre)
            lmt = caja(lineas, False) if len(lineas) > 1 else ""
            extra = ALTO_LINEA * (len(lineas) - 1)
        else:
            tramo = abs(centros[m["de"]] - centros[m["a"]])
            lineas = envolver(m["texto"], tramo - 34)
            lmt = caja(lineas, True) if len(lineas) > 1 else ""
            extra = ALTO_LINEA * (len(lineas) - 1)
        hueco = SEPARACION
        if lineas_propio:
            hueco = SEPARACION + ajustes["tras_propio"]
        y = cursor + hueco + extra
        sy = SEPARACION - (y - previo)
        assert sy <= 0, (m, sy)
        conectores.append({"de": f"v{m['de']}", "a": f"v{m['a']}", "tipo": "Sequence", "nombre": "\r\n".join(lineas),
                           "pdata1": "Synchronous", "pdata4": "1" if m["tipo"] == "ret" else "0",
                           "pdata5": f"SX=0;SY={sy};EX=0;EY=0;$LLB=;LLT=;{lmt}LMB=;LRT=;LRB=;IRHS=;ILHS=;",
                           "banderas": "Activation=0;", "y": y})
        previo = y
        cursor = y
        lineas_propio = len(lineas) if propio else 0
    fondo = cursor + (50 if lineas_propio else 40)
    for o in objetos:
        o["b"] = fondo
    nombre = f"{sd['codigo']} {sd['titulo']}"
    return {"paquete": nombre, "nombre": nombre, "tipo": "Sequence", "estilo": True,
            "archivo": f"{sd['codigo'].lower()}.png", "objetos": objetos, "conectores": conectores}


def casos_de_uso():
    objetos = [{"clave": "limite", "tipo": "Boundary", "nombre": "SecureVault", "l": 190, "r": 470, "t": 20, "b": 760}]
    filas = [("cu01", "CU-01 Iniciar sesión con MFA"), ("cu02", "CU-02 Cerrar sesión"),
             ("cu04", "CU-04 Registrar orden firmada"), ("cu03", "CU-03 Generar llave local"),
             ("cu05", "CU-05 Consultar órdenes pendientes"), ("cu06", "CU-06 Revisar orden y su firma"),
             ("cu07", "CU-07 Autorizar o rechazar orden"), ("cu08", "CU-08 Consultar bitácora"),
             ("cu09", "CU-09 Verificar integridad")]
    for k, (clave, nombre) in enumerate(filas):
        t = 50 + 78 * k
        objetos.append({"clave": clave, "tipo": "UseCase", "nombre": nombre, "l": 240, "r": 420, "t": t, "b": t + 55})
    actores = [("usuario", "Usuario", 115), ("operador", "Operador", 270), ("autorizador", "Autorizador", 500),
               ("auditor", "Auditor", 670), ("admin", "Administrador del servidor", 310)]
    for clave, nombre, centro in actores:
        x = 560 if clave == "admin" else 70
        objetos.append({"clave": clave, "tipo": "Actor", "nombre": nombre, "l": x, "r": x + 45,
                        "t": centro - 45, "b": centro + 45})
    asociaciones = [("usuario", "cu01"), ("usuario", "cu02"), ("operador", "cu04"), ("operador", "cu03"),
                    ("autorizador", "cu03"), ("autorizador", "cu05"), ("autorizador", "cu06"), ("autorizador", "cu07"),
                    ("auditor", "cu08"), ("auditor", "cu09"), ("admin", "cu03")]
    conectores = [{"de": a, "a": b, "tipo": "Association"} for a, b in asociaciones]
    for hijo in ("operador", "autorizador", "auditor"):
        centro = next(o for o in objetos if o["clave"] == hijo)
        y = (centro["t"] + centro["b"]) // 2
        conectores.append({"de": hijo, "a": "usuario", "tipo": "Generalization", "ruta": f"35:-{y};35:-115;"})
    conectores.append({"de": "cu07", "a": "cu06", "tipo": "UseCase", "subtipo": "Includes", "estereotipo": "include"})
    return {"paquete": "Casos de uso", "nombre": "Casos de uso de SecureVault", "tipo": "Use Case",
            "archivo": "casos-de-uso.png", "objetos": objetos, "conectores": conectores}


def arquitectura(ajustes):
    nodos = [("cliente", "Cliente JavaFX", "SecureVault-Cliente", 20, 60),
             ("proxy", "Proxy (consola)", "SecureVault-Consola", 370, 60),
             ("core", "Core (consola)", "SecureVault-Core", 370, 300),
             ("mysql", "MySQL", "securevault", 20, 300)]
    ancho = 165
    objetos = []
    for clave, nombre, modulo, l, t in nodos:
        objetos.append({"clave": clave, "tipo": "Node", "estereotipo": "executionEnvironment", "nombre": nombre,
                        "l": l, "r": l + ancho, "t": t, "b": t + 110})
        objetos.append({"clave": clave + "-a", "tipo": "Artifact", "nombre": modulo, "padre": clave,
                        "l": l + 10, "r": l + ancho - 10, "t": t + 52, "b": t + 97})
    canales = [("cliente", "proxy", "TCP", "RSA-OAEP + AES-256-GCM + token", 170),
               ("proxy", "core", "TLS", "HMAC-SHA256 (PSK)", 400),
               ("core", "mysql", "JDBC", "TLS, menor privilegio", 170)]
    conectores = []
    for a, b, protocolo, texto, libre in canales:
        lineas = envolver(texto, libre - 30)
        c = {"de": a, "a": b, "tipo": "CommunicationPath", "estereotipo": protocolo,
             "direccion": "Unspecified", "nombre": "\r\n".join(lineas)}
        if a == "proxy":
            c["geometria"] = ("SX=0;SY=0;EX=0;EY=0;$LLB=;LLT=;" + caja(lineas, True, oy=0, mover=1)
                              + caja(["\u00ab" + protocolo + "\u00bb"], True, "LMB", oy=0, mover=1) + "LRT=;LRB=;IRHS=;ILHS=;")
        elif len(lineas) > 1:
            c["geometria"] = "SX=0;SY=0;EX=0;EY=0;$LLB=;LLT=;" + caja(lineas, True) + "LMB=;LRT=;LRB=;IRHS=;ILHS=;"
        conectores.append(c)
    return {"paquete": "Arquitectura", "nombre": "Capas de SecureVault", "tipo": "Deployment",
            "archivo": "arquitectura.png", "objetos": objetos, "conectores": conectores}


tex = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
ajustes = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
ajustes = {"paso": 165, "margen_propio": 40, "tras_propio": 12, "bajo_texto_propio": 22, "nodo": 125, "hueco": 110, **ajustes}
plan = {"diagramas": [arquitectura(ajustes), casos_de_uso()]}
# Los diagramas de secuencia con fragmentos salen de planear_secuencias.py.
if "\\section{Diagramas de secuencia}" in tex:
    secuencia = tex.split("\\section{Diagramas de secuencia}")[1].split("\\printbibliography")[0]
    for sd in leer_secuencias(secuencia):
        plan["diagramas"].append(maquetar_secuencia(sd, ajustes))
pathlib.Path(sys.argv[2]).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
for d in plan["diagramas"]:
    print(d["nombre"], "|", d["tipo"], "|", len(d["objetos"]), "objetos |", len(d["conectores"]), "conectores")
    if d["tipo"] == "Sequence":
        for c in d["conectores"]:
            print(f"   y={c['y']:4d} {c['de']}->{c['a']} {c['nombre'].replace(chr(13) + chr(10), ' / ')}")
