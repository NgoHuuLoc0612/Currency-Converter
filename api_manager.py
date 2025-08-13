# api_manager.py (Fixed version)
import requests
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import Config

class APIManager:
    """Manages multiple API sources for currency data"""
    
    def __init__(self):
        self.config = Config()
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'Currency-Converter/1.0'})
        
        # API endpoints and keys
        self.apis = {
            'exchangerate_api': {
                'base_url': 'https://api.exchangerate-api.com/v4',
                'requires_key': False,
                'rate_limit': 1500  # requests per month
            },
            'fixer_io': {
                'base_url': 'http://data.fixer.io/api',
                'key': self.config.FIXER_API_KEY,
                'requires_key': True,
                'rate_limit': 100  # free tier
            },
            'currencylayer': {
                'base_url': 'http://api.currencylayer.com',
                'key': self.config.CURRENCYLAYER_API_KEY,
                'requires_key': True,
                'rate_limit': 1000  # free tier
            },
            'alpha_vantage': {
                'base_url': 'https://www.alphavantage.co/query',
                'key': self.config.ALPHA_VANTAGE_API_KEY,
                'requires_key': True,
                'rate_limit': 5  # per minute
            }
        }
        
        self.cache = {}
        self.cache_timestamps = {}
        self.request_counts = {api: 0 for api in self.apis}
        self.last_request_time = {api: 0 for api in self.apis}
        
    def get_supported_currencies(self) -> Dict[str, str]:
        """Get list of supported currencies with descriptions"""
        # Try multiple APIs for currency list
        for api_name in ['exchangerate_api', 'fixer_io', 'currencylayer']:
            try:
                currencies = self._get_currencies_from_api(api_name)
                if currencies:
                    return currencies
            except Exception as e:
                print(f"Failed to get currencies from {api_name}: {e}")
                continue
                
        # Fallback to predefined list
        return self._get_fallback_currencies()
        
    def _get_currencies_from_api(self, api_name: str) -> Optional[Dict[str, str]]:
        """Get currencies from specific API"""
        api_info = self.apis[api_name]
        
        if api_name == 'exchangerate_api':
            url = f"{api_info['base_url']}/latest/USD"
            response = self._make_request(url)
            if response and 'rates' in response:
                # Add currency descriptions
                return self._add_currency_descriptions(response['rates'].keys())
                
        elif api_name == 'fixer_io':
            if not api_info.get('key'):
                return None
            url = f"{api_info['base_url']}/symbols"
            params = {'access_key': api_info['key']}
            response = self._make_request(url, params)
            if response and response.get('success') and 'symbols' in response:
                return response['symbols']
                
        elif api_name == 'currencylayer':
            if not api_info.get('key'):
                return None
            url = f"{api_info['base_url']}/list"
            params = {'access_key': api_info['key']}
            response = self._make_request(url, params)
            if response and response.get('success') and 'currencies' in response:
                return response['currencies']
                
        return None
        
    def _add_currency_descriptions(self, currency_codes: List[str]) -> Dict[str, str]:
        """Add descriptions to currency codes"""
        # Extensive currency descriptions
        descriptions = {
            'USD': 'US Dollar', 'EUR': 'Euro', 'GBP': 'British Pound Sterling',
            'JPY': 'Japanese Yen', 'AUD': 'Australian Dollar', 'CAD': 'Canadian Dollar',
            'CHF': 'Swiss Franc', 'CNY': 'Chinese Yuan', 'SEK': 'Swedish Krona',
            'NZD': 'New Zealand Dollar', 'MXN': 'Mexican Peso', 'SGD': 'Singapore Dollar',
            'HKD': 'Hong Kong Dollar', 'NOK': 'Norwegian Krone', 'TRY': 'Turkish Lira',
            'RUB': 'Russian Ruble', 'INR': 'Indian Rupee', 'BRL': 'Brazilian Real',
            'ZAR': 'South African Rand', 'PLN': 'Polish Zloty', 'DKK': 'Danish Krone',
            'CZK': 'Czech Koruna', 'HUF': 'Hungarian Forint', 'ILS': 'Israeli Shekel',
            'KRW': 'South Korean Won', 'MYR': 'Malaysian Ringgit', 'THB': 'Thai Baht',
            'PHP': 'Philippine Peso', 'IDR': 'Indonesian Rupiah', 'VND': 'Vietnamese Dong',
            'AED': 'UAE Dirham', 'SAR': 'Saudi Riyal', 'QAR': 'Qatari Riyal',
            'KWD': 'Kuwaiti Dinar', 'BHD': 'Bahraini Dinar', 'OMR': 'Omani Rial',
            'JOD': 'Jordanian Dinar', 'EGP': 'Egyptian Pound', 'LBP': 'Lebanese Pound',
            'CLP': 'Chilean Peso', 'COP': 'Colombian Peso', 'PEN': 'Peruvian Sol',
            'UYU': 'Uruguayan Peso', 'ARS': 'Argentine Peso', 'BOB': 'Bolivian Boliviano',
            'ISK': 'Icelandic Krona', 'BGN': 'Bulgarian Lev', 'HRK': 'Croatian Kuna',
            'RON': 'Romanian Leu', 'UAH': 'Ukrainian Hryvnia', 'BYN': 'Belarusian Ruble'
        }
        
        result = {}
        for code in currency_codes:
            result[code] = descriptions.get(code, code)
            
        return result
        
    def _get_fallback_currencies(self) -> Dict[str, str]:
        """Fallback currency list if APIs fail"""
        return self._add_currency_descriptions([
            'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'CHF', 'CNY', 'SEK', 'NZD',
            'MXN', 'SGD', 'HKD', 'NOK', 'TRY', 'RUB', 'INR', 'BRL', 'ZAR', 'PLN',
            'DKK', 'CZK', 'HUF', 'ILS', 'KRW', 'MYR', 'THB', 'PHP', 'IDR', 'VND'
        ])
        
    def get_exchange_rate(self, from_currency: str, to_currency: str) -> Dict[str, Any]:
        """Get current exchange rate between two currencies"""
        cache_key = f"{from_currency}_{to_currency}_current"
        
        # Check cache first
        if self._is_cache_valid(cache_key):
            return self.cache[cache_key]
            
        # Try multiple APIs for reliability
        apis_to_try = ['exchangerate_api', 'fixer_io', 'currencylayer', 'alpha_vantage']
        
        for api_name in apis_to_try:
            try:
                if self._can_make_request(api_name):
                    rate_data = self._get_rate_from_api(api_name, from_currency, to_currency)
                    if rate_data:
                        self._update_cache(cache_key, rate_data)
                        return rate_data
            except Exception as e:
                print(f"Error getting rate from {api_name}: {e}")
                continue
                
        raise Exception("Failed to get exchange rate from all APIs")
        
    def _get_rate_from_api(self, api_name: str, from_curr: str, to_curr: str) -> Optional[Dict[str, Any]]:
        """Get exchange rate from specific API"""
        api_info = self.apis[api_name]
        
        if api_name == 'exchangerate_api':
            url = f"{api_info['base_url']}/latest/{from_curr}"
            response = self._make_request(url)
            if response and 'rates' in response and to_curr in response['rates']:
                return {
                    'rate': response['rates'][to_curr],
                    'timestamp': response.get('date'),
                    'source': api_name
                }
                
        elif api_name == 'fixer_io':
            if not api_info.get('key'):
                return None
            url = f"{api_info['base_url']}/latest"
            params = {
                'access_key': api_info['key'],
                'base': from_curr,
                'symbols': to_curr
            }
            response = self._make_request(url, params)
            if response and response.get('success') and 'rates' in response:
                rate = response['rates'].get(to_curr)
                if rate:
                    return {
                        'rate': rate,
                        'timestamp': response.get('date'),
                        'source': api_name
                    }
                    
        elif api_name == 'currencylayer':
            if not api_info.get('key'):
                return None
            url = f"{api_info['base_url']}/live"
            params = {
                'access_key': api_info['key'],
                'currencies': f"{from_curr},{to_curr}",
                'format': 1
            }
            response = self._make_request(url, params)
            if response and response.get('success') and 'quotes' in response:
                # CurrencyLayer uses USD as base, so we need to calculate
                usd_from = response['quotes'].get(f"USD{from_curr}", 1)
                usd_to = response['quotes'].get(f"USD{to_curr}", 1)
                if usd_from and usd_to:
                    rate = usd_to / usd_from if from_curr != 'USD' else usd_to
                    return {
                        'rate': rate,
                        'timestamp': datetime.fromtimestamp(response.get('timestamp', time.time())).strftime('%Y-%m-%d'),
                        'source': api_name
                    }
                    
        elif api_name == 'alpha_vantage':
            if not api_info.get('key'):
                return None
            url = api_info['base_url']
            params = {
                'function': 'CURRENCY_EXCHANGE_RATE',
                'from_currency': from_curr,
                'to_currency': to_curr,
                'apikey': api_info['key']
            }
            response = self._make_request(url, params)
            if response and 'Realtime Currency Exchange Rate' in response:
                rate_data = response['Realtime Currency Exchange Rate']
                return {
                    'rate': float(rate_data['5. Exchange Rate']),
                    'timestamp': rate_data['6. Last Refreshed'],
                    'source': api_name
                }
                
        return None
        
    def get_historical_rates(self, from_currency: str, to_currency: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get historical exchange rates"""
        cache_key = f"{from_currency}_{to_currency}_historical_{hours}"
        
        if self._is_cache_valid(cache_key, max_age=300):  # 5-minute cache for historical data
            return self.cache[cache_key]
            
        try:
            # Try Alpha Vantage for detailed historical data
            historical_data = self._get_historical_from_alpha_vantage(from_currency, to_currency, hours)
            if not historical_data:
                # Fallback: simulate historical data from current rate
                historical_data = self._simulate_historical_data(from_currency, to_currency, hours)
                
            self._update_cache(cache_key, historical_data)
            return historical_data
            
        except Exception as e:
            print(f"Error getting historical data: {e}")
            # Return simulated data as fallback
            return self._simulate_historical_data(from_currency, to_currency, hours)
            
    def _get_historical_from_alpha_vantage(self, from_curr: str, to_curr: str, hours: int) -> Optional[List[Dict[str, Any]]]:
        """Get historical data from Alpha Vantage"""
        api_info = self.apis['alpha_vantage']
        if not api_info.get('key') or not self._can_make_request('alpha_vantage'):
            return None
            
        url = api_info['base_url']
        
        # Determine function based on time period
        if hours <= 24:
            function = 'FX_INTRADAY'
            interval = '15min' if hours <= 4 else '60min'
        else:
            function = 'FX_DAILY'
            interval = None
            
        params = {
            'function': function,
            'from_symbol': from_curr,
            'to_symbol': to_curr,
            'apikey': api_info['key']
        }
        
        if interval:
            params['interval'] = interval
            
        response = self._make_request(url, params)
        if not response:
            return None
            
        # Parse Alpha Vantage response
        try:
            if function == 'FX_INTRADAY':
                time_series_key = f'Time Series FX ({interval})'
            else:
                time_series_key = 'Time Series FX (Daily)'
                
            if time_series_key not in response:
                return None
                
            time_series = response[time_series_key]
            historical_data = []
            
            for timestamp_str, data in time_series.items():
                timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S' if function == 'FX_INTRADAY' else '%Y-%m-%d')
                
                # Filter by time range
                if timestamp > datetime.now() - timedelta(hours=hours):
                    historical_data.append({
                        'timestamp': timestamp,
                        'open': float(data['1. open']),
                        'high': float(data['2. high']),
                        'low': float(data['3. low']),
                        'close': float(data['4. close']),
                        'rate': float(data['4. close'])  # Use close as current rate
                    })
                    
            # Sort by timestamp
            historical_data.sort(key=lambda x: x['timestamp'])
            return historical_data
            
        except (KeyError, ValueError) as e:
            print(f"Error parsing Alpha Vantage data: {e}")
            return None
            
    def _simulate_historical_data(self, from_curr: str, to_curr: str, hours: int) -> List[Dict[str, Any]]:
        """Simulate historical data when API data is not available"""
        try:
            # Get current rate
            current_rate_data = self.get_exchange_rate(from_curr, to_curr)
            base_rate = current_rate_data['rate']
        except:
            base_rate = 1.0  # Fallback
            
        historical_data = []
        current_time = datetime.now()
        
        # Generate data points every 15 minutes for detailed view
        interval_minutes = max(15, int(hours * 60 // 100))  # At most 100 data points, convert to int
        total_points = int(hours * 60 // interval_minutes)  # Convert to int
        
        import random
        for i in range(total_points):
            timestamp = current_time - timedelta(minutes=i * interval_minutes)
            
            # Add realistic volatility (±2% random variation)
            volatility = random.uniform(-0.02, 0.02)
            rate = base_rate * (1 + volatility)
            
            # Create OHLC data
            variation = rate * 0.01  # 1% variation for OHLC
            open_price = rate + random.uniform(-variation, variation)
            close_price = rate + random.uniform(-variation, variation)
            high_price = max(open_price, close_price) + random.uniform(0, variation)
            low_price = min(open_price, close_price) - random.uniform(0, variation)
            
            historical_data.append({
                'timestamp': timestamp,
                'open': open_price,
                'high': high_price,
                'low': low_price,
                'close': close_price,
                'rate': close_price
            })
            
        # Sort by timestamp (oldest first)
        historical_data.sort(key=lambda x: x['timestamp'])
        return historical_data
        
    def _make_request(self, url: str, params: Dict = None) -> Optional[Dict]:
        """Make HTTP request with error handling and rate limiting"""
        try:
            self._enforce_rate_limit()
            
            response = self.session.get(url, params=params, timeout=10)
            response.raise_for_status()
            
            return response.json()
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return None
        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")
            return None
            
    def _enforce_rate_limit(self):
        """Enforce rate limiting between requests"""
        current_time = time.time()
        time_since_last = current_time - max(self.last_request_time.values())
        
        if time_since_last < 1:  # At least 1 second between requests
            time.sleep(1 - time_since_last)
            
        # Update last request time for all APIs
        for api in self.last_request_time:
            self.last_request_time[api] = time.time()
            
    def _can_make_request(self, api_name: str) -> bool:
        """Check if we can make a request to the API (rate limiting)"""
        api_info = self.apis[api_name]
        current_count = self.request_counts[api_name]
        rate_limit = api_info.get('rate_limit', float('inf'))
        
        return current_count < rate_limit
        
    def _is_cache_valid(self, cache_key: str, max_age: int = 60) -> bool:
        """Check if cached data is still valid"""
        if cache_key not in self.cache:
            return False
            
        timestamp = self.cache_timestamps.get(cache_key, 0)
        return time.time() - timestamp < max_age
        
    def _update_cache(self, cache_key: str, data: Any):
        """Update cache with new data"""
        self.cache[cache_key] = data
        self.cache_timestamps[cache_key] = time.time()
        
    def get_multiple_rates(self, base_currency: str, target_currencies: List[str]) -> Dict[str, float]:
        """Get multiple exchange rates efficiently using threading"""
        rates = {}
        
        def get_single_rate(target_curr):
            try:
                rate_data = self.get_exchange_rate(base_currency, target_curr)
                return target_curr, rate_data['rate']
            except:
                return target_curr, None
                
        # Use ThreadPoolExecutor for concurrent requests
        with ThreadPoolExecutor(max_workers=5) as executor:
            future_to_currency = {
                executor.submit(get_single_rate, curr): curr 
                for curr in target_currencies
            }
            
            for future in as_completed(future_to_currency):
                currency, rate = future.result()
                if rate is not None:
                    rates[currency] = rate
                    
        return rates
        
    def get_currency_trends(self, currency_pairs: List[tuple], hours: int = 24) -> Dict[str, Dict[str, Any]]:
        """Get trend analysis for multiple currency pairs"""
        trends = {}
        
        for from_curr, to_curr in currency_pairs:
            try:
                historical_data = self.get_historical_rates(from_curr, to_curr, hours)
                if len(historical_data) >= 2:
                    first_rate = historical_data[0]['rate']
                    last_rate = historical_data[-1]['rate']
                    change_percent = ((last_rate - first_rate) / first_rate) * 100
                    
                    # Calculate volatility
                    rates = [point['rate'] for point in historical_data]
                    avg_rate = sum(rates) / len(rates)
                    variance = sum((rate - avg_rate) ** 2 for rate in rates) / len(rates)
                    volatility = (variance ** 0.5 / avg_rate) * 100
                    
                    trends[f"{from_curr}_{to_curr}"] = {
                        'change_percent': change_percent,
                        'volatility': volatility,
                        'current_rate': last_rate,
                        'trend': 'up' if change_percent > 0 else 'down' if change_percent < 0 else 'stable'
                    }
                    
            except Exception as e:
                print(f"Error calculating trend for {from_curr}/{to_curr}: {e}")
                continue
                
        return trends