from pathlib import Path
import sys

R = Path(__file__).resolve().parent
sys.path.insert(0, str(R.parent / "QFOS_Foundation/tools"))
import ast as ast
import zipfile as zipfile
from prepare import batches as batches
from common import (
    F as F,
    H as H,
    W as W,
    bi as bi,
    branches as branches,
    call as call,
    check as check,
    collections as collections,
    data as data,
    digest as digest,
    dst as dst,
    git as git,
    hashlib as hashlib,
    json as json,
    load as load,
    many as many,
    now as now,
    orig as orig,
    q21 as q21,
    re as re,
    refs as refs,
    remote as remote,
    repos as repos,
    sha as sha,
    shutil as shutil,
    sp as sp,
    save as save,
    put as put,
    pr as pr,
)

Q = F / "proof/q21/overlays/v0.21"
T = W / ".qfos_v021_work"
U = F / "private/integrated"
maps = load("SOURCE_TO_INTEGRATION_MAP.json")


def out(n, b):
    save(R / n, b)


def doc(n, b):
    put(R / n, b)


def rd(n):
    return load(R / n)


def src(k, h, p):
    return call(dst(k), "show", h + ":" + p).stdout


def tip(k, i):
    return pr(k, i)["head_sha"]


def tree(k, h):
    return git(dst(k), "ls-tree", "-r", "--name-only", h).splitlines()


def lines(l):
    return "\n".join(l) + "\n"
