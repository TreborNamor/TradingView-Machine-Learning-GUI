"""Local CSV storage for historical candles."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from strategy.indicators import to_unix_timestamp

from .models import CandleRequest


_PRICE_COLUMNS = ("open", "high", "low", "close")
_REQUIRED_COLUMNS = ("time", *_PRICE_COLUMNS)


def read_candle_csv(path: Path) -> pd.DataFrame:
    """Read and normalize a local candle file, with UTC epoch seconds internally."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            frame = pd.read_csv(file)
    except (UnicodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        raise ValueError(f"Cannot read candle CSV {path}: {exc}") from exc

    missing = [name for name in _REQUIRED_COLUMNS if name not in frame]
    if missing:
        raise ValueError(f"{path}: missing CSV columns: {', '.join(missing)}")
    if frame.empty:
        raise ValueError(f"{path}: the candle CSV has no rows")

    times = pd.to_numeric(frame["time"], errors="coerce")
    if times.notna().all():
        values = times.to_numpy(dtype=np.float64)
        if not np.isfinite(values).all() or (values != np.trunc(values)).any():
            raise ValueError(f"{path}: numeric time values must be whole UTC epoch seconds")
        timestamps = pd.to_datetime(times, unit="s", utc=True, errors="coerce")
    else:
        timestamps = pd.to_datetime(
            frame["time"].astype("string"), format="ISO8601", utc=True, errors="coerce"
        )
    if timestamps.isna().any():
        raise ValueError(f"{path}: use UTC epoch seconds or ISO 8601 timestamps in the time column")
    frame["time"] = timestamps.dt.as_unit("s").astype("int64")

    columns = (*_PRICE_COLUMNS, "volume") if "volume" in frame else _PRICE_COLUMNS
    for column in columns:
        numbers = pd.to_numeric(frame[column], errors="coerce")
        if not np.isfinite(numbers.to_numpy(dtype=np.float64)).all():
            raise ValueError(f"{path}: {column} must contain finite numbers")
        frame[column] = numbers

    return frame.drop_duplicates(subset="time").sort_values("time").reset_index(drop=True)


class CandleFiles:
    """Find local candle CSVs by exchange, symbol, timeframe, and session."""

    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir).expanduser()

    def load(self, request: CandleRequest) -> pd.DataFrame:
        path, legacy = self._paths(request)
        if not path.is_file() and legacy.is_file():
            path = legacy
        if not path.is_file():
            raise FileNotFoundError(f"No candle CSV at {path}. Add one with 'hyperview import-csv'.")

        frame = read_candle_csv(path)
        start = to_unix_timestamp(request.start)
        end = to_unix_timestamp(request.end)
        if start is not None:
            frame = frame.loc[frame["time"] >= start]
        if end is not None:
            frame = frame.loc[frame["time"] < end]
        return frame.reset_index(drop=True)

    def import_csv(self, source: Path, request: CandleRequest) -> tuple[Path, int]:
        path, _ = self._paths(request)
        frame = read_candle_csv(source)
        contents = frame.to_csv(index=False)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        file = path.open("x", encoding="utf-8", newline="")
        try:
            with file:
                file.write(contents)
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return path, len(frame)

    def list(self) -> list[dict[str, Any]]:
        entries = []
        for path in sorted(self.data_dir.glob("*.csv")):
            exchange, symbol, timeframe, session, adjustment = _parse_stem(path.stem)
            if exchange is None or symbol is None or timeframe is None:
                continue
            try:
                frame = read_candle_csv(path)
            except (OSError, ValueError):
                continue
            timestamps = pd.to_datetime(frame["time"], unit="s", utc=True)
            entries.append(
                {
                    "exchange": exchange,
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "session": session,
                    "adjustment": adjustment,
                    "bars": len(frame),
                    "start": timestamps.iloc[0].strftime("%Y-%m-%d %H:%M"),
                    "end": timestamps.iloc[-1].strftime("%Y-%m-%d %H:%M"),
                    "file": path.name,
                }
            )
        return entries

    def _paths(self, request: CandleRequest) -> tuple[Path, Path]:
        parts = (request.timeframe, request.session, request.exchange, request.symbol, request.adjustment)
        if any(not part or any(char in part for char in ("/", "\\", "\0")) for part in parts):
            raise ValueError("Dataset names must be nonempty and cannot contain path separators")
        timeframe, session, exchange, symbol, adjustment = (part.replace(":", "_") for part in parts)
        stem = f"{timeframe}-{session}-{exchange}-{symbol}"
        legacy = f"{exchange}_{symbol}_{timeframe}_{session}"
        if adjustment != "splits":
            stem += f"-{adjustment}"
            legacy += f"_{adjustment}"
        return self.data_dir / f"{stem}.csv", self.data_dir / f"{legacy}.csv"


def _parse_stem(stem: str) -> tuple[str | None, str | None, str | None, str, str]:
    parts = stem.split("-", 3)
    if len(parts) == 4 and parts[1] in {"regular", "extended"}:
        timeframe, session, exchange, symbol = parts
        for adjustment in ("dividends", "none"):
            suffix = f"-{adjustment}"
            if symbol.endswith(suffix):
                return exchange, symbol.removesuffix(suffix), timeframe, session, adjustment
        return exchange, symbol, timeframe, session, "splits"

    parts = stem.split("_")
    if len(parts) < 3:
        return None, None, None, "unknown", "unknown"
    exchange, symbol = parts[:2]
    if len(parts) >= 5 and parts[-2] in {"regular", "extended"}:
        return exchange, symbol, "_".join(parts[2:-2]), parts[-2], parts[-1]
    if len(parts) >= 4 and parts[-1] in {"regular", "extended"}:
        return exchange, symbol, "_".join(parts[2:-1]), parts[-1], "splits"
    return exchange, symbol, "_".join(parts[2:]), "unknown", "unknown"
