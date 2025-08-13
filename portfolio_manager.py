# portfolio_manager.py
import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
import logging
import sqlite3
import threading
from dataclasses import dataclass, asdict

@dataclass
class Transaction:
    """Represents a currency transaction"""
    id: str
    from_currency: str
    to_currency: str
    from_amount: float
    to_amount: float
    exchange_rate: float
    timestamp: datetime
    transaction_type: str  # 'buy', 'sell', 'exchange'
    fees: float = 0.0
    notes: str = ""
    
class Portfolio:
    """Represents a currency portfolio"""
    
    def __init__(self, name: str = "Default Portfolio"):
        self.name = name
        self.created_at = datetime.now()
        self.balances: Dict[str, float] = {}
        self.transactions: List[Transaction] = []
        self.target_allocations: Dict[str, float] = {}
        
    def add_balance(self, currency: str, amount: float):
        """Add to currency balance"""
        if currency in self.balances:
            self.balances[currency] += amount
        else:
            self.balances[currency] = amount
            
    def subtract_balance(self, currency: str, amount: float) -> bool:
        """Subtract from currency balance"""
        if currency in self.balances and self.balances[currency] >= amount:
            self.balances[currency] -= amount
            return True
        return False
        
    def get_balance(self, currency: str) -> float:
        """Get currency balance"""
        return self.balances.get(currency, 0.0)
        
    def get_total_currencies(self) -> int:
        """Get number of currencies in portfolio"""
        return len([currency for currency, amount in self.balances.items() if amount > 0])
        
