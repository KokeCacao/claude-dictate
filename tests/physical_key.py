"""Send one physical key in the private Xvfb test display."""
import ctypes

x = ctypes.CDLL("libX11.so.6")
t = ctypes.CDLL("libXtst.so.6")
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
x.XOpenDisplay.restype = ctypes.c_void_p
x.XStringToKeysym.argtypes = [ctypes.c_char_p]
x.XStringToKeysym.restype = ctypes.c_ulong
x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x.XKeysymToKeycode.restype = ctypes.c_uint
x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
t.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
connection = x.XOpenDisplay(None)


def physical(name, pressed):
    code = x.XKeysymToKeycode(connection, x.XStringToKeysym(name.encode()))
    t.XTestFakeKeyEvent(connection, code, int(pressed), 0)
    x.XSync(connection, False)
