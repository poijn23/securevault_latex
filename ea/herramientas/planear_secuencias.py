import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from medida_gdi import ancho_gdi

MEDIDA_EA = 0.84
MEDIDA_DIBUJO = 0.86
ALTO_LINEA = 14
BASE_EA = 35
MINIMO = 30
HOLGURA = 8
ANCHO_VIDA = 100
IZQUIERDA = 40
CABECERA = 36
GUARDA = 20
MARGEN = 50
ANIDADO = 12
LAZO = 44
OPERADORES = {"alt": 0, "opt": 1, "break": 2, "par": 3, "loop": 4}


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


def ancho_caja(lineas):
    return math.ceil(max(medir_ea(l) for l in lineas)) + 12


def caja_centrada(lineas):
    ancho = ancho_caja(lineas)
    ox = round((medir_ea(" ".join(lineas)) - ancho) / 2)
    oy = -ALTO_LINEA * (len(lineas) - 1)
    return f"LMT=CX={ancho}:CY={ALTO_LINEA * len(lineas)}:OX={ox}:OY={oy}:HDN=0:BLD=0:ITA=0:UND=0:CLR=-1:ALN=1:DIR=0:ROT=0;"


def caja_lazo(lineas):
    n = len(lineas)
    return (f"LMT=CX={ancho_caja(lineas)}:CY={ALTO_LINEA * n}:OX={LAZO}:OY={21 - 7 * n}"
            ":HDN=0:BLD=0:ITA=0:UND=0:CLR=-1:ALN=0:DIR=0:ROT=0;")


def M(de, a, texto):
    return {"clase": "msg", "de": de, "a": a, "texto": texto}


def R(de, a, texto):
    return {"clase": "ret", "de": de, "a": a, "texto": texto}


def S(en, texto):
    return {"clase": "self", "de": en, "a": en, "texto": texto}


def F(operador, de, a, *operandos):
    return {"clase": "frag", "operador": operador, "de": de, "a": a, "operandos": list(operandos)}


ACTOR_CLIENTE = [":Cliente", ":Proxy", ":Core", ":MySQL"]

