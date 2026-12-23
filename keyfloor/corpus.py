"""Collect real menus from the local Windows install.

Windows keeps the same menu in more than one place: the base DLL holds a
neutral copy and each language directory holds a translated .mui copy. Groups
are therefore deduplicated on their label content, so a menu that ships in
several files is still counted once.
"""

import glob
import os
import struct

from . import menutemplate, winres

DEFAULT_ROOTS = (
    "C:/Windows/System32/en-US/*.mui",
    "C:/Windows/System32/en-GB/*.mui",
    "C:/Windows/System32/*.dll",
    "C:/Windows/System32/*.exe",
    "C:/Windows/SysWOW64/en-US/*.mui",
)


class MenuGroup:
    """One set of sibling menu items, as Windows ships it."""

    def __init__(self, source, resource, path, labels):
        self.source = source
        self.resource = resource
        self.path = path
        self.labels = labels

    def __len__(self):
        return len(self.labels)

    def __repr__(self):
        return f"MenuGroup({self.source}:{self.resource} {self.path} n={len(self)})"


def iter_groups(roots=DEFAULT_ROOTS, min_items=2, dedupe=True):
    """Yield every distinct sibling group of at least min_items."""
    seen_files = set()
    seen_groups = set()
    for pattern in roots:
        for path in sorted(glob.glob(pattern)):
            key = os.path.normcase(path)
            if key in seen_files:
                continue
            seen_files.add(key)
            try:
                blobs = winres.menu_blobs(path)
            except OSError:
                continue
            for resource, _lang, blob in blobs:
                try:
                    tree = menutemplate.parse(blob)
                except (struct.error, IndexError, UnicodeDecodeError):
                    continue
                for group_path, labels in menutemplate.sibling_groups(tree):
                    if len(labels) < min_items:
                        continue
                    if dedupe:
                        fingerprint = tuple(labels)
                        if fingerprint in seen_groups:
                            continue
                        seen_groups.add(fingerprint)
                    yield MenuGroup(os.path.basename(path), resource,
                                    group_path, labels)


def load(roots=DEFAULT_ROOTS, min_items=2):
    return list(iter_groups(roots, min_items))
