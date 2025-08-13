# data_storage.py
import sqlite3
import json
import pickle
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import threading
import time
import csv

class DataStorage:
    """Handle data persistence for currency converter"""
    
    def __init__(self, db_path: str = "currency_data.db"):
        self.db_path = db_path
        self.cache_file = "currency_cache.json"
        self.backup_dir = "backups"
        
        # Thread lock for database operations
        self.db_lock = threading.Lock()
        
        self._initialize_database()
        self._ensure_backup_directory()
        
    def _initialize_database(self):
        """Initialize SQLite database with required tables"""
        with self.db_lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Exchange rates table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS exchange_rates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_currency TEXT NOT NULL,
                    to_currency TEXT NOT NULL,
                    rate REAL NOT NULL,
                    timestamp DATETIME NOT NULL,
                    source TEXT,
                    UNIQUE(from_currency, to_currency, timestamp)
                )
            ''')
            
            # Historical data table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS historical_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_currency TEXT NOT NULL,
                    to_currency TEXT NOT NULL,
                    timestamp DATETIME NOT NULL,
                    open_rate REAL,
                    high_rate REAL,
                    low_rate REAL,
                    close_rate REAL,
                    volume REAL,
                    source TEXT,
                    UNIQUE(from_currency, to_currency, timestamp)
                )
            ''')
            
            # Currency metadata table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS currency_metadata (
                    code TEXT PRIMARY KEY,
                    name TEXT,
                    symbol TEXT,
                    country TEXT,
                    last_updated DATETIME
                )
            ''')
            
            # User preferences table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    updated_at DATETIME
                )
            ''')
            
            # Watchlist table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS watchlist (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_currency TEXT NOT NULL,
                    to_currency TEXT NOT NULL,
                    alert_threshold REAL,
                    alert_type TEXT CHECK(alert_type IN ('above', 'below')),
                    created_at DATETIME,
                    is_active BOOLEAN DEFAULT 1,
                    UNIQUE(from_currency, to_currency)
                )
            ''')
            
            # Create indexes for better performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_exchange_rates_currencies ON exchange_rates(from_currency, to_currency)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_exchange_rates_timestamp ON exchange_rates(timestamp)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_historical_data_currencies ON historical_data(from_currency, to_currency)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_historical_data_timestamp ON historical_data(timestamp)')
            
            conn.commit()
            conn.close()
            
    def _ensure_backup_directory(self):
        """Ensure backup directory exists"""
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir)
            
    def save_exchange_rate(self, from_currency: str, to_currency: str, rate: float, 
                          timestamp: datetime = None, source: str = None) -> bool:
        """Save exchange rate to database"""
        if timestamp is None:
            timestamp = datetime.now()
            
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT OR REPLACE INTO exchange_rates 
                    (from_currency, to_currency, rate, timestamp, source)
                    VALUES (?, ?, ?, ?, ?)
                ''', (from_currency, to_currency, rate, timestamp, source))
                
                conn.commit()
                conn.close()
                return True
                
        except sqlite3.Error as e:
            print(f"Database error saving exchange rate: {e}")
            return False
            
    def get_latest_rate(self, from_currency: str, to_currency: str) -> Optional[Dict[str, Any]]:
        """Get latest exchange rate from database"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT rate, timestamp, source FROM exchange_rates
                    WHERE from_currency = ? AND to_currency = ?
                    ORDER BY timestamp DESC LIMIT 1
                ''', (from_currency, to_currency))
                
                result = cursor.fetchone()
                conn.close()
                
                if result:
                    return {
                        'rate': result[0],
                        'timestamp': datetime.fromisoformat(result[1]) if isinstance(result[1], str) else result[1],
                        'source': result[2]
                    }
                return None
                
        except sqlite3.Error as e:
            print(f"Database error getting latest rate: {e}")
            return None
            
    def save_historical_data(self, from_currency: str, to_currency: str, 
                           historical_data: List[Dict[str, Any]]) -> bool:
        """Save historical OHLC data to database"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                for data_point in historical_data:
                    cursor.execute('''
                        INSERT OR REPLACE INTO historical_data
                        (from_currency, to_currency, timestamp, open_rate, high_rate, low_rate, close_rate, volume, source)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        from_currency, to_currency, data_point['timestamp'],
                        data_point.get('open'), data_point.get('high'),
                        data_point.get('low'), data_point.get('close', data_point.get('rate')),
                        data_point.get('volume'), data_point.get('source')
                    ))
                    
                conn.commit()
                conn.close()
                return True
                
        except sqlite3.Error as e:
            print(f"Database error saving historical data: {e}")
            return False
            
    def get_historical_data(self, from_currency: str, to_currency: str, 
                          hours_back: int = 24) -> List[Dict[str, Any]]:
        """Retrieve historical data from database"""
        try:
            cutoff_time = datetime.now() - timedelta(hours=hours_back)
            
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT timestamp, open_rate, high_rate, low_rate, close_rate, volume, source
                    FROM historical_data
                    WHERE from_currency = ? AND to_currency = ? AND timestamp >= ?
                    ORDER BY timestamp ASC
                ''', (from_currency, to_currency, cutoff_time))
                
                results = cursor.fetchall()
                conn.close()
                
                historical_data = []
                for row in results:
                    data_point = {
                        'timestamp': datetime.fromisoformat(row[0]) if isinstance(row[0], str) else row[0],
                        'open': row[1],
                        'high': row[2],
                        'low': row[3],
                        'close': row[4],
                        'rate': row[4],  # Use close as rate
                        'volume': row[5],
                        'source': row[6]
                    }
                    historical_data.append(data_point)
                    
                return historical_data
                
        except sqlite3.Error as e:
            print(f"Database error getting historical data: {e}")
            return []
            
    def save_currency_metadata(self, currencies: Dict[str, str]) -> bool:
        """Save currency metadata (code, name, etc.)"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                for code, name in currencies.items():
                    cursor.execute('''
                        INSERT OR REPLACE INTO currency_metadata
                        (code, name, last_updated)
                        VALUES (?, ?, ?)
                    ''', (code, name, datetime.now()))
                    
                conn.commit()
                conn.close()
                return True
                
        except sqlite3.Error as e:
            print(f"Database error saving currency metadata: {e}")
            return False
            
    def get_currency_metadata(self) -> Dict[str, str]:
        """Get stored currency metadata"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('SELECT code, name FROM currency_metadata')
                results = cursor.fetchall()
                conn.close()
                
                return {row[0]: row[1] for row in results}
                
        except sqlite3.Error as e:
            print(f"Database error getting currency metadata: {e}")
            return {}
            
    def save_user_preference(self, key: str, value: Any) -> bool:
        """Save user preference"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT OR REPLACE INTO user_preferences
                    (key, value, updated_at)
                    VALUES (?, ?, ?)
                ''', (key, json.dumps(value), datetime.now()))
                
                conn.commit()
                conn.close()
                return True
                
        except sqlite3.Error as e:
            print(f"Database error saving preference: {e}")
            return False
            
    def get_user_preference(self, key: str, default_value: Any = None) -> Any:
        """Get user preference"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('SELECT value FROM user_preferences WHERE key = ?', (key,))
                result = cursor.fetchone()
                conn.close()
                
                if result:
                    return json.loads(result[0])
                return default_value
                
        except (sqlite3.Error, json.JSONDecodeError) as e:
            print(f"Error getting preference: {e}")
            return default_value
            
    def add_to_watchlist(self, from_currency: str, to_currency: str, 
                        alert_threshold: float = None, alert_type: str = None) -> bool:
        """Add currency pair to watchlist"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT OR REPLACE INTO watchlist
                    (from_currency, to_currency, alert_threshold, alert_type, created_at)
                    VALUES (?, ?, ?, ?, ?)
                ''', (from_currency, to_currency, alert_threshold, alert_type, datetime.now()))
                
                conn.commit()
                conn.close()
                return True
                
        except sqlite3.Error as e:
            print(f"Database error adding to watchlist: {e}")
            return False
            
    def get_watchlist(self) -> List[Dict[str, Any]]:
        """Get user's watchlist"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT from_currency, to_currency, alert_threshold, alert_type, created_at
                    FROM watchlist WHERE is_active = 1
                    ORDER BY created_at DESC
                ''')
                
                results = cursor.fetchall()
                conn.close()
                
                watchlist = []
                for row in results:
                    item = {
                        'from_currency': row[0],
                        'to_currency': row[1],
                        'alert_threshold': row[2],
                        'alert_type': row[3],
                        'created_at': datetime.fromisoformat(row[4]) if isinstance(row[4], str) else row[4]
                    }
                    watchlist.append(item)
                    
                return watchlist
                
        except sqlite3.Error as e:
            print(f"Database error getting watchlist: {e}")
            return []
            
    def remove_from_watchlist(self, from_currency: str, to_currency: str) -> bool:
        """Remove currency pair from watchlist"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    UPDATE watchlist SET is_active = 0
                    WHERE from_currency = ? AND to_currency = ?
                ''', (from_currency, to_currency))
                
                conn.commit()
                conn.close()
                return True
                
        except sqlite3.Error as e:
            print(f"Database error removing from watchlist: {e}")
            return False
            
    def export_data_to_csv(self, filename: str, table: str = 'exchange_rates') -> bool:
        """Export database data to CSV file"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                if table == 'exchange_rates':
                    cursor.execute('SELECT * FROM exchange_rates ORDER BY timestamp DESC')
                    headers = ['ID', 'From Currency', 'To Currency', 'Rate', 'Timestamp', 'Source']
                elif table == 'historical_data':
                    cursor.execute('SELECT * FROM historical_data ORDER BY timestamp DESC')
                    headers = ['ID', 'From Currency', 'To Currency', 'Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume', 'Source']
                else:
                    return False
                    
                results = cursor.fetchall()
                conn.close()
                
                with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                    writer = csv.writer(csvfile)
                    writer.writerow(headers)
                    writer.writerows(results)
                    
                return True
                
        except (sqlite3.Error, IOError) as e:
            print(f"Error exporting data: {e}")
            return False
            
    def import_data_from_csv(self, filename: str, table: str = 'exchange_rates') -> bool:
        """Import data from CSV file"""
        try:
            with open(filename, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                
                with self.db_lock:
                    conn = sqlite3.connect(self.db_path)
                    cursor = conn.cursor()
                    
                    for row in reader:
                        if table == 'exchange_rates':
                            cursor.execute('''
                                INSERT OR IGNORE INTO exchange_rates
                                (from_currency, to_currency, rate, timestamp, source)
                                VALUES (?, ?, ?, ?, ?)
                            ''', (row['From Currency'], row['To Currency'], 
                                 float(row['Rate']), row['Timestamp'], row['Source']))
                        elif table == 'historical_data':
                            cursor.execute('''
                                INSERT OR IGNORE INTO historical_data
                                (from_currency, to_currency, timestamp, open_rate, high_rate, low_rate, close_rate, volume, source)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ''', (row['From Currency'], row['To Currency'], row['Timestamp'],
                                 float(row['Open']) if row['Open'] else None,
                                 float(row['High']) if row['High'] else None,
                                 float(row['Low']) if row['Low'] else None,
                                 float(row['Close']) if row['Close'] else None,
                                 float(row['Volume']) if row['Volume'] else None,
                                 row['Source']))
                                 
                    conn.commit()
                    conn.close()
                    
                return True
                
        except (IOError, ValueError, sqlite3.Error) as e:
            print(f"Error importing data: {e}")
            return False
            
    def backup_database(self) -> bool:
        """Create backup of database"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = os.path.join(self.backup_dir, f'currency_data_backup_{timestamp}.db')
            
            with self.db_lock:
                # Copy database file
                import shutil
                shutil.copy2(self.db_path, backup_filename)
                
            return True
            
        except Exception as e:
            print(f"Error creating backup: {e}")
            return False
            
    def restore_database(self, backup_filename: str) -> bool:
        """Restore database from backup"""
        try:
            if not os.path.exists(backup_filename):
                print(f"Backup file not found: {backup_filename}")
                return False
                
            with self.db_lock:
                import shutil
                # Create backup of current database first
                current_backup = f"{self.db_path}.restore_backup"
                shutil.copy2(self.db_path, current_backup)
                
                # Restore from backup
                shutil.copy2(backup_filename, self.db_path)
                
            return True
            
        except Exception as e:
            print(f"Error restoring database: {e}")
            return False
            
    def cleanup_old_data(self, days_to_keep: int = 30) -> bool:
        """Clean up old data from database"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Delete old exchange rates
                cursor.execute('DELETE FROM exchange_rates WHERE timestamp < ?', (cutoff_date,))
                
                # Delete old historical data
                cursor.execute('DELETE FROM historical_data WHERE timestamp < ?', (cutoff_date,))
                
                conn.commit()
                
                # Vacuum database to reclaim space
                cursor.execute('VACUUM')
                
                conn.close()
                return True
                
        except sqlite3.Error as e:
            print(f"Error cleaning up database: {e}")
            return False
            
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            with self.db_lock:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                stats = {}
                
                # Count records in each table
                cursor.execute('SELECT COUNT(*) FROM exchange_rates')
                stats['exchange_rates_count'] = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM historical_data')
                stats['historical_data_count'] = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM currency_metadata')
                stats['currencies_count'] = cursor.fetchone()[0]
                
                cursor.execute('SELECT COUNT(*) FROM watchlist WHERE is_active = 1')
                stats['watchlist_count'] = cursor.fetchone()[0]
                
                # Get date range of data
                cursor.execute('SELECT MIN(timestamp), MAX(timestamp) FROM exchange_rates')
                date_range = cursor.fetchone()
                if date_range[0]:
                    stats['data_range'] = {
                        'earliest': datetime.fromisoformat(date_range[0]) if isinstance(date_range[0], str) else date_range[0],
                        'latest': datetime.fromisoformat(date_range[1]) if isinstance(date_range[1], str) else date_range[1]
                    }
                    
                # Get database file size
                stats['file_size'] = os.path.getsize(self.db_path)
                
                conn.close()
                return stats
                
        except sqlite3.Error as e:
            print(f"Error getting database stats: {e}")
            return {}
            
    def close(self):
        """Clean up resources"""
        # Any cleanup needed when shutting down
        pass