"""Resolve named endpoints at runtime without embedding credentials in a MAR."""

import os
import re
from urllib.parse import urlsplit


def endpoint(variable, name, schemes):
    if not re.fullmatch(r"[a-zA-Z0-9_]+", name):
        raise ValueError("Invalid connection name")
    key = variable if name == "default" else variable + "__" + name.upper()
    url = os.getenv(key)
    if not url:
        return None
    parsed = urlsplit(url)
    if parsed.scheme not in schemes or not parsed.hostname:
        raise ValueError(f"Invalid {key}")
    return url


def get_mysql_config(name="default"):
    return endpoint("DATABASE_URL", name, {"mysql", "mysql+pymysql"})


def get_redis_config(name="default"):
    return endpoint("REDIS_URL", name, {"redis", "rediss"})