SECUENCIAS = [
    {"codigo": "SD-1", "titulo": "Petición a través del proxy", "paso": 250,
     "vidas": [(":Cliente", False), (":Proxy", False), (":Core", False)],
     "pasos": [
         S(0, "llave AES-256 y nonce nuevos; cifra {timestamp, nonce, body} con AES-GCM; envuelve la llave con RSA-OAEP (proxy.cer)"),
         F("break", 0, 1, ("la IP ya tiene 4 conexiones o el proxy está saturado", [
             S(1, "cierra la conexión sin responder")])),
         M(0, 1, "{key, iv, data}"),
         S(1, "frecuencia por IP y tamaño; abre la trama"),
         F("break", 0, 1, ("excede la frecuencia o el tamaño, o la trama no se abre", [
             R(1, 0, "error en claro (300, 400 o 500); cierra la conexión")])),
         S(1, "nonce, reloj ±120 s, reinicio y repetición"),
         F("alt", 1, 2,
           ("mensaje reciente y nonce nuevo", [
               M(1, 2, "{keyId, timestamp, nonce, body, hmac} y clientIp sin firmar"),
               S(2, "keyId y HMAC-SHA256; nonce y reloj ±30 s"),
               F("alt", 1, 2,
                 ("sobre válido", [
                     S(2, "acción, token y rol"),
                     R(2, 1, "{status, data} o {status, code, traceId}")]),
                 ("keyId, HMAC, reloj o nonce no válidos", [
                     S(2, "registra PETICION_RECHAZADA"),
                     R(2, 1, "error 400; cierra la conexión")]),
                 ("el Core no responde", [
                     S(1, "error 500")]))]),
           ("mensaje viejo o nonce no válido o repetido", [
               S(1, "error 400 (500 si no caben más nonces)")])),
         S(1, "cifra la respuesta con la misma llave y un IV nuevo"),
         R(1, 0, "{iv, data}"),
         S(0, "descifra"),
     ]},
    {"codigo": "SD-2", "titulo": "Iniciar sesión con MFA", "paso": 180,
     "vidas": [("Usuario", True)] + [(n, False) for n in ACTOR_CLIENTE],
     "pasos": [
         M(0, 1, "usuario, contraseña e «Iniciar sesión»"),
         S(1, "revisa el formato"),
         F("break", 0, 1, ("formato no válido (FA-04)", [
             R(1, 0, "aviso; no envía nada")])),
         R(1, 0, "teclado virtual aleatorio"),
         F("break", 0, 1, ("selecciona «Cancelar» (FA-03)", [
             S(1, "borra el código; regresa al paso 1")])),
         M(0, 1, "código TOTP y «Verificar código»"),
         S(1, "copia la contraseña y el código al JSON (String); borra sus char[]"),
         M(1, 2, "LOGIN"),
         M(2, 3, "LOGIN + HMAC"),
         M(3, 4, "SELECT usuario"),
         R(4, 3, "fila del usuario"),
         S(3, "PBKDF2; cuenta activa y sin bloqueo; contraseña y después TOTP"),
         F("alt", 2, 4,
           ("credenciales correctas", [
               M(3, 4, "UPDATE paso TOTP y reinicia intentos"),
               S(3, "firma el token (HMAC-SHA256)"),
               M(3, 4, "INSERT INICIO_SESION"),
               R(3, 2, "username, role, token, expiresAt")]),
           ("credenciales incorrectas o cuenta bloqueada (FA-01, FA-02)", [
               F("opt", 3, 4, ("contraseña o código incorrectos, cuenta activa y sin bloqueo", [
                   M(3, 4, "UPDATE intentos y bloqueo")])),
               M(3, 4, "INSERT INICIO_SESION_FALLIDO o CUENTA_BLOQUEADA"),
               R(3, 2, "error 100, traceId")]),
           ("fallo del servidor (EX-01)", [
               M(3, 4, "INSERT PETICION_RECHAZADA"),
               R(3, 2, "error 500, traceId")])),
         R(2, 1, "respuesta cifrada"),
         F("alt", 0, 1,
           ("trae el token", [
               S(1, "guarda el token en memoria"),
               R(1, 0, "pantalla de su rol")]),
           ("error 100", [
               R(1, 0, "mensaje genérico")]),
           ("error 500 o sin respuesta (EX-01, EX-02)", [
               R(1, 0, "folio del error o aviso")])),
     ]},
    {"codigo": "SD-3", "titulo": "Registrar orden firmada", "paso": 180,
     "vidas": [("Operador", True)] + [(n, False) for n in ACTOR_CLIENTE],
     "pasos": [
         M(0, 1, "monto, beneficiario, descripción y «Elegir archivo»"),
         S(1, "revisa el documento (lo descarta si no es válido); SHA-256"),
         M(0, 1, "«Firmar y enviar orden»"),
         S(1, "valida los campos; genera el folio"),
         F("break", 0, 1, ("campo no válido o sin documento (FA-01)", [
             R(1, 0, "motivo; no pide la contraseña")])),
         M(0, 1, "contraseña del almacén"),
         F("break", 0, 1, ("cancela o llave no disponible (FA-02)", [
             R(1, 0, "aviso; no firma la orden")])),
         S(1, "firma con SHA256withRSA"),
         M(1, 2, "CREATE_ORDER con un documento"),
         M(2, 3, "CREATE_ORDER + HMAC"),
         S(3, "token, rol y campos"),
         F("break", 2, 4, ("sesión, rol o campos no válidos (FA-03, FA-04)", [
             M(3, 4, "INSERT del rechazo"),
             R(3, 2, "error 100, 200 o 300")])),
         S(3, "cifra con AES-256-GCM"),
         M(3, 4, "SELECT cuenta y llave"),
         R(4, 3, "cuenta y llave pública"),
         S(3, "revisa la cuenta; verifica la firma"),
         F("alt", 2, 4,
           ("firma válida", [
               M(3, 4, "INSERT orden y documentos"),
               M(3, 4, "INSERT ORDEN_CREADA"),
               R(3, 2, "ORDER_CREATED, folio")]),
           ("firma no válida (FA-05)", [
               S(3, "revierte la transacción"),
               M(3, 4, "INSERT ORDEN_RECHAZADA"),
               R(3, 2, "error 400; cierra la conexión")]),
           ("cuenta cambiada o folio repetido (FA-03, FA-04)", [
               S(3, "revierte la transacción"),
               M(3, 4, "INSERT SESION_RECHAZADA u ORDEN_RECHAZADA"),
               R(3, 2, "error 100 o 300")]),
           ("sin llave o fallo del servidor (EX-01)", [
               S(3, "revierte la transacción"),
               M(3, 4, "INSERT ORDEN_RECHAZADA o PETICION_RECHAZADA"),
               R(3, 2, "error 500")])),
         R(2, 1, "respuesta cifrada"),
         F("alt", 0, 1,
           ("orden creada, o error 300 al reenviarla (EX-02)", [
               R(1, 0, "folio; agrega la orden a la tabla")]),
           ("error 100 (FA-03)", [
               R(1, 0, "pide iniciar sesión")]),
           ("otro error 200 a 500 (FA-03 a FA-05, EX-01)", [
               R(1, 0, "mensaje de la categoría, sin folio")]),
           ("sin respuesta o sin confirmación (EX-02)", [
               S(1, "conserva la orden firmada; bloquea el formulario"),
               R(1, 0, "aviso: «Firmar y enviar orden» la reenvía con el mismo folio")])),
     ]},
    {"codigo": "SD-4", "titulo": "Revisar orden y su firma", "paso": 180,
     "vidas": [("Autorizador", True)] + [(n, False) for n in ACTOR_CLIENTE],
     "pasos": [
         M(0, 1, "elige una orden"),
         M(1, 2, "GET_ORDER"),
         M(2, 3, "GET_ORDER + HMAC"),
         S(3, "token, rol y formato del folio"),
         F("break", 2, 4, ("sesión, rol o folio no válidos (FA-01, FA-02)", [
             M(3, 4, "INSERT del rechazo"),
             R(3, 2, "error 100, 200 o 300")])),
         M(3, 4, "SELECT orden y documentos"),
         R(4, 3, "campos cifrados"),
         F("break", 2, 4, ("no hay orden con ese folio (FA-02)", [
             M(3, 4, "INSERT PETICION_RECHAZADA"),
             R(3, 2, "error 300")])),
         F("loop", 3, 4, ("cada campo y documento", [
             S(3, "descifra; recalcula el SHA-256")])),
         S(3, "verifica la firma del operador"),
         F("alt", 2, 4,
           ("orden íntegra", [
               R(3, 2, "orden, documentos, firma y llave pública")]),
           ("orden alterada (FA-03)", [
               M(3, 4, "INSERT ORDEN_ALTERADA"),
               R(3, 2, "error 400; cierra la conexión")]),
           ("fallo del servidor (EX-01)", [
               M(3, 4, "INSERT PETICION_RECHAZADA"),
               R(3, 2, "error 500")])),
         R(2, 1, "respuesta cifrada"),
         F("alt", 0, 1,
           ("trae la orden", [
               F("loop", 0, 1, ("cada documento", [
                   S(1, "SHA-256; lo compara con su hash")])),
               S(1, "verifica la firma con la llave pública"),
               F("alt", 0, 1,
                 ("documentos y firma válidos", [
                     R(1, 0, "orden, documentos y «Verificada»"),
                     F("opt", 0, 1, ("ya no está PENDIENTE o es propia (FA-05)", [
                         R(1, 0, "aviso; no habilita la decisión")])),
                     F("opt", 0, 1, ("«Guardar documentos» (FA-06)", [
                         M(0, 1, "carpeta"),
                         S(1, "guarda sin rutas ni sobrescribir")]))]),
                 ("documento o firma no válidos (FA-04)", [
                     R(1, 0, "causa; no deja guardar ni decidir")]))]),
           ("error 100 (FA-01)", [
               R(1, 0, "pide iniciar sesión")]),
           ("otro error o sin respuesta (FA-01 a FA-03, EX-01, EX-02)", [
               R(1, 0, "mensaje de la categoría o aviso, sin folio")])),
     ]},
    {"codigo": "SD-5", "titulo": "Autorizar o rechazar orden", "paso": 180,
     "vidas": [("Autorizador", True)] + [(n, False) for n in ACTOR_CLIENTE],
     "pasos": [
         M(0, 1, "«Aprobar orden» o «Rechazar orden»"),
         M(0, 1, "contraseña del almacén"),
         F("break", 0, 1, ("cancela o llave no disponible (FA-01)", [
             R(1, 0, "aviso; no firma el dictamen")])),
         R(1, 0, "teclado virtual"),
         M(0, 1, "código TOTP"),
         F("break", 0, 1, ("cancela o código incompleto (FA-01)", [
             R(1, 0, "aviso; no firma el dictamen")])),
         S(1, "toma decidedAt; firma el dictamen con SHA256withRSA"),
         M(1, 2, "DECIDE_ORDER"),
         M(2, 3, "DECIDE_ORDER + HMAC"),
         S(3, "token y rol; campos; decidedAt ±120 s"),
         F("break", 2, 4, ("sesión, rol o petición no válidos (FA-02, FA-03)", [
             M(3, 4, "INSERT del rechazo"),
             R(3, 2, "error 100, 200 o 300")])),
         M(3, 4, "SELECT cuenta y llave; orden y documentos"),
         R(4, 3, "llave pública y orden cifrada"),
         S(3, "revisa la orden como en CU-06; estado; solicitante; firma del dictamen"),
         F("break", 2, 4, ("la revisión falla", [
             F("alt", 2, 4,
               ("orden alterada (FA-04)", [
                   M(3, 4, "INSERT ORDEN_ALTERADA"),
                   R(3, 2, "error 400; cierra la conexión")]),
               ("firma no válida (FA-05)", [
                   M(3, 4, "INSERT DICTAMEN_RECHAZADO"),
                   R(3, 2, "error 400; cierra la conexión")]),
               ("no existe, ya decidida, propia, sesión o fallo (FA-02, FA-06, FA-07, EX-01)", [
                   M(3, 4, "INSERT del rechazo"),
                   R(3, 2, "error 300, 200, 100 o 500")]))])),
         M(3, 4, "SELECT usuario; UPDATE paso TOTP si el código es válido"),
         F("break", 2, 4, ("código no válido (FA-08)", [
             M(3, 4, "UPDATE intentos o revoca el token"),
             M(3, 4, "INSERT DICTAMEN_RECHAZADO"),
             R(3, 2, "error 100")])),
         S(3, "abre la transacción; repite la revisión"),
         M(3, 4, "UPDATE si PENDIENTE y no es el solicitante"),
         F("alt", 2, 4,
           ("se actualizó la orden", [
               M(3, 4, "INSERT ORDEN_APROBADA u ORDEN_DENEGADA"),
               R(3, 2, "ORDER_DECIDED, folio, status, decidedAt")]),
           ("sesión, orden alterada, ya no PENDIENTE o fallo (FA-02, FA-04, FA-06, EX-01)", [
               S(3, "revierte la transacción"),
               M(3, 4, "INSERT del rechazo"),
               R(3, 2, "error 100, 400, 300 o 500")])),
         R(2, 1, "respuesta cifrada"),
         F("alt", 0, 1,
           ("dictamen guardado", [
               R(1, 0, "resultado; actualiza la lista")]),
           ("error 100 (FA-02, FA-08)", [
               R(1, 0, "1.ª vez: pide un código nuevo; 2.ª: cierra la sesión")]),
           ("error 300 o sin confirmación (FA-03, FA-06, EX-02)", [
               R(1, 0, "aviso; actualiza la lista")]),
           ("error 200, 400 o 500 (FA-02, FA-04, FA-05, FA-07, EX-01)", [
               R(1, 0, "mensaje de la categoría, sin folio")])),
     ]},
    {"codigo": "SD-6", "titulo": "Verificar integridad", "paso": 180,
     "vidas": [("Auditor", True)] + [(n, False) for n in ACTOR_CLIENTE],
     "pasos": [
         M(0, 1, "«Verificar integridad»"),
         M(1, 2, "VERIFY_INTEGRITY"),
         M(2, 3, "VERIFY_INTEGRITY + HMAC"),
         S(3, "token y rol"),
         F("break", 2, 4, ("sesión o rol no válidos (FA-01)", [
             M(3, 4, "INSERT del rechazo"),
             R(3, 2, "error 100 o 200")])),
         S(3, "detiene las escrituras de la bitácora"),
         M(3, 4, "SELECT bitácora"),
         R(4, 3, "filas en orden"),
         S(3, "lee el ancla"),
         F("loop", 3, 4, ("cada fila", [
             S(3, "HMAC-SHA256 de la fila y el hash anterior; enlace"),
             F("break", 3, 4, ("fila ilegible, HMAC distinto o enlace roto (FA-02)", [
                 S(3, "anota el estado y la primera fila rota")]))])),
         F("opt", 3, 4, ("la cadena no se rompió", [
             S(3, "compara el último hash con el ancla"),
             F("opt", 3, 4, ("faltan filas o el ancla falta o está atrás (FA-03)", [
                 S(3, "anota el estado")]))])),
         M(3, 4, "INSERT BITACORA_VERIFICADA si la bitácora acepta filas"),
         F("opt", 3, 4, ("no se registró y la cadena no es consistente (FA-03, EX-01)", [
             S(3, "recorded: false")])),
         F("break", 2, 4, ("no se registró y la cadena es consistente (EX-01)", [
             R(3, 2, "error 500")])),
         M(3, 4, "SELECT ids de órdenes"),
         R(4, 3, "ids"),
         F("loop", 3, 4, ("cada orden", [
             M(3, 4, "SELECT orden, documentos y dictamen"),
             R(4, 3, "orden cifrada"),
             S(3, "descifra; SHA-256; firmas y autorizador"),
             F("opt", 3, 4, ("no pasa la revisión (FA-04)", [
                 S(3, "anota la orden y su motivo")]))])),
         F("break", 2, 4, ("se perdió la conexión con la base (EX-01)", [
             R(3, 2, "error 500")])),
         F("loop", 3, 4, ("cada orden corrupta (FA-04)", [
             M(3, 4, "INSERT ORDEN_ALTERADA")])),
         R(3, 2, "cadena, órdenes y motivos"),
         R(2, 1, "respuesta cifrada"),
         R(1, 0, "resultado; «Alerta de integridad» si algo no está íntegro"),
     ]},
]


