# 🎯 Wheel Trader

Options trading research and position management system for the Wheel Strategy (CSP/CC).

## Features

- 📊 **Stock Scanner** - Scan your watchlist for CSP/CC opportunities
- 💰 **Premium Analysis** - Calculate annualized returns, ROI, collateral requirements
- 📋 **Position Tracker** - Track open and closed positions
- 📈 **Performance Stats** - P&L, win rate, realized/unrealized gains
- ⏰ **Cron Ready** - Run automated scans on schedule

## Installation

```bash
git clone https://github.com/yourusername/wheel-trader.git
cd wheel-trader
pip install yfinance
```

## Usage

### Scan Watchlist
```bash
python wheel_trader.py scan
```

### Generate Report
```bash
python wheel_trader.py report
```

### Track Positions
```bash
# Add a CSP position
python position_tracker.py add -t SOFI -t CSP -s 18 -p 1.50 -c 5 -e 2026-03-20

# List positions
python position_tracker.py list

# Close position
python position_tracker.py close --id SOFI_20260215120000 --outcome expired
```

## Configuration

Edit `~/Documents/wheel_config.json`:

```json
{
    "watchlist": ["IREN", "SOFI", "HOOD", "ASTS", "RKLB"],
    "max_position_size_pct": 10,
    "collateral_cap": 10000,
    "preferred_dte": 30,
    "min_premium_pct": 1.0
}
```

## Cron Jobs

Add to your crontab for automated research:

```bash
# Daily at 9am EST
0 9 * * 1-5 /usr/bin/python3 /path/to/wheel_trader.py scan --save

# Weekly summary
0 10 * * 5 /usr/bin/python3 /path/to/wheel_trader.py report
```

## Example Output

```
🎯 WHEEL TRADER - DAILY RESEARCH
============================================================
Generated: 2026-02-16 09:00:00

📊 MARKET: 6↑ 2↓ | Avg: +3.81%

🎯 TOP CSP OPPORTUNITIES:

1. CIFR $2.0 CSP
   Premium: $0.38 (18.75%)
   Annualized: *220.77%*
   Exp: 2026-03-20 (31 days)

2. EOSE $1.5 CSP
   Premium: $0.04 (2.67%)
   Annualized: *31.4%*
   Exp: 2026-03-20 (31 days)
```

## Files

- `wheel_trader.py` - Main research scanner
- `position_tracker.py` - Position management
- `dashboard.html` - Web dashboard

## License

MIT
