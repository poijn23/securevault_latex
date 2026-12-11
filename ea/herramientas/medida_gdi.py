import ctypes
from ctypes import wintypes

_gdi32 = ctypes.windll.gdi32
_user32 = ctypes.windll.user32
_gdi32.CreateFontW.restype = wintypes.HFONT
_gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wintypes.DWORD] * 8 + [wintypes.LPCWSTR]
_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi32.GetTextExtentPoint32W.argtypes = [wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.SIZE)]
_user32.GetDC.restype = wintypes.HDC

_dc = _user32.GetDC(None)
_fuente = _gdi32.CreateFontW(-11, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Calibri")
_gdi32.SelectObject(_dc, _fuente)


def ancho_gdi(texto):
    tamano = wintypes.SIZE()
    _gdi32.GetTextExtentPoint32W(_dc, texto, len(texto), ctypes.byref(tamano))
    return tamano.cx


if __name__ == "__main__":
    for prueba in ["29: Generate, Sessions.Add, AccessLogs.Add, SaveChanges", "2: LogIn(PlayerCredentials,",
                   "ClientDevice) por net.tcp + TLS", "28: MarkUsed, RecordTwoFactorStep,"]:
        print(ancho_gdi(prueba), prueba)