class PortfolioManager:
    """Manage currency portfolios and transactions"""
    
    def __init__(self, data_storage_path: str = "portfolio.db"):
        self.db_path = data_storage_path
        self.portfolios: Dict[str, Portfolio] = {}
        self.current_portfolio_id = None
        self.rate_callback = None
        
        # Thread lock for database operations
        self.db_lock = threading.Lock()
        
        self._initialize_database()
        self.load_portfolios()
        
    def _initialize_database(self):
        """Initialize portfolio database"""
        with self.db_lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Portfolios table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS portfolios (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    created_at DATETIME,
                    target_allocations TEXT,
                    metadata TEXT
                )
            ''')
            
            # Portfolio balances table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS portfolio_balances (
                    portfolio_id TEXT,
                    currency TEXT,
                    balance REAL,
                    updated_at DATETIME,
                    PRIMARY KEY (portfolio_id, currency),
                    FOREIGN KEY (portfolio_id) REFERENCES portfolios (id)
                )
            ''')
            
            # Transactions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id TEXT PRIMARY KEY,
                    portfolio_id TEXT,
                    from_currency TEXT,
                    to_currency TEXT,
                    from_amount REAL,
                    to_amount REAL,
                    exchange_rate REAL,
                    timestamp DATETIME,
                    transaction_type TEXT,
                    fees REAL DEFAULT 0,
                    notes TEXT,
                    FOREIGN KEY (portfolio_id) REFERENCES portfolios (id)
                )
            ''')
            
            # Portfolio performance tracking
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT,
                    snapshot_date DATE,
                    total_value_usd REAL,
                    currency_breakdown TEXT,
                    FOREIGN KEY (portfolio_id) REFERENCES portfolios (id)
                )
            ''')
            
            # Create indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_transactions_portfolio ON transactions(portfolio_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_transactions_timestamp ON transactions(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_snapshots_portfolio_date ON portfolio_snapshots(portfolio_id, snapshot_date)')
            
            conn.commit()
            conn.close()
            
    def create_portfolio(self, name: str) -> str:
        """Create a new portfolio"""
        portfolio_id = f"portfolio_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        portfolio = Portfolio(name)
        
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO portfolios (id, name, created_at, target_allocations, metadata)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    portfolio_id, name, portfolio.created_at, 
                    json.dumps(portfolio.target_allocations), 
                    json.dumps({})
                ))
                
                conn.commit()
                conn.close()
                
            self.portfolios[portfolio_id] = portfolio
            
            if not self.current_portfolio_id:
                self.current_portfolio_id = portfolio_id
                
            logging.info(f"Created portfolio: {name} ({portfolio_id})")
            return portfolio_id
            
        except Exception as e:
            logging.error(f"Error creating portfolio: {e}")
            return None
            
    def delete_portfolio(self, portfolio_id: str) -> bool:
        """Delete a portfolio"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Delete portfolio data
                cursor.execute('DELETE FROM portfolio_snapshots WHERE portfolio_id = ?', (portfolio_id,))
                cursor.execute('DELETE FROM transactions WHERE portfolio_id = ?', (portfolio_id,))
                cursor.execute('DELETE FROM portfolio_balances WHERE portfolio_id = ?', (portfolio_id,))
                cursor.execute('DELETE FROM portfolios WHERE id = ?', (portfolio_id,))
                
                conn.commit()
                conn.close()
                
            # Remove from memory
            if portfolio_id in self.portfolios:
                del self.portfolios[portfolio_id]
                
            # Update current portfolio if deleted
            if self.current_portfolio_id == portfolio_id:
                if self.portfolios:
                    self.current_portfolio_id = list(self.portfolios.keys())[0]
                else:
                    self.current_portfolio_id = None
                    
            logging.info(f"Deleted portfolio: {portfolio_id}")
            return True
            
        except Exception as e:
            logging.error(f"Error deleting portfolio: {e}")
            return False
            
    def get_portfolio(self, portfolio_id: str = None) -> Optional[Portfolio]:
        """Get portfolio by ID or current portfolio"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        return self.portfolios.get(portfolio_id)
        
    def list_portfolios(self) -> Dict[str, str]:
        """List all portfolios (ID -> Name mapping)"""
        return {pid: portfolio.name for pid, portfolio in self.portfolios.items()}
        
    def set_current_portfolio(self, portfolio_id: str) -> bool:
        """Set the current active portfolio"""
        if portfolio_id in self.portfolios:
            self.current_portfolio_id = portfolio_id
            return True
        return False
        
    def add_transaction(self, from_currency: str, to_currency: str, from_amount: float, 
                       to_amount: float, exchange_rate: float, 
                       transaction_type: str = 'exchange', fees: float = 0.0, 
                       notes: str = "", portfolio_id: str = None) -> str:
        """Add a new transaction"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        if not portfolio_id or portfolio_id not in self.portfolios:
            return None
            
        transaction_id = f"txn_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        
        transaction = Transaction(
            id=transaction_id,
            from_currency=from_currency.upper(),
            to_currency=to_currency.upper(),
            from_amount=from_amount,
            to_amount=to_amount,
            exchange_rate=exchange_rate,
            timestamp=datetime.now(),
            transaction_type=transaction_type,
            fees=fees,
            notes=notes
        )
        
        try:
            # Update portfolio balances
            portfolio = self.portfolios[portfolio_id]
            
            if transaction_type in ['sell', 'exchange']:
                if not portfolio.subtract_balance(from_currency, from_amount):
                    raise ValueError(f"Insufficient {from_currency} balance")
                    
            if transaction_type in ['buy', 'exchange']:
                portfolio.add_balance(to_currency, to_amount)
                
            # Save transaction to database
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO transactions 
                    (id, portfolio_id, from_currency, to_currency, from_amount, to_amount, 
                     exchange_rate, timestamp, transaction_type, fees, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    transaction_id, portfolio_id, transaction.from_currency, transaction.to_currency,
                    transaction.from_amount, transaction.to_amount, transaction.exchange_rate,
                    transaction.timestamp, transaction.transaction_type, transaction.fees, transaction.notes
                ))
                
                conn.commit()
                conn.close()
                
            # Update portfolio balances in database
            self._save_portfolio_balances(portfolio_id)
            
            # Add to portfolio transaction list
            portfolio.transactions.append(transaction)
            
            logging.info(f"Added transaction: {transaction_id}")
            return transaction_id
            
        except Exception as e:
            logging.error(f"Error adding transaction: {e}")
            return None
            
    def get_portfolio_value(self, portfolio_id: str = None, base_currency: str = 'USD') -> float:
        """Calculate total portfolio value in base currency"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio or not self.rate_callback:
            return 0.0
            
        total_value = 0.0
        
        for currency, amount in portfolio.balances.items():
            if amount > 0:
                if currency == base_currency:
                    total_value += amount
                else:
                    try:
                        rate = self.rate_callback(currency, base_currency)
                        if rate:
                            total_value += amount * rate
                    except Exception as e:
                        logging.warning(f"Could not get rate for {currency}/{base_currency}: {e}")
                        
        return total_value
        
    def get_portfolio_allocation(self, portfolio_id: str = None, base_currency: str = 'USD') -> Dict[str, Dict[str, float]]:
        """Get portfolio allocation breakdown"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio:
            return {}
            
        total_value = self.get_portfolio_value(portfolio_id, base_currency)
        if total_value == 0:
            return {}
            
        allocation = {}
        
        for currency, amount in portfolio.balances.items():
            if amount > 0:
                if currency == base_currency:
                    value = amount
                else:
                    try:
                        rate = self.rate_callback(currency, base_currency) if self.rate_callback else 1.0
                        value = amount * rate if rate else 0
                    except:
                        value = 0
                        
                percentage = (value / total_value * 100) if total_value > 0 else 0
                
                allocation[currency] = {
                    'amount': amount,
                    'value_in_base': value,
                    'percentage': percentage
                }
                
        return allocation
        
    def get_portfolio_performance(self, portfolio_id: str = None, days: int = 30) -> Dict[str, Any]:
        """Calculate portfolio performance metrics"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Get historical snapshots
                start_date = datetime.now() - timedelta(days=days)
                cursor.execute('''
                    SELECT snapshot_date, total_value_usd, currency_breakdown
                    FROM portfolio_snapshots
                    WHERE portfolio_id = ? AND snapshot_date >= ?
                    ORDER BY snapshot_date
                ''', (portfolio_id, start_date.date()))
                
                snapshots = cursor.fetchall()
                conn.close()
                
            if not snapshots:
                return {'error': 'No historical data available'}
                
            # Calculate performance metrics
            values = [row[1] for row in snapshots]
            dates = [row[0] for row in snapshots]
            
            current_value = values[-1] if values else 0
            initial_value = values[0] if values else 0
            
            total_return = (current_value - initial_value) / initial_value * 100 if initial_value > 0 else 0
            
            # Calculate daily returns
            daily_returns = []
            for i in range(1, len(values)):
                if values[i-1] > 0:
                    daily_return = (values[i] - values[i-1]) / values[i-1]
                    daily_returns.append(daily_return)
                    
            # Calculate volatility (standard deviation of daily returns)
            volatility = 0
            if len(daily_returns) > 1:
                mean_return = sum(daily_returns) / len(daily_returns)
                variance = sum((r - mean_return) ** 2 for r in daily_returns) / (len(daily_returns) - 1)
                volatility = (variance ** 0.5) * 100  # Convert to percentage
                
            # Calculate Sharpe ratio (assuming risk-free rate of 2%)
            risk_free_rate = 0.02 / 365  # Daily risk-free rate
            excess_returns = [r - risk_free_rate for r in daily_returns]
            sharpe_ratio = 0
            if volatility > 0:
                avg_excess_return = sum(excess_returns) / len(excess_returns) if excess_returns else 0
                sharpe_ratio = (avg_excess_return * 365) / (volatility / 100)
                
            # Calculate maximum drawdown
            max_drawdown = 0
            peak = values[0] if values else 0
            for value in values:
                if value > peak:
                    peak = value
                drawdown = (peak - value) / peak * 100 if peak > 0 else 0
                max_drawdown = max(max_drawdown, drawdown)
                
            return {
                'current_value': current_value,
                'initial_value': initial_value,
                'total_return_percent': total_return,
                'volatility_percent': volatility,
                'sharpe_ratio': sharpe_ratio,
                'max_drawdown_percent': max_drawdown,
                'total_days': len(values),
                'data_points': len(values)
            }
            
        except Exception as e:
            logging.error(f"Error calculating portfolio performance: {e}")
            return {'error': str(e)}
            
    def create_portfolio_snapshot(self, portfolio_id: str = None):
        """Create a daily snapshot of portfolio value"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio:
            return False
            
        try:
            total_value = self.get_portfolio_value(portfolio_id, 'USD')
            allocation = self.get_portfolio_allocation(portfolio_id, 'USD')
            
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Check if snapshot already exists for today
                today = datetime.now().date()
                cursor.execute('''
                    SELECT id FROM portfolio_snapshots
                    WHERE portfolio_id = ? AND snapshot_date = ?
                ''', (portfolio_id, today))
                
                if cursor.fetchone():
                    # Update existing snapshot
                    cursor.execute('''
                        UPDATE portfolio_snapshots
                        SET total_value_usd = ?, currency_breakdown = ?
                        WHERE portfolio_id = ? AND snapshot_date = ?
                    ''', (total_value, json.dumps(allocation), portfolio_id, today))
                else:
                    # Create new snapshot
                    cursor.execute('''
                        INSERT INTO portfolio_snapshots
                        (portfolio_id, snapshot_date, total_value_usd, currency_breakdown)
                        VALUES (?, ?, ?, ?)
                    ''', (portfolio_id, today, total_value, json.dumps(allocation)))
                    
                conn.commit()
                conn.close()
                
            return True
            
        except Exception as e:
            logging.error(f"Error creating portfolio snapshot: {e}")
            return False
            
    def get_transaction_history(self, portfolio_id: str = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get transaction history for portfolio"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM transactions
                    WHERE portfolio_id = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                ''', (portfolio_id, limit))
                
                rows = cursor.fetchall()
                conn.close()
                
            columns = ['id', 'portfolio_id', 'from_currency', 'to_currency', 'from_amount', 
                      'to_amount', 'exchange_rate', 'timestamp', 'transaction_type', 'fees', 'notes']
            
            transactions = []
            for row in rows:
                transaction_dict = dict(zip(columns, row))
                transaction_dict['timestamp'] = datetime.fromisoformat(transaction_dict['timestamp'])
                transactions.append(transaction_dict)
                
            return transactions
            
        except Exception as e:
            logging.error(f"Error getting transaction history: {e}")
            return []
            
    def set_target_allocation(self, target_allocations: Dict[str, float], portfolio_id: str = None) -> bool:
        """Set target allocation percentages for portfolio"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio:
            return False
            
        # Validate allocations sum to 100%
        total_allocation = sum(target_allocations.values())
        if abs(total_allocation - 100.0) > 0.01:
            logging.warning(f"Target allocations sum to {total_allocation}%, not 100%")
            
        portfolio.target_allocations = target_allocations.copy()
        
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    UPDATE portfolios
                    SET target_allocations = ?
                    WHERE id = ?
                ''', (json.dumps(target_allocations), portfolio_id))
                
                conn.commit()
                conn.close()
                
            return True
            
        except Exception as e:
            logging.error(f"Error setting target allocation: {e}")
            return False
            
    def get_rebalancing_suggestions(self, portfolio_id: str = None, base_currency: str = 'USD') -> List[Dict[str, Any]]:
        """Get suggestions for rebalancing portfolio to target allocation"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio or not portfolio.target_allocations:
            return []
            
        current_allocation = self.get_portfolio_allocation(portfolio_id, base_currency)
        total_value = self.get_portfolio_value(portfolio_id, base_currency)
        
        suggestions = []
        
        for currency, target_percent in portfolio.target_allocations.items():
            current_percent = current_allocation.get(currency, {}).get('percentage', 0)
            current_value = current_allocation.get(currency, {}).get('value_in_base', 0)
            target_value = total_value * (target_percent / 100)
            difference = target_value - current_value
            
            if abs(difference) > total_value * 0.01:  # Only suggest if difference > 1%
                action = 'buy' if difference > 0 else 'sell'
                suggestions.append({
                    'currency': currency,
                    'action': action,
                    'current_percent': current_percent,
                    'target_percent': target_percent,
                    'current_value': current_value,
                    'target_value': target_value,
                    'difference_value': abs(difference),
                    'difference_percent': abs(target_percent - current_percent)
                })
                
        # Sort by largest differences first
        suggestions.sort(key=lambda x: x['difference_percent'], reverse=True)
        
        return suggestions
        
    def export_portfolio_data(self, filename: str, portfolio_id: str = None) -> bool:
        """Export portfolio data to CSV"""
        if portfolio_id is None:
            portfolio_id = self.current_portfolio_id
            
        try:
            import csv
            
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                
                # Portfolio summary
                portfolio = self.get_portfolio(portfolio_id)
                writer.writerow(['Portfolio Summary'])
                writer.writerow(['Name', portfolio.name])
                writer.writerow(['Created', portfolio.created_at.strftime('%Y-%m-%d %H:%M:%S')])
                writer.writerow(['Total Value (USD)', self.get_portfolio_value(portfolio_id, 'USD')])
                writer.writerow([])
                
                # Current balances
                writer.writerow(['Current Balances'])
                writer.writerow(['Currency', 'Amount', 'Value (USD)', 'Percentage'])
                allocation = self.get_portfolio_allocation(portfolio_id, 'USD')
                for currency, data in allocation.items():
                    writer.writerow([
                        currency, 
                        f"{data['amount']:.6f}", 
                        f"{data['value_in_base']:.2f}",
                        f"{data['percentage']:.2f}%"
                    ])
                writer.writerow([])
                
                # Transaction history
                writer.writerow(['Transaction History'])
                writer.writerow(['Date', 'Type', 'From Currency', 'From Amount', 'To Currency', 'To Amount', 'Rate', 'Fees', 'Notes'])
                transactions = self.get_transaction_history(portfolio_id, limit=1000)
                for txn in transactions:
                    writer.writerow([
                        txn['timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
                        txn['transaction_type'],
                        txn['from_currency'],
                        f"{txn['from_amount']:.6f}",
                        txn['to_currency'],
                        f"{txn['to_amount']:.6f}",
                        f"{txn['exchange_rate']:.6f}",
                        f"{txn['fees']:.2f}",
                        txn['notes']
                    ])
                    
            return True
            
        except Exception as e:
            logging.error(f"Error exporting portfolio data: {e}")
            return False
            
    def _save_portfolio_balances(self, portfolio_id: str):
        """Save portfolio balances to database"""
        portfolio = self.get_portfolio(portfolio_id)
        if not portfolio:
            return
            
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Clear existing balances
                cursor.execute('DELETE FROM portfolio_balances WHERE portfolio_id = ?', (portfolio_id,))
                
                # Insert current balances
                for currency, balance in portfolio.balances.items():
                    if balance > 0:
                        cursor.execute('''
                            INSERT INTO portfolio_balances (portfolio_id, currency, balance, updated_at)
                            VALUES (?, ?, ?, ?)
                        ''', (portfolio_id, currency, balance, datetime.now()))
                        
                conn.commit()
                conn.close()
                
        except Exception as e:
            logging.error(f"Error saving portfolio balances: {e}")
            
    def load_portfolios(self):
        """Load portfolios from database"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Load portfolios
                cursor.execute('SELECT id, name, created_at, target_allocations FROM portfolios')
                portfolio_rows = cursor.fetchall()
                
                for row in portfolio_rows:
                    portfolio_id, name, created_at_str, target_allocations_str = row
                    
                    portfolio = Portfolio(name)
                    portfolio.created_at = datetime.fromisoformat(created_at_str)
                    
                    if target_allocations_str:
                        try:
                            portfolio.target_allocations = json.loads(target_allocations_str)
                        except:
                            portfolio.target_allocations = {}
                            
                    # Load balances
                    cursor.execute('SELECT currency, balance FROM portfolio_balances WHERE portfolio_id = ?', (portfolio_id,))
                    balance_rows = cursor.fetchall()
                    
                    for currency, balance in balance_rows:
                        portfolio.balances[currency] = balance
                        
                    # Load recent transactions
                    cursor.execute('''
                        SELECT id, from_currency, to_currency, from_amount, to_amount, 
                               exchange_rate, timestamp, transaction_type, fees, notes
                        FROM transactions 
                        WHERE portfolio_id = ? 
                        ORDER BY timestamp DESC 
                        LIMIT 100
                    ''', (portfolio_id,))
                    
                    transaction_rows = cursor.fetchall()
                    
                    for txn_row in transaction_rows:
                        transaction = Transaction(
                            id=txn_row[0],
                            from_currency=txn_row[1],
                            to_currency=txn_row[2],
                            from_amount=txn_row[3],
                            to_amount=txn_row[4],
                            exchange_rate=txn_row[5],
                            timestamp=datetime.fromisoformat(txn_row[6]),
                            transaction_type=txn_row[7],
                            fees=txn_row[8] or 0.0,
                            notes=txn_row[9] or ""
                        )
                        portfolio.transactions.append(transaction)
                        
                    self.portfolios[portfolio_id] = portfolio
                    
                conn.close()
                
                # Set current portfolio if none set
                if self.portfolios and not self.current_portfolio_id:
                    self.current_portfolio_id = list(self.portfolios.keys())[0]
                    
        except Exception as e:
            logging.error(f"Error loading portfolios: {e}")
            
    def set_rate_callback(self, callback):
        """Set callback function for getting exchange rates"""
        self.rate_callback = callback
        
    def cleanup_old_snapshots(self, days_to_keep: int = 365):
        """Clean up old portfolio snapshots"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('DELETE FROM portfolio_snapshots WHERE snapshot_date < ?', (cutoff_date.date(),))
                
                conn.commit()
                conn.close()
                
        except Exception as e:
            logging.error(f"Error cleaning up old snapshots: {e}")