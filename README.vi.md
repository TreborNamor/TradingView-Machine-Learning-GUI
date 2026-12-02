# HyperView

HyperView là công cụ dòng lệnh để kiểm thử chiến lược Python và tối ưu tham số bằng dữ liệu nến lưu trên máy. Chương trình không kết nối với dịch vụ dữ liệu thị trường và không sử dụng thông tin đăng nhập của trình duyệt.

[Tài liệu tiếng Anh](README.md)

## Cài đặt từ bản sao trên máy

Cần Python 3.11 trở lên. Chạy các lệnh sau trong thư mục dự án:

```bash
python -m pip install -e .
hyperview --help
```

Tên gói là `hyperview-backtest` và lệnh là `hyperview`. Bạn cũng có thể dùng `python -m hyperview`. Quá trình cài đặt có thể cần tải các gói phụ thuộc. Khi chạy, chương trình sử dụng dữ liệu trên máy.

## Nhập dữ liệu nến

Chỉ sử dụng dữ liệu mà bạn có quyền dùng để kiểm thử chiến lược. Tệp CSV cần có các cột `time,open,high,low,close`. Có thể thêm cột `volume` nếu chiến lược cần dữ liệu khối lượng. Cột `time` nhận số giây Unix theo UTC hoặc thời điểm ISO 8601. Thời điểm không có múi giờ được hiểu là UTC.

```bash
hyperview import-csv ./candles.csv --symbol DEMO:EXAMPLE --timeframe 5m --session regular
hyperview list-data
```

Lệnh nhập kiểm tra dữ liệu, sắp xếp theo thời gian và giữ dòng đầu tiên nếu có nhiều dòng cùng thời điểm. Tệp được lưu vào thư mục `data_dir` (mặc định là `data/`). Tệp nguồn được giữ nguyên và tệp đích đã tồn tại sẽ không bị ghi đè.

Bạn cũng có thể đặt trực tiếp tệp CSV vào thư mục đó. Tên tệp cho ví dụ trên là `5m-regular-DEMO-EXAMPLE.csv`. Định dạng tên cũ `DEMO_EXAMPLE_5m_regular.csv` vẫn được hỗ trợ. Hãy kiểm tra giấy phép trước khi dùng lại dữ liệu từ phiên bản trước.

## Kiểm thử và tối ưu chiến lược

```bash
hyperview backtest --symbol DEMO:EXAMPLE --timeframe 5m --session regular \
  --strategy macd_rsi --sl 3 --tp 6 --mode long

hyperview hyperopt --symbol DEMO:EXAMPLE --timeframe 5m --session regular \
  --strategy macd_rsi --n-trials 50
```

Dùng bộ dữ liệu có đủ số nến cho chiến lược. Bỏ `--symbol` để dùng danh sách mã từ cấu hình. Mỗi mã và khung thời gian cần một tệp CSV riêng. Có thể dùng tệp `.pine` trên máy làm mẫu tham số cho các lệnh `pine-optimize` hoặc `pine-batch-optimize`. Xem [config.json](config.json) và [lược đồ cấu hình](config.schema.json) để tùy chỉnh.

## Indicators

HyperView có **20 wrapped indicators** dựa trên TA-Lib, cộng thêm **4 signal helpers**.  
Bạn vẫn có thể gọi trực tiếp toàn bộ **150+ TA-Lib functions** qua helpers `to_numpy` / `wrap`.

### Wrapped Indicators

| Nhóm | Functions |
|------|-----------|
| **Moving Averages** | `ema`, `sma`, `wma` |
| **Momentum** | `rsi`, `macd`, `stochastic`, `stochastic_rsi`, `cci`, `williams_r`, `momentum`, `roc` |
| **Trend** | `adx` (trả ADX, +DI, −DI), `aroon` (trả down, up), `psar` |
| **Volatility** | `atr`, `bollinger_bands` (trả upper, middle, lower) |
| **Volume** | `obv`, `mfi`, `ad`, `vwap` |

### Signal Helpers

| Function | Mô tả |
|----------|------|
| `crossed_above(a, b)` | True khi `a` cắt lên `b` |
| `crossed_below(a, b)` | True khi `a` cắt xuống `b` |
| `barssince(cond)` | Số bar kể từ lần gần nhất điều kiện True |
| `to_unix_timestamp(dt)` | Chuyển ISO datetime thành UTC unix timestamp |

### Dùng TA-Lib Trực Tiếp

```python
import talib
from strategy.indicators import to_numpy, wrap

df["cci"] = wrap(talib.CCI(to_numpy(df["high"]),
                            to_numpy(df["low"]),
                            to_numpy(df["close"]), timeperiod=20), df.index)
```

## Thêm Strategy Tùy Chỉnh

1. Tạo file mới trong `strategy/` (ví dụ `my_strategy.py`)
2. Kế thừa `BaseStrategy` và implement `generate_signals()`, `default_settings()`, `required_columns()`
3. Decorate class với `@register_strategy`

Strategies được auto-discover khi startup, không cần import thủ công.

```python
from strategy import register_strategy
from strategy.base import BaseStrategy
from strategy.indicators import ema, crossed_above

@register_strategy
class MyStrategy(BaseStrategy):
    strategy_name = "my_strategy"

    def default_settings(self):
        return {"fast_period": 10, "slow_period": 20}

    def required_columns(self):
        return ["time", "open", "high", "low", "close"]

    def generate_signals(self, candles, settings):
        df = self.prepare_candles(candles)

        fast = ema(df["close"], settings["fast_period"])
        slow = ema(df["close"], settings["slow_period"])

        df["buy_signal"] = crossed_above(fast, slow)
        df["sell_signal"] = crossed_above(slow, fast)
        df["in_date_range"] = True
        df["enable_long"] = True
        df["enable_short"] = False

        return df
```

Ví dụ gọi: `hyperview backtest --symbol NASDAQ:NFLX --strategy my_strategy --sl 5 --tp 5`
