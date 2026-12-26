"""Single-worker UTC workspace counters. No request content is recorded."""

import json
import os
from contextvars import ContextVar
from datetime import datetime, timezone
from threading import Lock

from fastapi import HTTPException

import security
import database
import store

owner = ContextVar("workspace", default=None)
lock = Lock()


def usage(uid, **changes):
    path = store.DATA_DIR / "usage" / f"{uid}.json"
    today = datetime.now(timezone.utc).date().isoformat()
    with lock:
        if database.pool:
            data = database.read("usage", uid) or {}
        else:
            data = json.loads(path.read_text()) if path.exists() else {}
        if data.get("date") != today:
            data = {"date": today}
        limits = {
            k: int(os.getenv("STUDIO_DAILY_" + k.upper(), n))
            for k, n in dict(
                turns=500, previews=30, indexes=50, creates=25, enrollments=5
            ).items()
        }
        for key, value in changes.items():
            data[key] = data.get(key, 0) + value
            if key in limits and data[key] > limits[key]:
                raise HTTPException(429, "Daily " + key + " limit reached")
        if changes and database.pool:
            database.write("usage", uid, data)
        elif changes:
            path.parent.mkdir(exist_ok=True, parents=True)
            security.atomic_write_json(path, data)
        return dict(data, limits=limits)


def begin(uid, action):
    owner.set(uid)
    if uid:
        usage(uid, **{action: 1})


def record(**changes):
    if owner.get():
        usage(owner.get(), **changes)
