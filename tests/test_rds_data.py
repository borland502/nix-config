from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chezmoi/dot_local/lib"))
from agent_tools.rds_data import decode_rows


class ResultTests(unittest.TestCase):
    def test_formatted_query(self):
        data = '[{"value":123456789012345.012345678901,"count":0,"active":false,"name":null}]'
        (row,) = decode_rows({"formattedRecords": data})
        self.assertEqual(
            row,
            {
                "value": Decimal("123456789012345.012345678901"),
                "count": 0,
                "active": False,
                "name": None,
            },
        )

    def test_typed_query(self):
        (row,) = decode_rows(
            {
                "columnMetadata": [
                    {"name": "id", "label": "key"},
                    {"name": "done"},
                    {"name": "value"},
                    {"name": "amount"},
                    {"name": "bytes"},
                ],
                "records": [
                    [
                        {"longValue": 0},
                        {"booleanValue": False},
                        {"isNull": True},
                        {"stringValue": "12.00000001"},
                        {"blobValue": b"abc"},
                    ]
                ],
            }
        )
        self.assertEqual(
            row,
            {
                "key": 0,
                "done": False,
                "value": None,
                "amount": "12.00000001",
                "bytes": b"abc",
            },
        )

    def test_positions_arrays_and_repeated_labels(self):
        data = {
            "records": [
                [
                    {
                        "arrayValue": {
                            "arrayValues": [{"longValues": [0, None, 2]}, None]
                        }
                    },
                    {"doubleValue": 2.5},
                ]
            ]
        }
        self.assertEqual(
            decode_rows(data), [{"column_1": [[0, None, 2], None], "column_2": 2.5}]
        )
        data["columnMetadata"] = [{"name": "n"}, {"name": "n"}]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            decode_rows(data)
        data["columnMetadata"] = [{}, {"label": "total"}]
        self.assertEqual(decode_rows(data)[0]["total"], 2.5)

    def test_empty_results(self):
        for response in (
            {"records": []},
            {"formattedRecords": "[]"},
            {"numberOfRecordsUpdated": 1},
        ):
            self.assertEqual(decode_rows(response), [])

    def test_bad_shapes_do_not_drop_values(self):
        for response in (
            {},
            {"formattedRecords": "null"},
            {"formattedRecords": "[1]"},
            {"formattedRecords": '[{"x":1,"x":2}]'},
            {"formattedRecords": '[{"x":NaN}]'},
            {"records": [[{"stringValue": 1}]]},
            {"records": [[{"isNull": False}]]},
            {"records": [[{"longValue": True}]]},
            {"records": [[{"arrayValue": {"stringValues": "bad"}}]]},
            {"records": [[{"other": None}]]},
            {"records": [[{"isNull": True, "longValue": 3}]]},
            {"columnMetadata": [{}, {}], "records": [[{"longValue": 1}]]},
            {"records": [[{"longValue": 0}], []]},
            {"records": [], "formattedRecords": "[]"},
        ):
            with self.subTest(response=response), self.assertRaises(ValueError):
                decode_rows(response)
