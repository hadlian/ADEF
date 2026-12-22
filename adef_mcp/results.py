"""Kept results, and bounded views of them. Standard library only.

A result is the whole canonical envelope, as adef.extract wrote it, in RESULTS/<result id>/<adapter>/<source>.json. The id is
the first 32 characters of the content hash, so the same content has the same id and no result can replace another.

Nothing is ever cut silently. What does not fit in one response is replaced by a marker with "notShown": true, its size, its
SHA-256 and the `at` to ask for; every list, group and text can be read in full page by page. The values, names, warnings and
classes are those of the envelope. Nothing here calculates, renames or judges one, and nothing knows a format.
"""
from __future__ import annotations

import collections
import json
import math
import os
import pathlib
import re
import shutil
import threading
import time

from adef.core.envelope import canonical_bytes, sha256_hex
from adef_mcp.access import Refusal, real, within

RESULT_ID = re.compile(r"[0-9a-f]{32}")
WORK = ".work-"
# What a listing can be filtered by -> where the envelope says it. The last four only where an adapter states them.
FACETS = {"level": ("level",), "kind": ("kind",), "provenance": ("provenance",), "category": ("meta", "category"), "identity_class": ("meta", "identityClass"),
          "value_verification": ("meta", "valueVerification"), "status": ("meta", "status")}
SEARCHED = (("id",), ("level",), ("kind",), ("unit",), ("meta", "name"), ("meta", "category"), ("meta", "description"))
NOT_STATED = "(not stated)"


def get(item, where):
    for key in where:
        item = item.get(key) if isinstance(item, dict) else None
    return item


# --- text that fits -------------------------------------------------------------------

def _finite(v):
    """JSON has no NaN or infinity; they are told as what they are."""
    if isinstance(v, float) and not math.isfinite(v):
        return {"nonFiniteNumber": repr(v)}
    if isinstance(v, dict):
        return {k: _finite(x) for k, x in v.items()}
    return [_finite(x) for x in v] if isinstance(v, list) else v