class Maqueta:
    def __init__(self, sd):
        self.sd = sd
        self.paso = sd["paso"]
        self.centros = [IZQUIERDA + ANCHO_VIDA // 2 + self.paso * i for i in range(len(sd["vidas"]))]
        self.previo = 100
        self.fondo = 100
        self.limite = None
        self.conectores = []
        self.fragmentos = []

    def libre_lazo(self, i):
        if i < len(self.centros) - 1:
            return self.paso - LAZO - 16
        return 230

    def mensaje(self, m, ruta):
        propio = m["clase"] == "self"
        if propio:
            lineas = envolver(m["texto"], self.libre_lazo(m["de"]))
            n = len(lineas)
            arriba, abajo = min(0, 7 - 7 * n), max(16, 7 + 7 * n)
            lmt = caja_lazo(lineas)
            derecha = self.centros[m["de"]] + LAZO + ancho_caja(lineas)
            izquierda = self.centros[m["de"]]
        else:
            tramo = abs(self.centros[m["de"]] - self.centros[m["a"]])
            lineas = envolver(m["texto"], tramo - 34)
            n = len(lineas)
            arriba, abajo = -(ALTO_LINEA * n + 2), 3
            lmt = caja_centrada(lineas) if n > 1 else ""
            derecha = max(self.centros[m["de"]], self.centros[m["a"]])
            izquierda = min(self.centros[m["de"]], self.centros[m["a"]])
        y = max(self.previo + MINIMO, self.fondo + HOLGURA - arriba)
        if self.limite is not None:
            y = max(y, self.limite + 2 - arriba)
        sy = BASE_EA - (y - self.previo)
        self.conectores.append({
            "de": f"v{m['de']}", "a": f"v{m['a']}", "tipo": "Sequence", "nombre": "\r\n".join(lineas),
            "pdata1": "Synchronous", "pdata4": "1" if m["clase"] == "ret" else "0",
            "pdata5": f"SX=0;SY={sy};EX=0;EY=0;$LLB=;LLT=;{lmt}LMB=;LRT=;LRB=;IRHS=;ILHS=;",
            "banderas": "Activation=0;", "y": y, "ruta": [list(r) for r in ruta],
            "izquierda": izquierda, "derecha": derecha, "propio": propio})
        self.previo = y
        self.fondo = y + abajo
        self.limite = None
        return {"izquierda": izquierda, "derecha": derecha, "propio": propio}

    def fragmento(self, f, ruta, nivel):
        clave = f"f{len(self.fragmentos) + 1}"
        registro = {"clave": clave, "tipo": "InteractionFragment", "nombre": "", "operador": OPERADORES[f["operador"]],
                    "operador_texto": f["operador"], "nivel": nivel, "ruta": [list(r) for r in ruta]}
        self.fragmentos.append(registro)
        t = self.fondo + 10
        if self.limite is not None:
            t = max(t, self.limite + 2)
        self.fondo = t
        self.limite = t + CABECERA
        bordes = [t]
        izquierda = self.centros[f["de"]] - MARGEN
        derecha = self.centros[f["a"]] + MARGEN
        guardas = []
        for i, (guarda, pasos) in enumerate(f["operandos"]):
            if i > 0:
                s = self.fondo + HOLGURA
                bordes.append(s)
                self.fondo = s
                self.limite = s + GUARDA
            guardas.append(guarda)
            for p in pasos:
                hijo = self.colocar(p, ruta + [(clave, i)], nivel + 1)
                if p["clase"] == "frag":
                    izquierda = min(izquierda, hijo["izquierda"] - ANIDADO)
                    derecha = max(derecha, hijo["derecha"] + ANIDADO)
                else:
                    izquierda = min(izquierda, hijo["izquierda"] - MARGEN)
                    derecha = max(derecha, hijo["derecha"] + (10 if hijo["propio"] else MARGEN))
        b = self.fondo + 10
        bordes.append(b)
        derecha = max(derecha, izquierda + max(medir_ea(f"[{g}]") for g in guardas) + 24,
                      izquierda + medir_ea(f["operador"]) + 40)
        self.fondo = b
        self.limite = None
        registro.update({"l": round(izquierda), "r": round(derecha), "t": t, "b": b,
                         "particiones": [{"guarda": g, "alto": bordes[i + 1] - bordes[i]} for i, g in enumerate(guardas)],
                         "bordes": bordes})
        return {"izquierda": izquierda, "derecha": derecha}

    def colocar(self, p, ruta, nivel):
        if p["clase"] == "frag":
            return self.fragmento(p, ruta, nivel)
        return self.mensaje(p, ruta)

    def plan(self):
        for p in self.sd["pasos"]:
            self.colocar(p, [], 0)
        fondo = self.fondo + 30
        objetos = []
        for i, (nombre, actor) in enumerate(self.sd["vidas"]):
            objetos.append({"clave": f"v{i}", "tipo": "Actor" if actor else "Sequence", "nombre": nombre,
                            "l": self.centros[i] - ANCHO_VIDA // 2, "r": self.centros[i] + ANCHO_VIDA // 2,
                            "t": 50, "b": fondo})
        objetos += sorted(self.fragmentos, key=lambda f: f["nivel"])
        nombre = f"{self.sd['codigo']} {self.sd['titulo']}"
        return {"paquete": nombre, "nombre": nombre, "tipo": "Sequence", "estilo": True,
                "archivo": f"{self.sd['codigo'].lower()}.png", "centros": self.centros,
                "objetos": objetos, "conectores": self.conectores}


def bandas(fragmento):
    b = fragmento["bordes"]
    return [(b[i], b[i + 1]) for i in range(len(b) - 1)]


def comprobar(d, fragmentos, conectores, centros):
    errores = []
    for c in conectores:
        de, a = int(c["de"][1:]), int(c["a"][1:])
        izquierda, derecha = min(centros[de], centros[a]), max(centros[de], centros[a])
        if de == a:
            derecha += LAZO
        dentro = []
        for f in fragmentos:
            for i, (arriba, abajo) in enumerate(bandas(f)):
                if arriba < c["y"] < abajo and f["l"] < izquierda and derecha < f["r"]:
                    dentro.append([f["clave"], i])
        if sorted(dentro) != sorted(c["ruta"]):
            errores.append(f"{d}: «{c['nombre']}» y={c['y']} está en {dentro}, se esperaba {c['ruta']}")
    for f in fragmentos:
        for g in fragmentos:
            if f is g:
                continue
            contiene = f["l"] < g["l"] and g["r"] < f["r"] and f["t"] < g["t"] and g["b"] < f["b"]
            ajenos = g["b"] < f["t"] or f["b"] < g["t"]
            if not (contiene or ajenos or (g["l"] < f["l"] and f["r"] < g["r"] and g["t"] < f["t"] and f["b"] < g["b"])):
                errores.append(f"{d}: {f['clave']} y {g['clave']} se cruzan")
    return errores


if __name__ == "__main__":
    plan = {"diagramas": []}
    errores = []
    for sd in SECUENCIAS:
        d = Maqueta(sd).plan()
        fragmentos = [o for o in d["objetos"] if o["tipo"] == "InteractionFragment"]
        errores += comprobar(d["nombre"], fragmentos, d["conectores"], d["centros"])
        plan["diagramas"].append(d)
        alto = max(o["b"] for o in d["objetos"])
        ancho = max(o["r"] for o in d["objetos"])
        print(f"{d['nombre']}: {len(d['conectores'])} mensajes, {len(fragmentos)} fragmentos, {ancho} x {alto}")
        for f in fragmentos:
            print(f"   {f['clave']} {f['operador_texto']:5} nivel {f['nivel']} l={f['l']} r={f['r']} t={f['t']} b={f['b']} "
                  + " | ".join(f"[{p['guarda']}] {p['alto']}" for p in f["particiones"]))
    pathlib.Path(sys.argv[1]).write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    if errores:
        print("\n".join(errores))
        sys.exit(1)
    print("maqueta correcta: cada mensaje cae en su fragmento y operando")
