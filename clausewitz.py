"""Parser for Paradox (Clausewitz) script files.

A block is a list of (key, op, value). key and op are None for bare values.
value is a str or a block. Order and repeated keys are preserved.
"""
import re

TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|#[^\n]*|<=|>=|!=|\?=|==|[{}=<>]|[^\s{}=<>#"!?]+(?:[!?](?!=)[^\s{}=<>#"!?]*)*|[!?]')
OPS = {"=", "<", ">", "<=", ">=", "!=", "?=", "=="}


def tokenize(text):
    return [t for t in TOKEN.findall(text) if t[0] != "#"]


def parse_text(text):
    tokens = tokenize(text)
    n = len(tokens)
    root = []
    stack = [root]
    i = 0
    while i < n:
        t = tokens[i]
        if t == "}":
            if len(stack) > 1:          # extra closing braces are ignored, as the game does
                stack.pop()
            i += 1
        elif t == "{":
            child = []
            stack[-1].append((None, None, child))
            stack.append(child)
            i += 1
        elif i + 1 < n and tokens[i + 1] in OPS:
            key, op = t.strip('"'), tokens[i + 1]
            i += 2
            if i >= n:
                break
            v = tokens[i]
            if v == "{":
                child = []
                stack[-1].append((key, op, child))
                stack.append(child)
            elif i + 1 < n and tokens[i + 1] == "{" and v in ("rgb", "hsv", "HSV", "RGB", "list"):
                child = []
                stack[-1].append((key, op, child))
                stack.append(child)
                i += 1
            elif v == "}":
                continue
            else:
                stack[-1].append((key, op, v.strip('"')))
            i += 1
        else:
            stack[-1].append((None, None, t.strip('"')))
            i += 1
    return root


def parse_file(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return parse_text(f.read())


def items(block, key=None):
    """(key, value) pairs of a block, optionally filtered by key."""
    for k, _, v in block:
        if k is not None and (key is None or k == key):
            yield k, v


def get(block, key, default=None):
    """Last value given to key."""
    out = default
    for k, _, v in block:
        if k == key:
            out = v
    return out


def values(block):
    return [v for k, _, v in block if k is None]
