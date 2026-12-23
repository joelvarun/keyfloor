"""Read RT_MENU resources out of Windows PE files.

Windows ships its own menus as binary MENU and MENUEX templates inside DLLs
and EXEs, with the access keys already marked by '&'. That makes the local
install a corpus of real menus carrying real human assignments, which is what
keyfloor measures itself against. Resources are loaded as data only, so no
code from the inspected file is ever executed.
"""

import ctypes
from ctypes import wintypes

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)

LOAD_LIBRARY_AS_DATAFILE = 0x02
LOAD_LIBRARY_AS_IMAGE_RESOURCE = 0x20
RT_MENU = 4

_ENUMRESNAMEPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
_ENUMRESLANGPROC = ctypes.WINFUNCTYPE(
    wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    wintypes.WORD, ctypes.c_void_p)

_k32.LoadLibraryExW.restype = ctypes.c_void_p
_k32.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, wintypes.DWORD]
_k32.EnumResourceNamesW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                    _ENUMRESNAMEPROC, ctypes.c_void_p]
_k32.EnumResourceLanguagesW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                        ctypes.c_void_p, _ENUMRESLANGPROC,
                                        ctypes.c_void_p]
_k32.FindResourceExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                 ctypes.c_void_p, wintypes.WORD]
_k32.FindResourceExW.restype = ctypes.c_void_p
_k32.LoadResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
_k32.LoadResource.restype = ctypes.c_void_p
_k32.LockResource.argtypes = [ctypes.c_void_p]
_k32.LockResource.restype = ctypes.c_void_p
_k32.SizeofResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
_k32.SizeofResource.restype = wintypes.DWORD
_k32.FreeLibrary.argtypes = [ctypes.c_void_p]


def menu_blobs(path):
    """Yield (resource_name, language_id, template_bytes) for each RT_MENU."""
    handle = _k32.LoadLibraryExW(
        str(path), None, LOAD_LIBRARY_AS_DATAFILE | LOAD_LIBRARY_AS_IMAGE_RESOURCE)
    if not handle:
        return []
    out = []
    try:
        names = []
        collect_name = _ENUMRESNAMEPROC(
            lambda hm, typ, name, lp: (names.append(name), True)[1])
        _k32.EnumResourceNamesW(handle, ctypes.c_void_p(RT_MENU), collect_name, None)
        for name in names:
            langs = []
            collect_lang = _ENUMRESLANGPROC(
                lambda hm, t, n, lang, lp: (langs.append(lang), True)[1])
            _k32.EnumResourceLanguagesW(handle, ctypes.c_void_p(RT_MENU),
                                        ctypes.c_void_p(name), collect_lang, None)
            for lang in langs:
                res = _k32.FindResourceExW(handle, ctypes.c_void_p(RT_MENU),
                                           ctypes.c_void_p(name), lang)
                if not res:
                    continue
                size = _k32.SizeofResource(handle, res)
                ptr = _k32.LockResource(_k32.LoadResource(handle, res))
                if not ptr or not size:
                    continue
                label = (ctypes.wstring_at(ctypes.c_void_p(name))
                         if name > 0xFFFF else str(name))
                out.append((label, lang, ctypes.string_at(ptr, size)))
    finally:
        _k32.FreeLibrary(handle)
    return out
