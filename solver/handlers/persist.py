"""Write one item to the DynamoDB table (env TABLE_NAME).

Input {"event_id": "...", "kind": "PLAN|GUESTS|RULES|ROBUSTNESS", "data": {...}}.
Items: pk=event_id, sk="<KIND>#<time>" (sorts newest last), data=JSON string. Storing JSON
text avoids DynamoDB's float limits and keeps the table schema to two keys.
Output {"event_id", "sk"}. No guest data is logged.
"""

from __future__ import annotations

import json
import os
import time

from handlers._common import BadInput, need

KINDS = ("PLAN", "GUESTS", "RULES", "ROBUSTNESS")
_table = None


def _get_table():
    global _table
    if _table is None:
        import boto3  # in the Lambda runtime; imported lazily so tests need no AWS

        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def handler(payload: dict, context=None) -> dict:
    event_id = str(need(payload, "event_id"))
    kind = str(need(payload, "kind")).upper()
    if kind not in KINDS:
        raise BadInput(f"kind must be one of {', '.join(KINDS)}.")
    sk = f"{kind}#{time.time_ns():020d}"
    _get_table().put_item(Item={"event_id": event_id, "sk": sk,
                                "data": json.dumps(need(payload, "data"))})
    return {"event_id": event_id, "sk": sk}
