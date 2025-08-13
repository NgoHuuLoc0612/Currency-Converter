# config.py
import os
from typing import Dict, Any

class Config:
    """Configuration settings for the currency converter"""
    
    def __init__(self):
        # API Keys (get from environment variables or set directly)
        self.FIXER_API_KEY = os.getenv('FIXER_API_KEY', 'your_fixer_io_key_here')
        self.CURRENCYLAYER_API_KEY = os.getenv('CURRENCYLAYER_API_KEY', 'your_currencylayer_api_key_here')
        self.ALPHA_VANTAGE_API_KEY = os.getenv('ALPHA_VANTAGE_API_KEY', 'your_alpha_vantage_api_key_here')
        self.OPENEXCHANGERATES_API_KEY = os.getenv('OPENEXCHANGERATES_API_KEY', 'your_openexchangerates_api_key_here')
        
        # Update intervals (in seconds)
        self.REAL_TIME_UPDATE_INTERVAL = 30  # 30 seconds for real-time updates
        self.CACHE_EXPIRY_SECONDS = 60  # 1 minute cache expiry
        self.HISTORICAL_DATA_CACHE_EXPIRY = 300  # 5 minutes for historical data
        
        # Database settings
        self.DATABASE_PATH = 'currency_data.db'
        self.BACKUP_INTERVAL_HOURS = 24  # Auto backup every 24 hours
        self.DATA_RETENTION_DAYS = 90  # Keep data for 90 days
        
        # Chart settings
        self.CHART_SETTINGS = {
            'figure_size': (12, 8),
            'dpi': 100,
            'style': 'default',
            'color_scheme': 'professional',
            'animation_interval': 1000,  # 1 second for real-time charts
            'max_data_points': 1000  # Maximum points to display on charts
        }
        
        # UI settings
        self.UI_SETTINGS = {
            'window_size': '1400x900',
            'theme': 'default',
            'font_family': 'Arial',
            'font_size': 10,
            'auto_refresh_enabled': True,
            'notification_enabled': True
        }
        
        # Network settings
        self.NETWORK_SETTINGS = {
            'request_timeout': 10,  # 10 seconds
            'max_retries': 3,
            'retry_delay': 1,  # 1 second between retries
            'user_agent': 'Professional-Currency-Converter/1.0'
        }
        
        # Default currency pairs for monitoring
        self.DEFAULT_CURRENCY_PAIRS = [
            ('USD', 'EUR'),
            ('USD', 'GBP'),
            ('USD', 'JPY'),
            ('EUR', 'GBP'),
            ('GBP', 'JPY'),
            ('USD', 'CAD'),
            ('USD', 'AUD'),
            ('USD', 'CHF')
        ]
        
        # Major currencies for quick access
        self.MAJOR_CURRENCIES = [
            'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'CHF', 'CNY',
            'SEK', 'NZD', 'MXN', 'SGD', 'HKD', 'NOK', 'TRY', 'RUB',
            'INR', 'BRL', 'ZAR', 'KRW'
        ]
        
        # Alert thresholds
        self.ALERT_SETTINGS = {
            'default_threshold_percent': 1.0,  # 1% change
            'max_alerts_per_hour': 10,
            'sound_enabled': True,
            'email_enabled': False,
            'desktop_notification_enabled': True
        }
        
        # Export settings
        self.EXPORT_SETTINGS = {
            'default_format': 'csv',
            'supported_formats': ['csv', 'json', 'xlsx'],
            'include_metadata': True,
            'date_format': '%Y-%m-%d %H:%M:%S'
        }
        
        # API rate limits (requests per hour)
        self.API_RATE_LIMITS = {
            'exchangerate_api': 1500,
            'fixer_io': 100,  # Free tier
            'currencylayer': 1000,  # Free tier
            'alpha_vantage': 500,  # Free tier
            'openexchangerates': 1000  # Free tier
        }
        
        # Feature flags
        self.FEATURES = {
            'advanced_charting': True,
            'real_time_updates': True,
            'data_export': True,
            'watchlist': True,
            'alerts': True,
            'historical_analysis': True,
            'portfolio_tracking': True,
            'api_fallback': True
        }
        
        # Logging settings
        self.LOGGING_SETTINGS = {
            'level': 'INFO',
            'file_path': 'currency_converter.log',
            'max_file_size': 10 * 1024 * 1024,  # 10 MB
            'backup_count': 5,
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        }
        
    def get_api_key(self, api_name: str) -> str:
        """Get API key for specified service"""
        api_keys = {
            'fixer': self.FIXER_API_KEY,
            'currencylayer': self.CURRENCYLAYER_API_KEY,
            'alpha_vantage': self.ALPHA_VANTAGE_API_KEY,
            'openexchangerates': self.OPENEXCHANGERATES_API_KEY
        }
        return api_keys.get(api_name, '')
        
    def is_feature_enabled(self, feature_name: str) -> bool:
        """Check if a feature is enabled"""
        return self.FEATURES.get(feature_name, False)
        
    def get_chart_setting(self, setting_name: str) -> Any:
        """Get chart setting"""
        return self.CHART_SETTINGS.get(setting_name)
        
    def get_ui_setting(self, setting_name: str) -> Any:
        """Get UI setting"""
        return self.UI_SETTINGS.get(setting_name)
        
    def update_setting(self, category: str, setting_name: str, value: Any):
        """Update a configuration setting"""
        if hasattr(self, category.upper() + '_SETTINGS'):
            settings_dict = getattr(self, category.upper() + '_SETTINGS')
            settings_dict[setting_name] = value
            
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return {
            'api_keys': {
                'fixer': self.FIXER_API_KEY,
                'currencylayer': self.CURRENCYLAYER_API_KEY,
                'alpha_vantage': self.ALPHA_VANTAGE_API_KEY,
                'openexchangerates': self.OPENEXCHANGERATES_API_KEY
            },
            'intervals': {
                'real_time_update': self.REAL_TIME_UPDATE_INTERVAL,
                'cache_expiry': self.CACHE_EXPIRY_SECONDS,
                'historical_cache_expiry': self.HISTORICAL_DATA_CACHE_EXPIRY
            },
            'database': {
                'path': self.DATABASE_PATH,
                'backup_interval': self.BACKUP_INTERVAL_HOURS,
                'retention_days': self.DATA_RETENTION_DAYS
            },
            'chart_settings': self.CHART_SETTINGS,
            'ui_settings': self.UI_SETTINGS,
            'network_settings': self.NETWORK_SETTINGS,
            'alert_settings': self.ALERT_SETTINGS,
            'export_settings': self.EXPORT_SETTINGS,
            'features': self.FEATURES,
            'logging_settings': self.LOGGING_SETTINGS
        }
        
    def from_dict(self, config_dict: Dict[str, Any]):
        """Load configuration from dictionary"""
        if 'api_keys' in config_dict:
            keys = config_dict['api_keys']
            self.FIXER_API_KEY = keys.get('fixer', self.FIXER_API_KEY)
            self.CURRENCYLAYER_API_KEY = keys.get('currencylayer', self.CURRENCYLAYER_API_KEY)
            self.ALPHA_VANTAGE_API_KEY = keys.get('alpha_vantage', self.ALPHA_VANTAGE_API_KEY)
            self.OPENEXCHANGERATES_API_KEY = keys.get('openexchangerates', self.OPENEXCHANGERATES_API_KEY)
            
        if 'intervals' in config_dict:
            intervals = config_dict['intervals']
            self.REAL_TIME_UPDATE_INTERVAL = intervals.get('real_time_update', self.REAL_TIME_UPDATE_INTERVAL)
            self.CACHE_EXPIRY_SECONDS = intervals.get('cache_expiry', self.CACHE_EXPIRY_SECONDS)
            self.HISTORICAL_DATA_CACHE_EXPIRY = intervals.get('historical_cache_expiry', self.HISTORICAL_DATA_CACHE_EXPIRY)
            
        # Update other settings similarly
        for category in ['chart_settings', 'ui_settings', 'network_settings', 'alert_settings', 'export_settings', 'features', 'logging_settings']:
            if category in config_dict:
                setattr(self, category.upper(), {**getattr(self, category.upper()), **config_dict[category]})
                
    def save_to_file(self, filename: str = 'config.json'):
        """Save configuration to file"""
        import json
        try:
            with open(filename, 'w') as f:
                json.dump(self.to_dict(), f, indent=2, default=str)
            return True
        except Exception as e:
            print(f"Error saving configuration: {e}")
            return False
            
    def load_from_file(self, filename: str = 'config.json'):
        """Load configuration from file"""
        import json
        try:
            if os.path.exists(filename):
                with open(filename, 'r') as f:
                    config_dict = json.load(f)
                    self.from_dict(config_dict)
                return True
            return False
        except Exception as e:
            print(f"Error loading configuration: {e}")
            return False
            
    def reset_to_defaults(self):
        """Reset configuration to default values"""
        self.__init__()
        
    def validate_api_keys(self) -> Dict[str, bool]:
        """Validate API keys (basic check for non-empty values)"""
        return {
            'fixer': bool(self.FIXER_API_KEY and self.FIXER_API_KEY != 'your_fixer_api_key_here'),
            'currencylayer': bool(self.CURRENCYLAYER_API_KEY and self.CURRENCYLAYER_API_KEY != 'your_currencylayer_api_key_here'),
            'alpha_vantage': bool(self.ALPHA_VANTAGE_API_KEY and self.ALPHA_VANTAGE_API_KEY != 'your_alpha_vantage_api_key_here'),
            'openexchangerates': bool(self.OPENEXCHANGERATES_API_KEY and self.OPENEXCHANGERATES_API_KEY != 'your_openexchangerates_api_key_here')
        }
        
    def get_active_apis(self) -> list:
        """Get list of APIs with valid keys"""
        valid_keys = self.validate_api_keys()
        active_apis = ['exchangerate_api']  # Always available (no key required)
        
        for api, is_valid in valid_keys.items():
            if is_valid:
                active_apis.append(api)
                
        return active_apis