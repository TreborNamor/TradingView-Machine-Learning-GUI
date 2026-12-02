from __future__ import annotations

import argparse
from pathlib import Path

from ..candles import CandleFiles
from ..models import CandleRequest
from .formatting import _resolve, parse_pair


def run_import_csv(args: argparse.Namespace, config: dict) -> int:
    symbol, exchange = parse_pair(args.symbol)
    request = CandleRequest(
        symbol=symbol,
        exchange=exchange,
        timeframe=_resolve(args, config, "timeframe"),
        session=_resolve(args, config, "session"),
        adjustment=args.adjustment,
    )
    files = CandleFiles(config.get("data_dir", "data"))
    path, rows = files.import_csv(Path(args.file).expanduser(), request)
    print(f"Imported {rows:,} candles to {path}")
    return 0
