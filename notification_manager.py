# notification_manager.py
import tkinter as tk
from tkinter import messagebox
import threading
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Callable, Optional
import logging
import json
import os

try:
    import plyer
    PLYER_AVAILABLE = True
except ImportError:
    PLYER_AVAILABLE = False

try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False

from config import Config

class NotificationManager:
    """Manage notifications and alerts for currency changes"""
    
    def __init__(self, config: Config):
        self.config = config
        self.alerts = []
        self.alert_history = []
        self.notification_queue = []
        self.is_running = False
        self.alert_thread = None
        
        # Initialize sound system
        self.sound_initialized = False
        if PYGAME_AVAILABLE and self.config.ALERT_SETTINGS.get('sound_enabled', True):
            try:
                pygame.mixer.init()
                self.sound_initialized = True
            except:
                self.sound_initialized = False
                
        # Alert callbacks
        self.rate_check_callback = None
        self.alert_triggered_callbacks = []
        
        # Alert statistics
        self.alert_stats = {
            'total_alerts': 0,
            'alerts_today': 0,
            'last_alert_time': None,
            'most_active_pair': None
        }
        
        # Load existing alerts
        self.load_alerts()
        
    def add_alert(self, from_currency: str, to_currency: str, threshold: float, 
                  alert_type: str = 'above', description: str = None) -> bool:
        """Add a new price alert"""
        try:
            alert = {
                'id': len(self.alerts) + 1,
                'from_currency': from_currency.upper(),
                'to_currency': to_currency.upper(),
                'threshold': float(threshold),
                'alert_type': alert_type.lower(),  # 'above', 'below', 'change'
                'description': description or f"{from_currency}/{to_currency} {alert_type} {threshold}",
                'created_at': datetime.now(),
                'is_active': True,
                'triggered_count': 0,
                'last_triggered': None
            }
            
            self.alerts.append(alert)
            self.save_alerts()
            
            logging.info(f"Added alert: {alert['description']}")
            return True
            
        except Exception as e:
            logging.error(f"Error adding alert: {e}")
            return False
            
    def remove_alert(self, alert_id: int) -> bool:
        """Remove an alert by ID"""
        try:
            self.alerts = [alert for alert in self.alerts if alert['id'] != alert_id]
            self.save_alerts()
            logging.info(f"Removed alert ID: {alert_id}")
            return True
            
        except Exception as e:
            logging.error(f"Error removing alert: {e}")
            return False
            
    def update_alert(self, alert_id: int, **kwargs) -> bool:
        """Update an existing alert"""
        try:
            for alert in self.alerts:
                if alert['id'] == alert_id:
                    for key, value in kwargs.items():
                        if key in alert:
                            alert[key] = value
                    self.save_alerts()
                    logging.info(f"Updated alert ID: {alert_id}")
                    return True
                    
            return False
            
        except Exception as e:
            logging.error(f"Error updating alert: {e}")
            return False
            
    def get_alerts(self, active_only: bool = True) -> List[Dict[str, Any]]:
        """Get all alerts"""
        if active_only:
            return [alert for alert in self.alerts if alert['is_active']]
        return self.alerts.copy()
        
    def set_rate_check_callback(self, callback: Callable[[str, str], float]):
        """Set callback function to check current exchange rates"""
        self.rate_check_callback = callback
        
    def add_alert_triggered_callback(self, callback: Callable[[Dict[str, Any]], None]):
        """Add callback for when alert is triggered"""
        self.alert_triggered_callbacks.append(callback)
        
    def start_monitoring(self):
        """Start the alert monitoring system"""
        if self.is_running:
            return
            
        self.is_running = True
        self.alert_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self.alert_thread.start()
        logging.info("Alert monitoring started")
        
    def stop_monitoring(self):
        """Stop the alert monitoring system"""
        self.is_running = False
        if self.alert_thread:
            self.alert_thread.join(timeout=5)
        logging.info("Alert monitoring stopped")
        
    def _monitoring_loop(self):
        """Main monitoring loop"""
        while self.is_running:
            try:
                self._check_alerts()
                self._process_notification_queue()
                time.sleep(10)  # Check every 10 seconds
                
            except Exception as e:
                logging.error(f"Error in monitoring loop: {e}")
                time.sleep(30)  # Wait longer on error
                
    def _check_alerts(self):
        """Check all active alerts"""
        if not self.rate_check_callback:
            return
            
        current_time = datetime.now()
        
        for alert in self.get_alerts(active_only=True):
            try:
                # Get current rate
                current_rate = self.rate_check_callback(
                    alert['from_currency'], 
                    alert['to_currency']
                )
                
                if current_rate is None:
                    continue
                    
                # Check if alert condition is met
                should_trigger = False
                
                if alert['alert_type'] == 'above' and current_rate > alert['threshold']:
                    should_trigger = True
                elif alert['alert_type'] == 'below' and current_rate < alert['threshold']:
                    should_trigger = True
                elif alert['alert_type'] == 'change':
                    # For percentage change alerts
                    if alert.get('baseline_rate'):
                        change_percent = abs((current_rate - alert['baseline_rate']) / alert['baseline_rate'] * 100)
                        if change_percent >= alert['threshold']:
                            should_trigger = True
                            
                if should_trigger:
                    # Check if we haven't triggered recently (avoid spam)
                    if (alert['last_triggered'] is None or 
                        current_time - alert['last_triggered'] > timedelta(minutes=15)):
                        
                        self._trigger_alert(alert, current_rate)
                        
            except Exception as e:
                logging.error(f"Error checking alert {alert['id']}: {e}")
                
    def _trigger_alert(self, alert: Dict[str, Any], current_rate: float):
        """Trigger an alert"""
        try:
            alert['last_triggered'] = datetime.now()
            alert['triggered_count'] += 1
            
            # Create notification
            notification = {
                'title': f"Currency Alert: {alert['from_currency']}/{alert['to_currency']}",
                'message': f"Rate {current_rate:.6f} has {alert['alert_type']} threshold {alert['threshold']:.6f}",
                'alert_id': alert['id'],
                'rate': current_rate,
                'timestamp': datetime.now()
            }
            
            # Add to queue for processing
            self.notification_queue.append(notification)
            
            # Update statistics
            self.alert_stats['total_alerts'] += 1
            self.alert_stats['alerts_today'] += 1
            self.alert_stats['last_alert_time'] = datetime.now()
            
            # Save alert history
            history_entry = {
                'alert_id': alert['id'],
                'triggered_at': datetime.now(),
                'rate': current_rate,
                'threshold': alert['threshold'],
                'currency_pair': f"{alert['from_currency']}/{alert['to_currency']}"
            }
            self.alert_history.append(history_entry)
            
            # Call callbacks
            for callback in self.alert_triggered_callbacks:
                try:
                    callback(alert)
                except Exception as e:
                    logging.error(f"Error in alert callback: {e}")
                    
            logging.info(f"Alert triggered: {notification['title']} - {notification['message']}")
            
        except Exception as e:
            logging.error(f"Error triggering alert: {e}")
            
    def _process_notification_queue(self):
        """Process queued notifications"""
        while self.notification_queue:
            try:
                notification = self.notification_queue.pop(0)
                self._send_notification(notification)
                
            except Exception as e:
                logging.error(f"Error processing notification: {e}")
                
    def _send_notification(self, notification: Dict[str, Any]):
        """Send notification using available methods"""
        # Desktop notification
        if (PLYER_AVAILABLE and 
            self.config.ALERT_SETTINGS.get('desktop_notification_enabled', True)):
            try:
                plyer.notification.notify(
                    title=notification['title'],
                    message=notification['message'],
                    timeout=10
                )
            except Exception as e:
                logging.error(f"Error sending desktop notification: {e}")
                
        # Sound alert
        if (self.sound_initialized and 
            self.config.ALERT_SETTINGS.get('sound_enabled', True)):
            try:
                self._play_alert_sound()
            except Exception as e:
                logging.error(f"Error playing alert sound: {e}")
                
        # Popup notification (if GUI is available)
        try:
            self._show_popup_notification(notification)
        except Exception as e:
            logging.error(f"Error showing popup notification: {e}")
            
    def _play_alert_sound(self):
        """Play alert sound"""
        if not self.sound_initialized:
            return
            
        try:
            # Create a simple beep sound if no sound file exists
            sound_file = "alert.wav"
            if not os.path.exists(sound_file):
                # Generate a simple beep
                self._generate_beep_sound(sound_file)
                
            pygame.mixer.music.load(sound_file)
            pygame.mixer.music.play()
            
        except Exception as e:
            logging.error(f"Error playing sound: {e}")
            
    def _generate_beep_sound(self, filename: str):
        """Generate a simple beep sound file"""
        try:
            import wave
            import struct
            import math
            
            # Generate 1 second of beep at 1000 Hz
            sample_rate = 44100
            duration = 1.0
            frequency = 1000
            
            frames = int(duration * sample_rate)
            wav_file = wave.open(filename, 'w')
            wav_file.setnchannels(1)  # mono
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            
            for i in range(frames):
                value = int(32767 * math.sin(2 * math.pi * frequency * i / sample_rate))
                wav_file.writeframes(struct.pack('<h', value))
                
            wav_file.close()
            
        except Exception as e:
            logging.error(f"Error generating beep sound: {e}")
            
    def _show_popup_notification(self, notification: Dict[str, Any]):
        """Show popup notification dialog"""
        try:
            # This will be called from the main thread
            def show_popup():
                messagebox.showinfo(
                    notification['title'],
                    notification['message']
                )
                
            # Schedule for main thread execution
            # This assumes the main application has a method to schedule UI updates
            # In a real implementation, you'd use the main window's after() method
            
        except Exception as e:
            logging.error(f"Error showing popup: {e}")
            
    def create_price_change_alert(self, from_currency: str, to_currency: str, 
                                 percentage_threshold: float, baseline_rate: float = None) -> bool:
        """Create an alert for percentage price changes"""
        try:
            alert = {
                'id': len(self.alerts) + 1,
                'from_currency': from_currency.upper(),
                'to_currency': to_currency.upper(),
                'threshold': float(percentage_threshold),
                'alert_type': 'change',
                'baseline_rate': baseline_rate,
                'description': f"{from_currency}/{to_currency} {percentage_threshold}% change",
                'created_at': datetime.now(),
                'is_active': True,
                'triggered_count': 0,
                'last_triggered': None
            }
            
            # Set baseline rate if not provided
            if baseline_rate is None and self.rate_check_callback:
                alert['baseline_rate'] = self.rate_check_callback(from_currency, to_currency)
                
            self.alerts.append(alert)
            self.save_alerts()
            
            return True
            
        except Exception as e:
            logging.error(f"Error creating price change alert: {e}")
            return False
            
    def get_alert_statistics(self) -> Dict[str, Any]:
        """Get alert statistics"""
        stats = self.alert_stats.copy()
        
        # Calculate additional statistics
        if self.alert_history:
            # Most active currency pair
            pair_counts = {}
            for entry in self.alert_history:
                pair = entry['currency_pair']
                pair_counts[pair] = pair_counts.get(pair, 0) + 1
                
            if pair_counts:
                stats['most_active_pair'] = max(pair_counts, key=pair_counts.get)
                
            # Recent activity
            today = datetime.now().date()
            stats['alerts_today'] = sum(1 for entry in self.alert_history 
                                      if entry['triggered_at'].date() == today)
                                      
        return stats
        
    def export_alert_history(self, filename: str) -> bool:
        """Export alert history to file"""
        try:
            import csv
            
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['alert_id', 'currency_pair', 'triggered_at', 'rate', 'threshold']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for entry in self.alert_history:
                    writer.writerow({
                        'alert_id': entry['alert_id'],
                        'currency_pair': entry['currency_pair'],
                        'triggered_at': entry['triggered_at'].strftime('%Y-%m-%d %H:%M:%S'),
                        'rate': entry['rate'],
                        'threshold': entry['threshold']
                    })
                    
            return True
            
        except Exception as e:
            logging.error(f"Error exporting alert history: {e}")
            return False
            
    def save_alerts(self):
        """Save alerts to file"""
        try:
            alerts_data = {
                'alerts': self.alerts,
                'alert_history': self.alert_history[-1000:],  # Keep last 1000 entries
                'alert_stats': self.alert_stats
            }
            
            with open('alerts.json', 'w') as f:
                json.dump(alerts_data, f, indent=2, default=str)
                
        except Exception as e:
            logging.error(f"Error saving alerts: {e}")
            
    def load_alerts(self):
        """Load alerts from file"""
        try:
            if os.path.exists('alerts.json'):
                with open('alerts.json', 'r') as f:
                    data = json.load(f)
                    
                self.alerts = data.get('alerts', [])
                self.alert_history = data.get('alert_history', [])
                self.alert_stats = data.get('alert_stats', self.alert_stats)
                
                # Convert string dates back to datetime objects
                for alert in self.alerts:
                    if isinstance(alert.get('created_at'), str):
                        alert['created_at'] = datetime.fromisoformat(alert['created_at'])
                    if isinstance(alert.get('last_triggered'), str):
                        alert['last_triggered'] = datetime.fromisoformat(alert['last_triggered'])
                        
                for entry in self.alert_history:
                    if isinstance(entry.get('triggered_at'), str):
                        entry['triggered_at'] = datetime.fromisoformat(entry['triggered_at'])
                        
        except Exception as e:
            logging.error(f"Error loading alerts: {e}")
            
    def cleanup_old_history(self, days_to_keep: int = 30):
        """Clean up old alert history"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            self.alert_history = [
                entry for entry in self.alert_history 
                if entry['triggered_at'] > cutoff_date
            ]
            self.save_alerts()
            
        except Exception as e:
            logging.error(f"Error cleaning up alert history: {e}")
            
    def test_notification_system(self) -> Dict[str, bool]:
        """Test all notification methods"""
        results = {}
        
        test_notification = {
            'title': 'Test Notification',
            'message': 'This is a test notification from Currency Converter',
            'timestamp': datetime.now()
        }
        
        # Test desktop notification
        try:
            if PLYER_AVAILABLE:
                plyer.notification.notify(
                    title=test_notification['title'],
                    message=test_notification['message'],
                    timeout=5
                )
                results['desktop_notification'] = True
            else:
                results['desktop_notification'] = False
        except Exception as e:
            results['desktop_notification'] = False
            logging.error(f"Desktop notification test failed: {e}")
            
        # Test sound
        try:
            if self.sound_initialized:
                self._play_alert_sound()
                results['sound'] = True
            else:
                results['sound'] = False
        except Exception as e:
            results['sound'] = False
            logging.error(f"Sound test failed: {e}")
            
        return results