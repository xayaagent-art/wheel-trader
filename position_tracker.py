#!/usr/bin/env python3
"""
Wheel Trader - Position Tracker
Track your CSP and CC positions
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Optional

DATA_FILE = os.path.expanduser('~/Documents/wheel_positions.json')

DEFAULT_DATA = {
    "positions": [],
    "closed_positions": [],
    "stats": {
        "total_premiums": 0,
        "total_assigned_loss": 0,
        "total_rolls": 0,
        "realized_pnl": 0,
    }
}

def load_positions() -> dict:
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r') as f:
            return json.load(f)
    return DEFAULT_DATA.copy()

def save_positions(data: dict):
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, indent=2)

class PositionTracker:
    def __init__(self):
        self.data = load_positions()
    
    def add_position(self, position: dict) -> str:
        """Add a new position"""
        pos_id = f"{position['ticker']}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        new_position = {
            'id': pos_id,
            'ticker': position['ticker'].upper(),
            'type': position['type'].upper(),  # CSP or CC
            'strike': float(position['strike']),
            'premium': float(position['premium']),
            'contracts': int(position['contracts']),
            'expiration': position['expiration'],
            'opened': datetime.now().strftime('%Y-%m-%d'),
            'status': 'open',
            'collateral': float(position.get('collateral', position['strike'] * 100 * position['contracts'])),
        }
        
        self.data['positions'].append(new_position)
        self.data['stats']['total_premiums'] += new_position['premium'] * new_position['contracts'] * 100
        save_positions(self.data)
        
        return pos_id
    
    def close_position(self, pos_id: str, outcome: str, notes: str = "") -> dict:
        """Close a position (expired, assigned, rolled)"""
        for pos in self.data['positions']:
            if pos['id'] == pos_id:
                pos['status'] = 'closed'
                pos['closed'] = datetime.now().strftime('%Y-%m-%d')
                pos['outcome'] = outcome
                pos['notes'] = notes
                
                # Calculate P&L
                if outcome == 'expired':
                    # Keep the premium as profit
                    pnl = pos['premium'] * pos['contracts'] * 100
                elif outcome == 'assigned':
                    # Calculate loss (stock price - strike - premium)
                    # This would need current price
                    pnl = 0  # Calculate separately
                elif outcome == 'rolled':
                    self.data['stats']['total_rolls'] += 1
                    pnl = 0
                
                pos['pnl'] = pnl
                self.data['stats']['realized_pnl'] += pnl
                
                # Move to closed
                self.data['closed_positions'].append(pos)
                self.data['positions'] = [p for p in self.data['positions'] if p['id'] != pos_id]
                
                save_positions(self.data)
                return {'success': True, 'position': pos}
        
        return {'success': False, 'error': 'Position not found'}
    
    def get_positions(self, status: str = 'open') -> List[Dict]:
        """Get positions"""
        if status == 'open':
            return self.data['positions']
        elif status == 'closed':
            return self.data['closed_positions']
        else:
            return self.data['positions'] + self.data['closed_positions']
    
    def get_stats(self) -> Dict:
        """Get trading stats"""
        stats = self.data['stats'].copy()
        
        # Calculate additional metrics
        open_positions = self.data['positions']
        
        stats['open_positions'] = len(open_positions)
        stats['total_collateral'] = sum(p['collateral'] for p in open_positions)
        stats['total_premium_pending'] = sum(p['premium'] * p['contracts'] * 100 for p in open_positions)
        
        return stats
    
    def generate_summary(self) -> str:
        """Generate a text summary"""
        stats = self.get_stats()
        positions = self.get_positions('open')
        
        lines = []
        lines.append("=" * 50)
        lines.append("📊 WHEEL POSITIONS SUMMARY")
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        lines.append("=" * 50)
        
        lines.append(f"\n📈 OPEN POSITIONS: {stats['open_positions']}")
        lines.append(f"   Total Collateral: ${stats['total_collateral']:,.2f}")
        lines.append(f"   Pending Premiums: ${stats['total_premium_pending']:,.2f}")
        
        if positions:
            lines.append("\n🎯 OPEN POSITIONS:")
            for p in positions:
                exp_days = (datetime.strptime(p['expiration'], '%Y-%m-%d') - datetime.now()).days
                lines.append(f"   {p['ticker']} {p['type']} ${p['strike']} x{p['contracts']}")
                lines.append(f"      Premium: ${p['premium']} | Exp: {p['expiration']} ({exp_days}d)")
        
        lines.append(f"\n💰 STATS:")
        lines.append(f"   Total Premiums Collected: ${stats['total_premiums']:,.2f}")
        lines.append(f"   Realized P&L: ${stats['realized_pnl']:,.2f}")
        lines.append(f"   Total Rolls: {stats['total_rolls']}")
        
        lines.append("=" * 50)
        
        return "\n".join(lines)

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Wheel Position Tracker')
    parser.add_argument('command', choices=['list', 'add', 'close', 'stats', 'summary'])
    parser.add_argument('--ticker', '-t')
    parser.add_argument('--type', choices=['CSP', 'CC'])
    parser.add_argument('--strike')
    parser.add_argument('--premium')
    parser.add_argument('--contracts')
    parser.add_argument('--expiration')
    parser.add_argument('--id')
    parser.add_argument('--outcome')
    
    args = parser.parse_args()
    
    tracker = PositionTracker()
    
    if args.command == 'list':
        positions = tracker.get_positions()
        print(json.dumps(positions, indent=2))
    
    elif args.command == 'add':
        if not all([args.ticker, args.type, args.strike, args.premium, args.contracts, args.expiration]):
            print("Error: All fields required")
            return
        pos_id = tracker.add_position({
            'ticker': args.ticker,
            'type': args.type,
            'strike': args.strike,
            'premium': args.premium,
            'contracts': args.contracts,
            'expiration': args.expiration,
        })
        print(f"Added position: {pos_id}")
    
    elif args.command == 'close':
        if not args.id or not args.outcome:
            print("Error: --id and --outcome required")
            return
        result = tracker.close_position(args.id, args.outcome)
        print(json.dumps(result, indent=2))
    
    elif args.command == 'stats':
        print(json.dumps(tracker.get_stats(), indent=2))
    
    elif args.command == 'summary':
        print(tracker.generate_summary())

if __name__ == '__main__':
    main()