def encode(v) -> str:
    try:
        return json.dumps(v, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except ValueError:
        return json.dumps(_finite(v), separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _shape(v):
    """The size of a list, and of the lists in it as long as all are of one size."""
    out = []
    while isinstance(v, list):
        out.append(len(v))
        if not v or not all(isinstance(x, list) and len(x) == len(v[0]) for x in v):
            break
        v = v[0]
    return out


def _type(v):
    return "group" if isinstance(v, dict) else "list" if isinstance(v, list) else "text" if isinstance(v, str) else "single value"


def marker(v, at):
    out = {"notShown": True, "why": "larger than one response", "at": at, "type": _type(v), "length": len(v), "characters": len(encode(v)),
           "sha256": sha256_hex(canonical_bytes(v))}
    if isinstance(v, list):
        out["shape"] = _shape(v)
    return out


def _step(at, key):
    return at + "/" + str(key).replace("~", "~0").replace("/", "~1")


def locate(v, at):
    """The part of `v` that a JSON Pointer names."""
    wrong = Refusal("invalid-argument", "at: there is no such part; take it from a marker, or from the names in the answer without `at`")
    if at and not at.startswith("/"):
        raise wrong
    for key in at.split("/")[1:]:
        key = key.replace("~1", "/").replace("~0", "~")
        if isinstance(v, dict) and key in v:
            v = v[key]
        elif isinstance(v, list) and re.fullmatch(r"0|[1-9][0-9]{0,8}", key) and int(key) < len(v):
            v = v[int(key)]
        else:
            raise wrong
    return v


def fitted(v, room, at=""):
    """`v`, or `v` with its largest parts replaced by markers until it fits. Returns it and whether it is whole."""
    if len(encode(v)) <= room:
        return v, True
    shown = json.loads(json.dumps(v))
    while len(encode(shown)) > room:
        largest, groups = None, [(shown, at)]
        while groups:                                            # lists and texts first, and a group only when nothing else is left
            group, here = groups.pop()
            for k, x in group.items():
                if not isinstance(x, (dict, list, str)) or (isinstance(x, dict) and x.get("notShown") is True):
                    continue
                size = len(encode(x))
                if isinstance(x, dict):
                    groups.append((x, _step(here, k)))
                if size > 400 and (largest is None or (isinstance(x, dict), -size) < largest[0]):
                    largest = (isinstance(x, dict), -size), group, k, _step(here, k)
        if largest is None:
            return marker(v, at), False
        _, group, k, where = largest
        group[k] = marker(locate(v, where[len(at):]), where)
    return shown, False


def page(v, at, offset, limit, room):
    """Part of a list, group or text, from `offset` on: as much as was asked for and fits, and where to go on."""
    out = {"at": at, "type": _type(v)}
    if not isinstance(v, (list, dict, str)):
        return dict(out, value=v)
    if offset > len(v) or (offset == len(v) and v):
        raise Refusal("invalid-argument", "offset: this part has a length of %d" % len(v))
    stop, whole = min(len(v), offset + limit) if limit else len(v), True
    room -= 200                                                  # for the fields beside the elements
    if isinstance(v, str):
        end = min(stop, offset + room)
        while len(encode(v[offset:end])) > room:
            end = offset + (end - offset) * 9 // 10
        shown = v[offset:end]
    else:
        keys = sorted(v) if isinstance(v, dict) else None
        shown, used, end = {} if keys else [], 0, offset
        for n in range(offset, stop):
            key = keys[n] if keys else n
            x, complete = v[key], True
            size = len(encode(x)) + (len(encode(key)) if keys else 0) + 2
            if size > room - used:
                if used and size <= room:                        # it fits on the next page
                    break
                x, complete = marker(x, _step(at, key)) if isinstance(x, (dict, list, str)) else x, False
                size = len(encode(x)) + (len(encode(key)) if keys else 0) + 2
                if used and size > room - used:
                    break
            if keys:
                shown[key] = x
            else:
                shown.append(x)
            used, end, whole = used + size, n + 1, whole and complete
    return dict(out, length=len(v), offset=offset, count=end - offset, nextOffset=end if end < len(v) else None, allPartsShown=whole, part=shown)


# --- one kept result ------------------------------------------------------------------

class Result:
    def __init__(self, result_id, envelope):
        self.id, self.content, self.run = result_id, envelope["content"], envelope["runMetadata"]
        self.items = self.content["items"]
        self.by_id = collections.defaultdict(list)
        for n, item in enumerate(self.items):
            self.by_id[item["id"]].append(n)

    def summary(self):
        """Everything of the envelope but the items themselves, which are counted by how they are classed."""
        c = self.content
        counts = {name: collections.Counter(self.stated(i, name) for i in self.items) for name in FACETS}
        return {"resultId": self.id, "adapter": c["adapter"], "adapterVersion": c["adapterVersion"], "extractionMethod": self.run.get("method"),
                "sourceSha256": c["sourceSha256"], "contentHash": self.run["contentHash"], "generatedAtUnix": self.run["generatedAtUnix"],
                "extractionStatus": c["extractionStatus"], "verification": c["verification"], "coverage": c["coverage"], "itemCount": len(self.items),
                "itemCounts": {name: dict(sorted(n.items())) for name, n in counts.items() if set(n) != {NOT_STATED}},
                "notStatedByThisAdapter": [name for name, n in counts.items() if set(n) == {NOT_STATED}],
                "warnings": c["warnings"], "limitations": c["limitations"]}

    @staticmethod
    def stated(item, facet):
        v = get(item, FACETS[facet])
        return NOT_STATED if v is None else v if isinstance(v, str) else encode(v)

    def matches(self, text, filters):
        words = text.lower().split()
        for n, item in enumerate(self.items):
            if all(self.stated(item, name) == wanted for name, wanted in filters.items()):
                if not words or all(w in " ".join(str(get(item, where) or "") for where in SEARCHED).lower() for w in words):
                    yield n

    def entry(self, n):
        """One line of a listing. A value is in it only when it is single and short; else its type and size are."""
        item = self.items[n]
        out = {"index": n, "id": item["id"], "name": get(item, ("meta", "name")), "unit": item["unit"], **{name: get(item, where) for name, where in FACETS.items()}}
        out = {k: v for k, v in out.items() if v is not None}
        if len(self.by_id[item["id"]]) > 1:
            out["occurrence"] = self.by_id[item["id"]].index(n)
        v = item["value"]
        if isinstance(v, (dict, list)) or (isinstance(v, str) and len(v) > 200):
            out["valueNotShown"] = {"type": _type(v), "length": len(v), **({"shape": _shape(v)} if isinstance(v, list) else {})}
        else:
            out["value"] = v
        if item["warnings"]:
            out["warningCount"] = len(item["warnings"])
        return out

    def listing(self, text, filters, offset, limit, room):
        found = list(self.matches(text, filters))
        if offset > len(found):
            raise Refusal("invalid-argument", "offset: only %d items match" % len(found))
        shown, used, end = [], 200, offset
        for n in found[offset:offset + limit]:
            e = self.entry(n)
            if len(encode(e)) > room - 200:                      # an entry is short but for the names an adapter gives
                e = {"index": n, "notShown": True, "why": "larger than one response; call get_item with this index"}
            size = len(encode(e)) + 1
            if used + size > room:
                break
            shown.append(e)
            used, end = used + size, end + 1
        return {"resultId": self.id, "matching": len(found), "offset": offset, "count": len(shown), "nextOffset": end if end < len(found) else None, "items": shown}

    def find(self, item_id, occurrence, index):
        if (item_id is None) == (index is None):
            raise Refusal("invalid-argument", "give either item_id or index")
        if index is not None:
            if occurrence is not None:
                raise Refusal("invalid-argument", "occurrence goes with item_id, not with index")
            if index >= len(self.items):
                raise Refusal("unknown-item", "index: this result has %d items" % len(self.items))
            return index
        places = self.by_id.get(item_id)
        if not places:
            raise Refusal("unknown-item", "this result has no item with this id; find ids with list_items")
        if occurrence is None and len(places) > 1:
            raise Refusal("ambiguous-item", "%d items of this result have this id; give occurrence, 0 to %d" % (len(places), len(places) - 1))
        if (occurrence or 0) >= len(places):
            raise Refusal("unknown-item", "occurrence: %d item(s) have this id" % len(places))
        return places[occurrence or 0]

    def classification(self, item):
        """What the envelope says of how sure this item is, side by side, with what it does not say named as such."""
        identity, checked = get(item, FACETS["identity_class"]), get(item, FACETS["value_verification"])
        return {"provenance": item["provenance"], "identityClass": identity or "not stated by this adapter",
                "valueVerification": checked or "not stated by this adapter; the value is as extracted, not confirmed",
                "verificationScopeOfTheResult": self.content["verification"].get("scope")}


# --- the store ------------------------------------------------------------------------

class Store:
    def __init__(self, settings, kept=3):
        self.folder, self.limits, self.kept = pathlib.Path(settings.results_dir), settings.limits, kept
        self.loaded, self.lock = collections.OrderedDict(), threading.Lock()
        self.folder.mkdir(parents=True, exist_ok=True)
        for old in self.folder.glob(WORK + "*"):                 # left by a server that was killed; a younger one may be at work
            if time.time() - old.stat().st_mtime > 86400:
                shutil.rmtree(old, ignore_errors=True)

    def has_room(self):
        used = sum(os.path.getsize(os.path.join(at, name)) for at, _, names in os.walk(self.folder) for name in names)
        if used > self.limits["maxStoreBytes"]:
            raise Refusal("store-full", "the kept results have reached maxStoreBytes; none is deleted automatically, the owner decides which to remove")

    def keep(self, made, content_hash) -> bool:
        """Moves a finished result in as a whole. False when the same content was already there; that one stays."""
        place = self.folder / content_hash[:32]
        try:
            os.rename(made, place)
            return True
        except OSError:
            if not place.is_dir():
                raise Refusal("write-failed", "the result could not be stored") from None
            return False

    def result(self, result_id) -> Result:
        if not RESULT_ID.fullmatch(result_id):
            raise Refusal("invalid-argument", "result_id: 32 characters 0-9 and a-f, as extract_file gave it")
        with self.lock:
            if result_id in self.loaded:
                self.loaded.move_to_end(result_id)
                return self.loaded[result_id]
            place = self.folder / result_id
            if not place.is_dir():
                raise Refusal("unknown-result", "there is no such result; extract the file again, the same content gets the same id")
            damaged = Refusal("result-damaged", "the stored result is not what was extracted; the owner should remove it and extract the file again")
            files = [p for p in place.glob("*/*.json") if within(real(p), real(self.folder))]
            if len(files) != 1:
                raise damaged
            try:
                envelope = json.loads(files[0].read_bytes())
                digest = sha256_hex(canonical_bytes(envelope["content"]))
                if digest[:32] != result_id or envelope["runMetadata"]["contentHash"] != digest:
                    raise damaged
                self.loaded[result_id] = Result(result_id, envelope)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                raise damaged from None
            while len(self.loaded) > self.kept:
                self.loaded.popitem(last=False)
            return self.loaded[result_id]
