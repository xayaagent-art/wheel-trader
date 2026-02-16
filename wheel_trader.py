#!/usr/bin/env python3
"""
Wheel Trader - Options Trading Research & Management System
Designed for the Wheel Strategy (CSP/CC)
"""

import yfinance as yf
import json
import os
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional

# Configuration
CONFIG_FILE = os.path.expanduser('~/Documents/wheel_config.json')
DATA_DIR = os.path.expanduser('~/Documents/wheel_data')

# Default configuration
DEFAULT_CONFIG = {
    "watchlist": ["IREN", "SOFI", "HOOD", "ASTS", "RKLB", "CIFR", "EOSE", "NBIS"],
    "max_position_size_pct": 10,  # Max 10% per trade
    "collateral_cap": 10000,  # Max $10k per position
    "preferred_dte": 30,  # Days to expiration
    "min_premium_pct": 1.0,  # Minimum 1% premium
    "slack_webhook": None,
    "alert_iv_below": 50,
    "alert_iv_above": 150
}

def load_config() -> dict:
    """Load configuration"""
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    os.makedirs(DATA_DIR, exist_ok=True)
    save_config(DEFAULT_CONFIG)
    return DEFAULT_CONFIG

def save_config(config: dict):
    """Save configuration"""
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)

class WheelTrader:
    def __init__(self):
        self.config = load_config()
        self.watchlist = self.config.get('watchlist', [])
        
    def get_stock_data(self, ticker: str) -> Dict:
        """Get comprehensive stock data"""
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            
            return {
                'ticker': ticker,
                'name': info.get('shortName', info.get('longName', ticker)),
                'price': info.get('currentPrice') or info.get('regularMarketPrice'),
                'change': info.get('regularMarketChangePercent', 0),
                'volume': info.get('volume'),
                'avg_volume': info.get('averageVolume'),
                'market_cap': info.get('marketCap'),
                'sector': info.get('sector'),
                'iv': (info.get('impliedVolatility', 0) or 0) * 100,
                'beta': info.get('beta'),
                'pe_ratio': info.get('trailingPE'),
                'dividend_yield': info.get('dividendYield'),
                '52w_high': info.get('fiftyTwoWeekHigh'),
                '52w_low': info.get('fiftyTwoWeekLow'),
            }
        except Exception as e:
            return {'ticker': ticker, 'error': str(e)}
    
    def get_options_chain(self, ticker: str, dte: int = 30) -> Optional[Dict]:
        """Get options chain for a ticker"""
        try:
            stock = yf.Ticker(ticker)
            expirations = stock.options
            
            if not expirations:
                return None
            
            # Find closest expiration to target DTE
            target_date = datetime.now() + timedelta(days=dte)
            closest = min(expirations, 
                         key=lambda x: abs((datetime.strptime(x, '%Y-%m-%d') - target_date).days))
            
            opt = stock.option_chain(closest)
            
            current_price = self.get_stock_data(ticker)['price']
            if not current_price:
                return None
            
            # Get OTM puts (CSP candidates)
            puts = opt.puts
            csp_candidates = puts[puts['strike'] < current_price].head(10)
            
            # Get OTM calls (CC candidates)
            calls = opt.calls
            cc_candidates = calls[calls['strike'] > current_price].head(10)
            
            days_to_exp = (datetime.strptime(closest, '%Y-%m-%d') - datetime.now()).days
            
            return {
                'expiration': closest,
                'days_to_exp': days_to_exp,
                'current_price': current_price,
                'csp': self._analyze_options(csp_candidates, current_price, days_to_exp),
                'cc': self._analyze_options(cc_candidates, current_price, days_to_exp),
            }
        except Exception as e:
            return {'error': str(e)}
    
    def _analyze_options(self, options_df, current_price: float, days_to_exp: int) -> List[Dict]:
        """Analyze option candidates"""
        results = []
        
        for _, row in options_df.iterrows():
            strike = row['strike']
            bid = row.get('bid', 0) or 0
            ask = row.get('ask', 0) or 0
            mid_premium = (bid + ask) / 2
            
            if mid_premium == 0:
                continue
            
            premium_pct = (mid_premium / strike) * 100
            annualized = (premium_pct / days_to_exp) * 365
            collateral = strike * 100
            
            results.append({
                'strike': strike,
                'bid': bid,
                'ask': ask,
                'mid': round(mid_premium, 2),
                'premium_pct': round(premium_pct, 2),
                'annualized': round(annualized, 2),
                'collateral': collateral,
                'roi_if_expire': round((mid_premium / collateral) * 100, 2),
                'iv': round((row.get('impliedVolatility', 0) or 0) * 100, 2),
                'volume': row.get('volume', 0),
                'open_interest': row.get('openInterest', 0),
            })
        
        return sorted(results, key=lambda x: x['annualized'], reverse=True)
    
    def analyze_csp_opportunity(self, ticker: str, strike_pct_below: float = 5) -> Optional[Dict]:
        """Analyze a CSP opportunity"""
        data = self.get_stock_data(ticker)
        if 'error' in data or not data.get('price'):
            return None
        
        options = self.get_options_chain(ticker, self.config.get('preferred_dte', 30))
        if not options or 'error' in options:
            return None
        
        current_price = options['current_price']
        target_strike = current_price * (1 - strike_pct_below/100)
        
        # Find closest strike to target
        csp = options['csp']
        if not csp:
            return None
        
        best = min(csp, key=lambda x: abs(x['strike'] - target_strike))
        
        # Calculate position size
        max_collateral = min(
            self.config.get('collateral_cap', 10000),
            (data.get('market_cap', 0) or 0) * self.config.get('max_position_size_pct', 10) / 100
        )
        contracts = int(max_collateral / best['collateral'])
        
        return {
            'ticker': ticker,
            'name': data.get('name'),
            'action': 'SELL CSP',
            'strike': best['strike'],
            'premium': best['mid'],
            'premium_pct': best['premium_pct'],
            'annualized': best['annualized'],
            'expiration': options['expiration'],
            'dte': options['days_to_exp'],
            'collateral': best['collateral'],
            'contracts': contracts,
            'total_premium': best['mid'] * contracts * 100,
            'max_loss': (best['strike'] * contracts * 100) - (best['mid'] * contracts * 100),
            'roi_if_assigned': round((best['mid'] * contracts * 100) / (best['strike'] * contracts * 100) * 100, 2),
            'iv': best['iv'],
            'current_price': current_price,
            'volume': best['volume'],
            'oi': best['open_interest'],
        }
    
    def scan_watchlist(self) -> Dict:
        """Scan entire watchlist for opportunities"""
        results = {
            'timestamp': datetime.now().isoformat(),
            'stocks': [],
            'top_csp': [],
            'market_summary': {'gainers': 0, 'losers': 0, 'avg_change': 0}
        }
        
        total_change = 0
        
        for ticker in self.watchlist:
            stock_data = self.get_stock_data(ticker)
            
            if 'error' in stock_data or not stock_data.get('price'):
                continue
            
            change = stock_data.get('change', 0)
            total_change += change
            
            if change > 0:
                results['market_summary']['gainers'] += 1
            else:
                results['market_summary']['losers'] += 1
            
            # Analyze CSP
            csp = self.analyze_csp_opportunity(ticker)
            
            stock_result = {
                'ticker': ticker,
                'name': stock_data.get('name'),
                'price': stock_data.get('price'),
                'change': change,
                'iv': stock_data.get('iv', 0),
                'sector': stock_data.get('sector'),
                'csp': csp,
            }
            
            results['stocks'].append(stock_result)
            
            if csp and csp['annualized'] > self.config.get('min_premium_pct', 1.0) * 10:
                results['top_csp'].append(csp)
        
        # Sort top CSP by annualized return
        results['top_csp'] = sorted(results['top_csp'], key=lambda x: x['annualized'], reverse=True)
        
        if results['stocks']:
            results['market_summary']['avg_change'] = round(total_change / len(results['stocks']), 2)
        
        return results
    
    def generate_report(self) -> str:
        """Generate a text report"""
        data = self.scan_watchlist()
        
        report = []
        report.append("=" * 60)
        report.append("🎯 WHEEL TRADER - DAILY RESEARCH")
        report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("=" * 60)
        
        # Market summary
        m = data['market_summary']
        report.append(f"\n📊 MARKET: {m['gainers']}↑ {m['losers']}↓ | Avg: {m['avg_change']:+.2f}%")
        
        # Top CSP opportunities
        report.append("\n🎯 TOP CSP OPPORTUNITIES:")
        for i, csp in enumerate(data['top_csp'][:5], 1):
            report.append(f"\n{i}. {csp['ticker']} ${csp['strike']} CSP")
            report.append(f"   Premium: ${csp['premium']} ({csp['premium_pct']}%)")
            report.append(f"   Annualized: *{csp['annualized']}%*")
            report.append(f"   Exp: {csp['expiration']} ({csp['dte']} days)")
            report.append(f"   Price: ${csp['current_price']} | IV: {csp['iv']}%")
            report.append(f"   Contracts: {csp['contracts']} | Total Premium: ${csp['total_premium']}")
        
        # All stocks
        report.append("\n\n📈 ALL STOCKS:")
        for s in data['stocks']:
            change_emoji = "🟢" if s['change'] >= 0 else "🔴"
            csp_info = ""
            if s.get('csp'):
                csp_info = f" | CSP: ${s['csp']['strike']} @ ${s['csp']['premium']} ({s['csp']['annualized']}%)"
            report.append(f"{change_emoji} {s['ticker']}: ${s['price']} ({s['change']:+.2f}%) | IV: {s['iv']}%{csp_info}")
        
        report.append("\n" + "=" * 60)
        
        return "\n".join(report)
    
    def save_data(self):
        """Save scan results"""
        data = self.scan_watchlist()
        filepath = os.path.join(DATA_DIR, f"scan_{datetime.now().strftime('%Y%m%d')}.json")
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        return filepath

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Wheel Trader')
    parser.add_argument('command', choices=['scan', 'analyze', 'report', 'config'])
    parser.add_argument('--ticker', '-t', help='Ticker symbol')
    parser.add_argument('--save', '-s', action='store_true', help='Save results')
    
    args = parser.parse_args()
    
    trader = WheelTrader()
    
    if args.command == 'scan':
        results = trader.scan_watchlist()
        print(json.dumps(results, indent=2))
        if args.save:
            filepath = trader.save_data()
            print(f"\nSaved to: {filepath}")
    
    elif args.command == 'analyze':
        if not args.ticker:
            print("Error: --ticker required")
            return
        result = trader.analyze_csp_opportunity(args.ticker)
        print(json.dumps(result, indent=2))
    
    elif args.command == 'report':
        print(trader.generate_report())
        if args.save:
            filepath = trader.save_data()
            print(f"\nSaved to: {filepath}")
    
    elif args.command == 'config':
        print(json.dumps(trader.config, indent=2))

if __name__ == '__main__':
    main()
