"""Decode RDS Data API ExecuteStatement results without credentials or an SDK."""

from __future__ import annotations

import json
import math
from decimal import Decimal

_SCALARS = {
    "longValue": (int,),
    "doubleValue": (int, float, Decimal),
    "booleanValue": (bool,),
    "stringValue": (str,),
    "blobValue": (bytes, bytearray, str),
}


def _unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate column name, provide distinct SQL aliases")
        result[name] = value
    return result


def _invalid_number(value):
    raise ValueError("invalid JSON number")


def _field(field, *, array=False):
    if not isinstance(field, dict) or len(field) != 1:
        raise ValueError("expected a single tagged Data API value")
    tag, value = next(iter(field.items()))
    if array:
        if tag not in (
            "arrayValues",
            "longValues",
            "booleanValues",
            "doubleValues",
            "stringValues",
        ) or not isinstance(value, list):
            raise ValueError("invalid Data API array")
        return [None if x is None else _field({tag[:-1]: x}) for x in value]
    if tag == "arrayValue":
        return _field(value, array=True)
    if tag == "isNull" and value is True:
        return None
    # bool is an int subclass. False and zero must keep their distinct types.
    if type(value) not in _SCALARS.get(tag, ()):
        raise ValueError("unexpected Data API tag or scalar type")
    if (isinstance(value, float) and not math.isfinite(value)) or (
        isinstance(value, Decimal) and not value.is_finite()
    ):
        raise ValueError("invalid numeric value")
    return value


def decode_rows(response: dict) -> list[dict]:
    """Return named rows for either supported wire format.

    Prefer SQL labels, then column names, then one-based column_N keys.
    Reject collisions rather than losing a result. JSON fractions are Decimal.
    Preserve numeric strings and SDK bytes or CLI base64 without guessing.
    """
    if not isinstance(response, dict):
        raise TypeError("expected an ExecuteStatement response")
    if "formattedRecords" in response:
        payload = response["formattedRecords"]
        if "records" in response or not isinstance(payload, str):
            raise ValueError("expected only formattedRecords as JSON text")
        rows = json.loads(
            payload,
            object_pairs_hook=_unique,
            parse_float=Decimal,
            parse_constant=_invalid_number,
        )
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise ValueError("expected an array of objects")
        return rows

    if (
        "records" not in response
        and type(response.get("numberOfRecordsUpdated")) is int
    ):
        return []
    records = response.get("records")
    metadata = response.get("columnMetadata", [])
    if (
        not isinstance(records, list)
        or not isinstance(metadata, list)
        or any(not isinstance(r, list) for r in records)
    ):
        raise ValueError("expected records and optional column metadata")
    if not records:
        return []
    columns = []
    for index, column in enumerate(metadata or [{}] * len(records[0]), 1):
        if not isinstance(column, dict):
            raise TypeError("expected column metadata objects")
        name = column.get("label") or column.get("name") or f"column_{index}"
        if not isinstance(name, str):
            raise TypeError("expected a string column name")
        columns.append(name)

    return [
        _unique((key, _field(field)) for key, field in zip(columns, row, strict=True))
        for row in records
    ]
