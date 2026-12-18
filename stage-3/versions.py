"""The four specified version orders; original spelling stays in API records."""
import re
from functools import lru_cache, total_ordering

ECOSYSTEMS = ("plain", "wren", "heron", "crane")
NUMBER = r"(?:0|[1-9][0-9]{0,8})"
CORE = rf"({NUMBER})\.({NUMBER})\.({NUMBER})"
PLAIN = re.compile(CORE + r"\Z", re.ASCII)
WREN = re.compile(CORE + r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?\Z", re.ASCII)
HERON = re.compile(rf"(?:({NUMBER})!)?({NUMBER}(?:\.{NUMBER}){{0,4}})(?:(a|b|rc|\.post|\.dev)({NUMBER}))?\Z", re.ASCII)
CRANE = re.compile(rf"(?:({NUMBER}):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?\Z", re.ASCII)


def compare(left, right):
    return (left > right) - (left < right)


def crane_runs(text):
    result, position = [], 0
    while position < len(text):
        start = position
        while position < len(text) and not text[position].isdigit():
            position += 1
        nonnumeric = text[start:position]
        start = position
        while position < len(text) and text[position].isdigit():
            position += 1
        digits = text[start:position]
        if len(digits) > 9:
            raise ValueError("digit run exceeds nine digits")
        result.append((nonnumeric, int(digits or "0")))
    return tuple(result)


def crane_part_compare(left, right):
    def rank(char):
        if char == "~":
            return 0, ""
        if char == "":
            return 1, ""
        if char.isalpha():
            return 2, char
        return (3 if char == "." else 4), ""
    for index in range(max(len(left), len(right))):
        lchars, lnumber = left[index] if index < len(left) else ("", 0)
        rchars, rnumber = right[index] if index < len(right) else ("", 0)
        for offset in range(max(len(lchars), len(rchars))):
            order = compare(rank(lchars[offset] if offset < len(lchars) else ""),
                            rank(rchars[offset] if offset < len(rchars) else ""))
            if order:
                return order
        order = compare(lnumber, rnumber)
        if order:
            return order
    return 0


@total_ordering
class Version:
    __slots__ = ("ecosystem", "key")

    def __init__(self, ecosystem, key):
        self.ecosystem, self.key = ecosystem, key

    def __hash__(self):
        return hash((self.ecosystem, self.key))

    def __eq__(self, other):
        return isinstance(other, Version) and self.ecosystem == other.ecosystem and self.key == other.key

    def __lt__(self, other):
        if self.ecosystem != other.ecosystem:
            return self.ecosystem < other.ecosystem
        if self.ecosystem != "crane":
            return self.key < other.key
        if self.key[0] != other.key[0]:
            return self.key[0] < other.key[0]
        order = crane_part_compare(self.key[1], other.key[1])
        return order < 0 if order else crane_part_compare(self.key[2], other.key[2]) < 0


@lru_cache(maxsize=50000)
def parse(ecosystem, text):
    if ecosystem not in ECOSYSTEMS or type(text) is not str or not 1 <= len(text) <= 64:
        raise ValueError("invalid ecosystem or version length")
    if ecosystem == "plain":
        match = PLAIN.fullmatch(text)
        if match:
            return Version(ecosystem, tuple(map(int, match.groups())))
    elif ecosystem == "wren":
        match = WREN.fullmatch(text)
        if match:
            major, minor, patch, pre, _ = match.groups()
            identifiers = []
            if pre is not None:
                for identifier in pre.split("."):
                    if identifier.isdigit():
                        if not re.fullmatch(NUMBER, identifier, re.ASCII):
                            raise ValueError("invalid numeric prerelease")
                        identifiers.append((1, int(identifier)))
                    else:
                        identifiers.append((0, identifier))
            return Version(ecosystem, (int(major), int(minor), int(patch), pre is None, tuple(identifiers)))
    elif ecosystem == "heron":
        match = HERON.fullmatch(text)
        if match:
            epoch, release, suffix, number = match.groups()
            components = tuple(map(int, release.split(".")))
            components += (0,) * (5 - len(components))
            rank = {".dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, ".post": 5}[suffix]
            return Version(ecosystem, (int(epoch or "0"), components, rank, int(number or "0")))
    else:
        match = CRANE.fullmatch(text)
        if match:
            epoch, upstream, revision = match.groups()
            return Version(ecosystem, (int(epoch or "0"), crane_runs(upstream), crane_runs(revision or "0")))
    raise ValueError("invalid version")
