"""
Professional Backtesting Engine for AlgoBridge Trading Platform
Provides comprehensive backtesting with TradingView-style analysis and visualization.
"""

import pandas as pd
import numpy as np
import ccxt
import yfinance as yf
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
import logging
from decimal import Decimal, ROUND_HALF_UP
import json
import ta
from backend.strategy_manager import strategy_manager

logger = logging.getLogger(__name__)

class BacktestEngine:
    """Professional backtesting engine with comprehensive analysis."""
    
    def __init__(self):
        self.logger = logger
    
    def fetch_historical_data(self, symbol: str, exchange: str, timeframe: str, 
                            start_date: datetime, end_date: datetime, 
                            limit: int = 1000) -> pd.DataFrame:
        """Fetch historical market data for backtesting."""
        try:
            self.logger.info(f"Fetching data for {symbol} on {exchange} from {start_date} to {end_date}")
            
            if exchange.lower() in ['yahoo', 'yfinance']:
                return self._fetch_yahoo_data(symbol, timeframe, start_date, end_date)
            else:
                return self._fetch_ccxt_data(symbol, exchange, timeframe, start_date, end_date, limit)
                
        except Exception as e:
            self.logger.error(f"Error fetching historical data: {str(e)}")
            raise
    
    def _fetch_yahoo_data(self, symbol: str, timeframe: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """Fetch data from Yahoo Finance."""
        try:
            # Convert symbol format for Yahoo (e.g., BTC/USDT -> BTC-USD)
            yahoo_symbol = symbol.replace('/', '-').replace('USDT', 'USD')
            
            # Convert timeframe
            interval_map = {
                '1m': '1m', '5m': '5m', '15m': '15m', '30m': '30m', '1h': '1h',
                '4h': '4h', '1d': '1d', '1w': '1wk', '1M': '1mo'
            }
            interval = interval_map.get(timeframe, '1h')
            
            ticker = yf.Ticker(yahoo_symbol)
            df = ticker.history(start=start_date, end=end_date, interval=interval)
            
            if df.empty:
                raise ValueError(f"No data found for {yahoo_symbol}")
            
            # Standardize column names
            df.columns = [col.lower() for col in df.columns]
            df = df.rename(columns={
                'adj close': 'adj_close'
            })
            
            # Ensure required columns exist
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in required_columns:
                if col not in df.columns:
                    raise ValueError(f"Missing required column: {col}")
            
            df.reset_index(inplace=True)
            df.rename(columns={'Date': 'timestamp'}, inplace=True)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error fetching Yahoo Finance data: {str(e)}")
            raise
    
    def _fetch_ccxt_data(self, symbol: str, exchange: str, timeframe: str, 
                        start_date: datetime, end_date: datetime, limit: int) -> pd.DataFrame:
        """Fetch data using CCXT."""
        try:
            # Initialize exchange
            exchange_class = getattr(ccxt, exchange.lower())
            exchange_instance = exchange_class({
                'sandbox': False,
                'enableRateLimit': True,
            })
            
            # Convert datetime to milliseconds
            since = int(start_date.timestamp() * 1000)
            until = int(end_date.timestamp() * 1000)
            
            all_ohlcv = []
            current_since = since
            
            while current_since < until:
                ohlcv = exchange_instance.fetch_ohlcv(
                    symbol, timeframe, since=current_since, limit=limit
                )
                
                if not ohlcv:
                    break
                
                all_ohlcv.extend(ohlcv)
                current_since = ohlcv[-1][0] + 1
                
                # Rate limiting
                exchange_instance.sleep(exchange_instance.rateLimit)
            
            if not all_ohlcv:
                raise ValueError(f"No data found for {symbol}")
            
            # Convert to DataFrame
            df = pd.DataFrame(all_ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
            
            # Filter by date range
            df = df[(df.index >= start_date) & (df.index <= end_date)]
            df.reset_index(inplace=True)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error fetching CCXT data: {str(e)}")
            raise
    
    def run_backtest(self, strategy_id: str, symbol: str, exchange: str, timeframe: str,
                    start_date: datetime, end_date: datetime, initial_capital: float,
                    strategy_parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Run a comprehensive backtest with detailed analysis."""
        try:
            self.logger.info(f"Starting backtest: {strategy_id} on {symbol}")
            
            # Fetch historical data
            historical_data = self.fetch_historical_data(
                symbol, exchange, timeframe, start_date, end_date
            )
            
            if historical_data.empty:
                raise ValueError("No historical data available for backtesting")
            
            # Get strategy info
            strategy_info = strategy_manager.get_strategy_info(strategy_id)
            if not strategy_info:
                raise ValueError(f"Strategy not found: {strategy_id}")
            
            # Validate parameters
            validated_params = strategy_manager.validate_strategy_parameters(
                strategy_id, strategy_parameters
            )
            
            # Create strategy instance for backtesting
            strategy_instance = strategy_manager.create_strategy_instance(
                strategy_id=strategy_id,
                symbol=symbol,
                timeframe=timeframe,
                **validated_params
            )
            
            # Calculate technical indicators
            enhanced_data = self._calculate_indicators(historical_data, strategy_info, validated_params)
            
            # Run the actual backtest
            backtest_results = strategy_instance.run_backtest(
                enhanced_data, 
                initial_capital=initial_capital
            )
            
            # Enhance results with detailed analysis
            detailed_results = self._analyze_results(
                backtest_results, enhanced_data, initial_capital, strategy_info, validated_params
            )
            
            # Add chart data
            detailed_results['chart_data'] = self._prepare_chart_data(
                enhanced_data, backtest_results.get('trades_log', []), strategy_info, validated_params
            )
            
            self.logger.info(f"Backtest completed successfully for {strategy_id}")

            # Prepare data for database storage
            db_results = {
                "trades": backtest_results.get('trades_log', []),
                "daily_balances": backtest_results.get('equity_curve', []),
                "metrics": detailed_results.get('analysis', {}),
                "chart_data": detailed_results.get('chart_data', {}),
                "parameters": validated_params,
                "start_date": start_date,
                "end_date": end_date,
                "exchange": exchange,
                "pair": symbol,
                "timeframe": timeframe
            }

            return db_results
            
        except Exception as e:
            self.logger.error(f"Backtest error: {str(e)}")
            raise
    
    def _calculate_indicators(self, df: pd.DataFrame, strategy_info, parameters: Dict[str, Any]) -> pd.DataFrame:
        """Calculate technical indicators based on strategy type."""
        try:
            enhanced_df = df.copy()
            
            # Common indicators
            enhanced_df['sma_20'] = ta.trend.sma_indicator(enhanced_df['close'], window=20)
            enhanced_df['sma_50'] = ta.trend.sma_indicator(enhanced_df['close'], window=50)
            enhanced_df['ema_12'] = ta.trend.ema_indicator(enhanced_df['close'], window=12)
            enhanced_df['ema_26'] = ta.trend.ema_indicator(enhanced_df['close'], window=26)
            
            # RSI
            enhanced_df['rsi'] = ta.momentum.rsi(enhanced_df['close'], window=14)
            
            # MACD
            macd = ta.trend.MACD(enhanced_df['close'])
            enhanced_df['macd'] = macd.macd()
            enhanced_df['macd_signal'] = macd.macd_signal()
            enhanced_df['macd_histogram'] = macd.macd_diff()
            
            # Bollinger Bands
            bollinger = ta.volatility.BollingerBands(enhanced_df['close'])
            enhanced_df['bb_upper'] = bollinger.bollinger_hband()
            enhanced_df['bb_middle'] = bollinger.bollinger_mavg()
            enhanced_df['bb_lower'] = bollinger.bollinger_lband()
            
            # Volume indicators
            enhanced_df['volume_sma'] = ta.volume.volume_sma(enhanced_df['close'], enhanced_df['volume'])
            
            # Strategy-specific indicators
            if 'ema' in strategy_info.name.lower():
                # EMA-specific indicators
                short_period = parameters.get('short_ema_period', 10)
                long_period = parameters.get('long_ema_period', 20)
                enhanced_df[f'ema_{short_period}'] = ta.trend.ema_indicator(enhanced_df['close'], window=short_period)
                enhanced_df[f'ema_{long_period}'] = ta.trend.ema_indicator(enhanced_df['close'], window=long_period)
                
            elif 'rsi' in strategy_info.name.lower():
                # RSI-specific indicators
                rsi_period = parameters.get('rsi_period', 14)
                enhanced_df[f'rsi_{rsi_period}'] = ta.momentum.rsi(enhanced_df['close'], window=rsi_period)
                
            # Support and Resistance levels
            enhanced_df = self._calculate_support_resistance(enhanced_df)
            
            return enhanced_df
            
        except Exception as e:
            self.logger.error(f"Error calculating indicators: {str(e)}")
            return df
    
    def _calculate_support_resistance(self, df: pd.DataFrame, window: int = 20) -> pd.DataFrame:
        """Calculate dynamic support and resistance levels."""
        try:
            df['support'] = df['low'].rolling(window=window).min()
            df['resistance'] = df['high'].rolling(window=window).max()
            
            # Pivot points
            df['pivot'] = (df['high'] + df['low'] + df['close']) / 3
            df['r1'] = 2 * df['pivot'] - df['low']
            df['s1'] = 2 * df['pivot'] - df['high']
            df['r2'] = df['pivot'] + (df['high'] - df['low'])
            df['s2'] = df['pivot'] - (df['high'] - df['low'])
            
            return df
            
        except Exception as e:
            self.logger.error(f"Error calculating support/resistance: {str(e)}")
            return df
    
    def _analyze_results(self, backtest_results: Dict[str, Any], data: pd.DataFrame, 
                        initial_capital: float, strategy_info, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Perform detailed analysis of backtest results."""
        try:
            trades = backtest_results.get('trades_log', [])
            equity_curve = backtest_results.get('equity_curve', [])
            
            if not trades:
                return {
                    **backtest_results,
                    'analysis': {
                        'total_trades': 0,
                        'winning_trades': 0,
                        'losing_trades': 0,
                        'win_rate': 0,
                        'avg_win': 0,
                        'avg_loss': 0,
                        'profit_factor': 0,
                        'max_drawdown': 0,
                        'sharpe_ratio': 0,
                        'calmar_ratio': 0,
                        'sortino_ratio': 0,
                        'total_return': 0,
                        'annualized_return': 0,
                        'volatility': 0,
                        'risk_free_rate': 0.02
                    }
                }
            
            # Calculate performance metrics
            analysis = self._calculate_performance_metrics(trades, equity_curve, initial_capital, data)
            
            # Add strategy-specific analysis
            analysis['strategy_info'] = {
                'name': strategy_info.name,
                'parameters': parameters,
                'timeframe_analyzed': len(data),
                'data_quality': self._assess_data_quality(data)
            }
            
            return {
                **backtest_results,
                'analysis': analysis
            }
            
        except Exception as e:
            self.logger.error(f"Error analyzing results: {str(e)}")
            return backtest_results
    
    def _calculate_performance_metrics(self, trades: List[Dict], equity_curve: List[Dict], 
                                     initial_capital: float, data: pd.DataFrame) -> Dict[str, Any]:
        """Calculate comprehensive performance metrics."""
        try:
            if not trades:
                return {}
            
            # Basic trade statistics
            total_trades = len(trades)
            winning_trades = [t for t in trades if t.get('pnl_realized', 0) > 0]
            losing_trades = [t for t in trades if t.get('pnl_realized', 0) < 0]
            
            win_count = len(winning_trades)
            loss_count = len(losing_trades)
            win_rate = (win_count / total_trades * 100) if total_trades > 0 else 0
            
            # P&L calculations
            total_pnl = sum(t.get('pnl_realized', 0) for t in trades)
            avg_win = np.mean([t['pnl_realized'] for t in winning_trades]) if winning_trades else 0
            avg_loss = abs(np.mean([t['pnl_realized'] for t in losing_trades])) if losing_trades else 0
            
            # Profit factor
            gross_profit = sum(t['pnl_realized'] for t in winning_trades)
            gross_loss = abs(sum(t['pnl_realized'] for t in losing_trades))
            profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else 0
            
            # Returns and drawdown
            equity_values = [e['equity'] for e in equity_curve]
            returns = self._calculate_returns(equity_values)
            max_drawdown = self._calculate_max_drawdown(equity_values)
            
            # Risk metrics
            sharpe_ratio = self._calculate_sharpe_ratio(returns)
            sortino_ratio = self._calculate_sortino_ratio(returns)
            calmar_ratio = self._calculate_calmar_ratio(returns, max_drawdown)
            
            # Time-based metrics
            total_return = ((equity_values[-1] - initial_capital) / initial_capital * 100) if equity_values else 0
            trading_days = len(data)
            annualized_return = self._calculate_annualized_return(total_return, trading_days)
            volatility = np.std(returns) * np.sqrt(252) if returns else 0  # Annualized volatility
            
            return {
                'total_trades': total_trades,
                'winning_trades': win_count,
                'losing_trades': loss_count,
                'win_rate': round(win_rate, 2),
                'avg_win': round(avg_win, 2),
                'avg_loss': round(avg_loss, 2),
                'profit_factor': round(profit_factor, 2),
                'max_drawdown': round(max_drawdown, 2),
                'sharpe_ratio': round(sharpe_ratio, 2),
                'calmar_ratio': round(calmar_ratio, 2),
                'sortino_ratio': round(sortino_ratio, 2),
                'total_return': round(total_return, 2),
                'annualized_return': round(annualized_return, 2),
                'volatility': round(volatility, 2),
                'gross_profit': round(gross_profit, 2),
                'gross_loss': round(gross_loss, 2),
                'net_profit': round(total_pnl, 2),
                'largest_win': round(max([t.get('pnl_realized', 0) for t in trades]), 2),
                'largest_loss': round(min([t.get('pnl_realized', 0) for t in trades]), 2),
                'avg_trade_duration': self._calculate_avg_trade_duration(trades),
                'risk_free_rate': 0.02  # 2% risk-free rate assumption
            }
            
        except Exception as e:
            self.logger.error(f"Error calculating performance metrics: {str(e)}")
            return {}
    
    def _calculate_returns(self, equity_values: List[float]) -> List[float]:
        """Calculate daily returns from equity curve."""
        if len(equity_values) < 2:
            return []
        return [(equity_values[i] - equity_values[i-1]) / equity_values[i-1] for i in range(1, len(equity_values))]
    
    def _calculate_max_drawdown(self, equity_values: List[float]) -> float:
        """Calculate maximum drawdown percentage."""
        if not equity_values:
            return 0
        
        peak = equity_values[0]
        max_dd = 0
        
        for value in equity_values:
            if value > peak:
                peak = value
            drawdown = (peak - value) / peak * 100
            max_dd = max(max_dd, drawdown)
        
        return max_dd
    
    def _calculate_sharpe_ratio(self, returns: List[float], risk_free_rate: float = 0.02) -> float:
        """Calculate Sharpe ratio."""
        if not returns:
            return 0
        
        excess_returns = [r - risk_free_rate/252 for r in returns]  # Daily risk-free rate
        return (np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)) if np.std(excess_returns) > 0 else 0
    
    def _calculate_sortino_ratio(self, returns: List[float], risk_free_rate: float = 0.02) -> float:
        """Calculate Sortino ratio."""
        if not returns:
            return 0
        
        excess_returns = [r - risk_free_rate/252 for r in returns]
        downside_returns = [r for r in excess_returns if r < 0]
        
        if not downside_returns:
            return 0
        
        downside_std = np.std(downside_returns)
        return (np.mean(excess_returns) / downside_std * np.sqrt(252)) if downside_std > 0 else 0
    
    def _calculate_calmar_ratio(self, returns: List[float], max_drawdown: float) -> float:
        """Calculate Calmar ratio."""
        if not returns or max_drawdown == 0:
            return 0
        
        annualized_return = np.mean(returns) * 252
        return annualized_return / (max_drawdown / 100)
    
    def _calculate_annualized_return(self, total_return: float, trading_days: int) -> float:
        """Calculate annualized return."""
        if trading_days == 0:
            return 0
        return total_return * (252 / trading_days)
    
    def _calculate_avg_trade_duration(self, trades: List[Dict]) -> str:
        """Calculate average trade duration."""
        try:
            durations = []
            for trade in trades:
                if 'timestamp' in trade:
                    # This is simplified - in real implementation, you'd track entry and exit times
                    durations.append(1)  # Placeholder
            
            avg_duration = np.mean(durations) if durations else 0
            return f"{avg_duration:.1f} periods"
            
        except Exception:
            return "N/A"
    
    def _assess_data_quality(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Assess the quality of historical data."""
        try:
            return {
                'total_bars': len(data),
                'missing_data_points': data.isnull().sum().sum(),
                'data_completeness': round((1 - data.isnull().sum().sum() / (len(data) * len(data.columns))) * 100, 2),
                'outliers_detected': self._count_outliers(data),
                'average_volume': round(data['volume'].mean(), 2) if 'volume' in data.columns else 0
            }
        except Exception:
            return {'status': 'unknown'}
    
    def _count_outliers(self, data: pd.DataFrame) -> int:
        """Count outliers using IQR method."""
        try:
            numeric_cols = data.select_dtypes(include=[np.number]).columns
            outlier_count = 0
            
            for col in numeric_cols:
                Q1 = data[col].quantile(0.25)
                Q3 = data[col].quantile(0.75)
                IQR = Q3 - Q1
                lower = Q1 - 1.5 * IQR
                upper = Q3 + 1.5 * IQR
                outlier_count += ((data[col] < lower) | (data[col] > upper)).sum()
            
            return outlier_count
        except Exception:
            return 0
    
    def _prepare_chart_data(self, data: pd.DataFrame, trades: List[Dict], 
                          strategy_info, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare data for TradingView-style charts."""
        try:
            chart_data = {
                'candlestick': [],
                'indicators': {},
                'trades': [],
                'volumes': []
            }
            
            # Prepare candlestick data
            for _, row in data.iterrows():
                chart_data['candlestick'].append({
                    'time': int(row['timestamp'].timestamp() * 1000) if 'timestamp' in row.index else int(row.name.timestamp() * 1000),
                    'open': float(row['open']),
                    'high': float(row['high']),
                    'low': float(row['low']),
                    'close': float(row['close'])
                })
                
                # Volume data
                if 'volume' in row.index:
                    chart_data['volumes'].append({
                        'time': int(row['timestamp'].timestamp() * 1000) if 'timestamp' in row.index else int(row.name.timestamp() * 1000),
                        'value': float(row['volume']),
                        'color': '#26a69a' if row['close'] >= row['open'] else '#ef5350'
                    })
            
            # Add indicators to chart
            indicator_columns = [col for col in data.columns if col not in ['open', 'high', 'low', 'close', 'volume', 'timestamp']]
            
            for indicator in indicator_columns:
                if not data[indicator].isna().all():
                    chart_data['indicators'][indicator] = []
                    for _, row in data.iterrows():
                        if not pd.isna(row[indicator]):
                            chart_data['indicators'][indicator].append({
                                'time': int(row['timestamp'].timestamp() * 1000) if 'timestamp' in row.index else int(row.name.timestamp() * 1000),
                                'value': float(row[indicator])
                            })
            
            # Add trade markers
            for trade in trades:
                try:
                    trade_time = pd.to_datetime(trade['timestamp'])
                    chart_data['trades'].append({
                        'time': int(trade_time.timestamp() * 1000),
                        'type': trade.get('type', 'unknown'),
                        'price': float(trade.get('price', 0)),
                        'quantity': float(trade.get('quantity', 0)),
                        'pnl': float(trade.get('pnl_realized', 0)),
                        'reason': trade.get('reason', ''),
                        'side': 'buy' if trade.get('type') == 'buy' else 'sell'
                    })
                except Exception as e:
                    self.logger.warning(f"Error processing trade for chart: {str(e)}")
            
            return chart_data
            
        except Exception as e:
            self.logger.error(f"Error preparing chart data: {str(e)}")
            return {'candlestick': [], 'indicators': {}, 'trades': [], 'volumes': []}

# Global backtest engine instance
backtest_engine = BacktestEngine()