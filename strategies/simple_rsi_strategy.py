"""
Simple RSI Strategy for Backtesting
A simplified strategy that works with the backtesting system without live trading dependencies.
"""

import pandas as pd
import ta
import numpy as np
from typing import Dict, Any, List, Tuple
# Optional imports for live trading - not needed for backtesting
try:
    from backend.flask_models import Position, Order, UserStrategySubscription
    from backend import strategy_utils
except ImportError:
    # Backtesting only mode - these imports are optional
    Position, Order, UserStrategySubscription = None, None, None
    strategy_utils = None

class SimpleRSIStrategy:
    """Simple RSI strategy designed for backtesting."""
    
    def __init__(self, **parameters):
        """Initialize strategy with parameters."""
        self.name = "Simple RSI Strategy"
        self.description = "A simple RSI-based mean reversion strategy for backtesting"
        
        # Default parameters
        defaults = {
            "rsi_period": 14,
            "rsi_overbought": 70,
            "rsi_oversold": 30,
            "stop_loss_percent": 2.0,
            "take_profit_percent": 4.0
        }
        
        # Merge with provided parameters
        self.params = {**defaults, **parameters}
        for key, value in self.params.items():
            setattr(self, key, value)
    
    @classmethod
    def get_parameters_definition(cls) -> Dict[str, Any]:
        """Get parameter definitions for the strategy."""
        return {
            "rsi_period": {
                "type": "int",
                "default": 14,
                "min": 2,
                "max": 50,
                "label": "RSI Period",
                "description": "Period for RSI calculation"
            },
            "rsi_overbought": {
                "type": "float",
                "default": 70.0,
                "min": 50.0,
                "max": 90.0,
                "label": "RSI Overbought Level",
                "description": "RSI level considered overbought"
            },
            "rsi_oversold": {
                "type": "float",
                "default": 30.0,
                "min": 10.0,
                "max": 50.0,
                "label": "RSI Oversold Level",
                "description": "RSI level considered oversold"
            },
            "stop_loss_percent": {
                "type": "float",
                "default": 2.0,
                "min": 0.5,
                "max": 10.0,
                "label": "Stop Loss %",
                "description": "Stop loss percentage"
            },
            "take_profit_percent": {
                "type": "float",
                "default": 4.0,
                "min": 1.0,
                "max": 20.0,
                "label": "Take Profit %",
                "description": "Take profit percentage"
            }
        }
    
    def calculate_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate technical indicators."""
        df = data.copy()
        
        # Calculate RSI
        df['rsi'] = ta.momentum.rsi(df['close'], window=int(self.params['rsi_period']))
        
        return df
    
    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Generate trading signals."""
        df = self.calculate_indicators(data)
        
        # Initialize signal columns
        df['signal'] = 0  # 0 = hold, 1 = buy, -1 = sell
        df['position'] = 0  # 0 = no position, 1 = long, -1 = short
        
        # Generate signals based on RSI
        # Buy signal when RSI < oversold level
        df.loc[df['rsi'] < self.params['rsi_oversold'], 'signal'] = 1
        
        # Sell signal when RSI > overbought level
        df.loc[df['rsi'] > self.params['rsi_overbought'], 'signal'] = -1
        
        # Calculate positions (forward fill signals)
        current_position = 0
        positions = []
        
        for i, row in df.iterrows():
            if row['signal'] == 1 and current_position == 0:  # Buy signal, no position
                current_position = 1
            elif row['signal'] == -1 and current_position == 1:  # Sell signal, long position
                current_position = 0
            
            positions.append(current_position)
        
        df['position'] = positions
        
        return df
    
    def backtest(self, data: pd.DataFrame, initial_capital: float = 10000) -> Dict[str, Any]:
        """Run backtest and return results."""
        df = self.generate_signals(data)
        
        # Initialize tracking variables
        capital = initial_capital
        position = 0
        entry_price = 0
        trades = []
        portfolio_values = []
        
        for i, row in df.iterrows():
            current_price = row['close']
            current_position = row['position']
            
            # Portfolio value calculation
            if position == 0:
                portfolio_value = capital
            else:
                portfolio_value = capital + (position * (current_price - entry_price))
            
            portfolio_values.append(portfolio_value)
            
            # Position changes (trade execution)
            if current_position != position:
                if position == 0 and current_position == 1:
                    # Enter long position
                    position = capital / current_price if capital > 0 else 0
                    entry_price = current_price
                    capital = 0
                    
                    trades.append({
                        'timestamp': row.name if hasattr(row, 'name') else i,
                        'type': 'BUY',
                        'price': current_price,
                        'quantity': position,
                        'reason': 'RSI Oversold',
                        'pnl_realized': 0
                    })
                    
                elif position > 0 and current_position == 0:
                    # Exit long position
                    exit_value = position * current_price
                    pnl = exit_value - (position * entry_price)
                    capital = exit_value
                    
                    trades.append({
                        'timestamp': row.name if hasattr(row, 'name') else i,
                        'type': 'SELL',
                        'price': current_price,
                        'quantity': position,
                        'reason': 'RSI Overbought',
                        'pnl_realized': pnl
                    })
                    
                    position = 0
                    entry_price = 0
        
        df['portfolio_value'] = portfolio_values
        
        # Calculate performance metrics
        final_value = portfolio_values[-1] if portfolio_values else initial_capital
        total_return = ((final_value - initial_capital) / initial_capital) * 100
        
        winning_trades = [t for t in trades if t.get('pnl_realized', 0) > 0]
        losing_trades = [t for t in trades if t.get('pnl_realized', 0) < 0]
        
        win_rate = (len(winning_trades) / len(trades)) * 100 if trades else 0
        
        total_profit = sum(t.get('pnl_realized', 0) for t in winning_trades)
        total_loss = sum(abs(t.get('pnl_realized', 0)) for t in losing_trades)
        profit_factor = total_profit / total_loss if total_loss > 0 else float('inf')
        
        # Calculate max drawdown
        peak = initial_capital
        max_drawdown = 0
        for value in portfolio_values:
            if value > peak:
                peak = value
            drawdown = ((peak - value) / peak) * 100
            max_drawdown = max(max_drawdown, drawdown)
        
        # Prepare chart data
        chart_data = {
            'candlestick': [],
            'indicators': {
                'rsi': []
            },
            'trades': []
        }
        
        # Convert data for charts
        for i, row in df.iterrows():
            timestamp = int(row.name.timestamp() * 1000) if hasattr(row, 'name') and hasattr(row.name, 'timestamp') else i * 60000
            
            chart_data['candlestick'].append({
                'time': timestamp / 1000,
                'open': float(row['open']),
                'high': float(row['high']),
                'low': float(row['low']),
                'close': float(row['close'])
            })
            
            if not pd.isna(row.get('rsi')):
                chart_data['indicators']['rsi'].append({
                    'time': timestamp / 1000,
                    'value': float(row['rsi'])
                })
        
        # Add trade markers
        for trade in trades:
            timestamp = int(trade['timestamp'].timestamp() * 1000) if hasattr(trade['timestamp'], 'timestamp') else trade['timestamp'] * 60000
            chart_data['trades'].append({
                'time': timestamp,
                'side': 'buy' if trade['type'] == 'BUY' else 'sell',
                'price': trade['price']
            })
        
        return {
            'analysis': {
                'total_return': total_return,
                'net_profit': final_value - initial_capital,
                'total_trades': len(trades),
                'win_rate': win_rate,
                'profit_factor': profit_factor,
                'max_drawdown': max_drawdown,
                'final_value': final_value,
                'sharpe_ratio': 0,  # Simplified - would need daily returns for proper calculation
                'volatility': 0     # Simplified - would need daily returns for proper calculation
            },
            'trades_log': trades,
            'chart_data': chart_data,
            'portfolio_data': df[['portfolio_value']].to_dict('records')
        }
    
    def run_backtest(self, data: pd.DataFrame, initial_capital: float = 10000, **kwargs) -> Dict[str, Any]:
        """Alias for backtest method to maintain compatibility with strategy manager."""
        return self.backtest(data, initial_capital)

# Make the strategy available for discovery
def get_strategy_class():
    """Return the strategy class for discovery."""
    return SimpleRSIStrategy