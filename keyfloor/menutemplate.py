"""Decode binary MENU and MENUEX resource templates.

Two formats share resource type RT_MENU. Version 0 is the classic packed
MENUTEMPLATE; version 1 is MENUEX, whose items are DWORD aligned and carry
extra type and state words. Both nest popups inline, so one recursive walk
recovers the menu tree.
"""

import struct

MF_POPUP = 0x0010
MF_END = 0x0080
MF_SEPARATOR = 0x0800
MFT_SEPARATOR = 0x0800
MFR_POPUP = 0x01
MFR_END = 0x80


def _read_wstr(blob, offset):
    end = offset
    while end + 1 < len(blob) and blob[end:end + 2] != b"\x00\x00":
        end += 2
    return blob[offset:end].decode("utf-16-le", "replace"), end + 2


def _align4(offset):
    return (offset + 3) & ~3


def _parse_classic(blob):
    offset = 4  # wVersion, cbHeaderSize, both zero

    def level():
        nonlocal offset
        items = []
        while offset + 2 <= len(blob):
            (flags,) = struct.unpack_from("<H", blob, offset)
            offset += 2
            if not flags & MF_POPUP:
                offset += 2  # menu item id
            text, offset = _read_wstr(blob, offset)
            children = level() if flags & MF_POPUP else None
            items.append((text, children, bool(flags & MF_SEPARATOR)))
            if flags & MF_END:
                break
        return items

    return level()


def _parse_ex(blob):
    (_version, header) = struct.unpack_from("<HH", blob, 0)
    offset = 4 + header  # cbHeaderSize counts from the end of the two words

    def level():
        nonlocal offset
        items = []
        while True:
            offset = _align4(offset)
            if offset + 14 > len(blob):
                break
            item_type, _state, _id = struct.unpack_from("<IIi", blob, offset)
            (res_info,) = struct.unpack_from("<H", blob, offset + 12)
            offset += 14
            text, offset = _read_wstr(blob, offset)
            children = None
            if res_info & MFR_POPUP:
                offset = _align4(offset) + 4  # dwHelpId
                children = level()
            items.append((text, children, bool(item_type & MFT_SEPARATOR)))
            if res_info & MFR_END:
                break
        return items

    return level()


def parse(blob):
    """Return a menu tree of (label, children_or_None, is_separator)."""
    if len(blob) < 4:
        return []
    version, _header = struct.unpack_from("<HH", blob, 0)
    if version == 1:
        return _parse_ex(blob)
    if version == 0:
        return _parse_classic(blob)
    return []


def sibling_groups(tree, path="menu"):
    """Yield (path, labels) for every set of items that compete for keys.

    Access keys only have to be unique among siblings, so each popup level is
    an independent assignment problem.
    """
    labels = [text for text, _kids, sep in tree if not sep and text.strip()]
    if labels:
        yield path, labels
    for text, kids, _sep in tree:
        if kids:
            yield from sibling_groups(kids, f"{path}/{text.replace('&', '')}")
