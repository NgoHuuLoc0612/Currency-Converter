# chart_generator.py
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any
import pandas as pd

class ChartGenerator:
    """Generate various types of currency exchange rate charts"""
    
    def __init__(self):
        # Configure matplotlib style
        plt.style.use('default')
        self.colors = {
            'primary': '#2196F3',
            'secondary': '#FF9800',
            'success': '#4CAF50',
            'danger': '#F44336',
            'warning': '#FFC107',
            'info': '#17A2B8',
            'light': '#F8F9FA',
            'dark': '#343A40'
        }
        
    def create_line_chart(self, ax, data: List[Dict[str, Any]], from_curr: str, to_curr: str):
        """Create a professional line chart for exchange rates"""
        if not data:
            ax.text(0.5, 0.5, 'No data available', ha='center', va='center', transform=ax.transAxes)
            return
            
        # Extract timestamps and rates
        timestamps = [point['timestamp'] for point in data]
        rates = [point['rate'] for point in data]
        
        # Create the main line
        ax.plot(timestamps, rates, color=self.colors['primary'], linewidth=2, label=f'{from_curr}/{to_curr}')
        
        # Add trend indicators
        if len(rates) >= 2:
            trend_color = self.colors['success'] if rates[-1] > rates[0] else self.colors['danger']
            ax.plot(timestamps, rates, color=trend_color, alpha=0.3, linewidth=4)
            
        # Add moving average if we have enough data points
        if len(rates) >= 10:
            window_size = min(10, len(rates) // 4)
            moving_avg = self._calculate_moving_average(rates, window_size)
            ma_timestamps = timestamps[window_size-1:]
            ax.plot(ma_timestamps, moving_avg, '--', color=self.colors['secondary'], 
                   linewidth=1.5, label=f'MA({window_size})', alpha=0.8)
            
        # Fill area under the curve
        ax.fill_between(timestamps, rates, alpha=0.1, color=self.colors['primary'])
        
        # Styling
        self._style_chart(ax, f'{from_curr}/{to_curr} Exchange Rate', 'Time', 'Exchange Rate')
        
        # Add value annotations at key points
        self._add_value_annotations(ax, timestamps, rates)
        
        # Format x-axis for time
        self._format_time_axis(ax, timestamps)
        
    def create_candlestick_chart(self, ax, data: List[Dict[str, Any]], from_curr: str, to_curr: str):
        """Create a candlestick chart for OHLC data"""
        if not data:
            ax.text(0.5, 0.5, 'No OHLC data available', ha='center', va='center', transform=ax.transAxes)
            return
            
        # Extract OHLC data
        timestamps = [point['timestamp'] for point in data]
        opens = [point.get('open', point['rate']) for point in data]
        highs = [point.get('high', point['rate']) for point in data]
        lows = [point.get('low', point['rate']) for point in data]
        closes = [point.get('close', point['rate']) for point in data]
        
        # Create candlestick chart
        for i, (timestamp, open_price, high, low, close) in enumerate(zip(timestamps, opens, highs, lows, closes)):
            # Determine color (green for up, red for down)
            color = self.colors['success'] if close > open_price else self.colors['danger']
            
            # Draw the high-low line
            ax.plot([timestamp, timestamp], [low, high], color='black', linewidth=1)
            
            # Draw the body rectangle
            body_height = abs(close - open_price)
            body_bottom = min(open_price, close)
            
            # Calculate width based on time interval
            if i < len(timestamps) - 1:
                width = (timestamps[i+1] - timestamp).total_seconds() * 0.6 / 86400  # 60% of interval
            else:
                width = 0.8 / 24 if len(timestamps) > 1 else 0.1  # Default width
                
            rect = Rectangle((timestamp - timedelta(seconds=width*86400/2), body_bottom),
                           timedelta(seconds=width*86400), body_height,
                           facecolor=color, edgecolor='black', alpha=0.8)
            ax.add_patch(rect)
            
        # Add volume indicators if available
        if any('volume' in point for point in data):
            self._add_volume_subplot(ax, data, timestamps)
            
        # Styling
        self._style_chart(ax, f'{from_curr}/{to_curr} Candlestick Chart', 'Time', 'Price')
        self._format_time_axis(ax, timestamps)
        
    def create_volume_chart(self, ax, data: List[Dict[str, Any]], from_curr: str, to_curr: str):
        """Create a volume-weighted price chart"""
        if not data:
            ax.text(0.5, 0.5, 'No volume data available', ha='center', va='center', transform=ax.transAxes)
            return
            
        timestamps = [point['timestamp'] for point in data]
        rates = [point['rate'] for point in data]
        
        # Generate synthetic volume data if not available
        volumes = []
        for i, point in enumerate(data):
            if 'volume' in point:
                volumes.append(point['volume'])
            else:
                # Simulate volume based on price volatility
                if i > 0:
                    price_change = abs(rates[i] - rates[i-1]) / rates[i-1]
                    base_volume = 1000000
                    volume = base_volume * (1 + price_change * 10)
                else:
                    volume = 1000000
                volumes.append(volume)
                
        # Create dual-axis chart
        ax2 = ax.twinx()
        
        # Plot price line
        ax.plot(timestamps, rates, color=self.colors['primary'], linewidth=2, label='Price')
        
        # Plot volume bars
        bar_width = 0.8
        if len(timestamps) > 1:
            avg_interval = sum((timestamps[i+1] - timestamps[i]).total_seconds() 
                             for i in range(len(timestamps)-1)) / (len(timestamps)-1)
            bar_width = avg_interval * 0.6 / 86400
            
        ax2.bar(timestamps, volumes, width=bar_width, alpha=0.3, color=self.colors['secondary'], label='Volume')
        
        # Styling
        ax.set_title(f'{from_curr}/{to_curr} Price & Volume')
        ax.set_xlabel('Time')
        ax.set_ylabel('Exchange Rate', color=self.colors['primary'])
        ax2.set_ylabel('Volume', color=self.colors['secondary'])
        
        ax.tick_params(axis='y', labelcolor=self.colors['primary'])
        ax2.tick_params(axis='y', labelcolor=self.colors['secondary'])
        
        # Combine legends
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc='upper left')
        
        self._format_time_axis(ax, timestamps)
        ax.grid(True, alpha=0.3)
        
    def create_comparison_chart(self, ax, data: List[Dict[str, Any]], from_curr: str, to_curr: str):
        """Create a multi-timeframe comparison chart"""
        if not data:
            ax.text(0.5, 0.5, 'No data available', ha='center', va='center', transform=ax.transAxes)
            return
            
        timestamps = [point['timestamp'] for point in data]
        rates = [point['rate'] for point in data]
        
        # Normalize data to percentage change from first value
        if rates:
            base_rate = rates[0]
            normalized_rates = [(rate - base_rate) / base_rate * 100 for rate in rates]
            
            # Plot main line
            ax.plot(timestamps, normalized_rates, color=self.colors['primary'], 
                   linewidth=2, label=f'{from_curr}/{to_curr}')
            
            # Add different moving averages for comparison
            if len(rates) >= 5:
                ma5 = self._calculate_moving_average(normalized_rates, 5)
                ax.plot(timestamps[4:], ma5, '--', color=self.colors['success'], 
                       linewidth=1.5, label='MA(5)', alpha=0.8)
                       
            if len(rates) >= 20:
                ma20 = self._calculate_moving_average(normalized_rates, 20)
                ax.plot(timestamps[19:], ma20, '--', color=self.colors['danger'], 
                       linewidth=1.5, label='MA(20)', alpha=0.8)
                       
            # Add horizontal reference lines
            ax.axhline(y=0, color='black', linestyle='-', alpha=0.3)
            ax.axhline(y=1, color=self.colors['success'], linestyle=':', alpha=0.5, label='+1%')
            ax.axhline(y=-1, color=self.colors['danger'], linestyle=':', alpha=0.5, label='-1%')
            
            # Fill positive and negative areas
            ax.fill_between(timestamps, normalized_rates, 0, 
                          where=[rate >= 0 for rate in normalized_rates],
                          alpha=0.1, color=self.colors['success'], interpolate=True)
            ax.fill_between(timestamps, normalized_rates, 0, 
                          where=[rate < 0 for rate in normalized_rates],
                          alpha=0.1, color=self.colors['danger'], interpolate=True)
                          
        # Styling
        self._style_chart(ax, f'{from_curr}/{to_curr} Percentage Change', 'Time', 'Change (%)')
        self._format_time_axis(ax, timestamps)
        
        # Add statistics box
        if rates:
            self._add_statistics_box(ax, normalized_rates)
            
    def create_correlation_chart(self, ax, data_pairs: List[tuple], currency_pairs: List[str]):
        """Create correlation matrix chart for multiple currency pairs"""
        if not data_pairs or len(data_pairs) < 2:
            ax.text(0.5, 0.5, 'Need at least 2 currency pairs', ha='center', va='center', transform=ax.transAxes)
            return
            
        # Calculate correlation matrix
        correlation_matrix = np.corrcoef([data[1] for data in data_pairs])
        
        # Create heatmap
        im = ax.imshow(correlation_matrix, cmap='RdYlBu', aspect='auto', vmin=-1, vmax=1)
        
        # Set ticks and labels
        ax.set_xticks(range(len(currency_pairs)))
        ax.set_yticks(range(len(currency_pairs)))
        ax.set_xticklabels(currency_pairs, rotation=45, ha='right')
        ax.set_yticklabels(currency_pairs)
        
        # Add correlation values as text
        for i in range(len(currency_pairs)):
            for j in range(len(currency_pairs)):
                text = ax.text(j, i, f'{correlation_matrix[i, j]:.2f}',
                             ha='center', va='center', color='black' if abs(correlation_matrix[i, j]) < 0.5 else 'white')
                             
        ax.set_title('Currency Pair Correlations')
        
        # Add colorbar
        plt.colorbar(im, ax=ax, shrink=0.8)
        
    def _calculate_moving_average(self, data: List[float], window: int) -> List[float]:
        """Calculate moving average"""
        if len(data) < window:
            return data
            
        moving_avg = []
        for i in range(window - 1, len(data)):
            avg = sum(data[i - window + 1:i + 1]) / window
            moving_avg.append(avg)
            
        return moving_avg
        
    def _style_chart(self, ax, title: str, xlabel: str, ylabel: str):
        """Apply consistent styling to charts"""
        ax.set_title(title, fontsize=14, fontweight='bold', pad=20)
        ax.set_xlabel(xlabel, fontsize=12)
        ax.set_ylabel(ylabel, fontsize=12)
        
        # Grid
        ax.grid(True, alpha=0.3, linestyle='--')
        
        # Spines
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_color('#CCCCCC')
        ax.spines['bottom'].set_color('#CCCCCC')
        
        # Legend
        if ax.get_legend_handles_labels()[0]:
            ax.legend(loc='upper left', frameon=True, fancybox=True, shadow=True)
            
    def _format_time_axis(self, ax, timestamps: List[datetime]):
        """Format time axis based on data range"""
        if not timestamps:
            return
            
        time_range = timestamps[-1] - timestamps[0]
        
        if time_range <= timedelta(hours=1):
            # Less than 1 hour: show minutes
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            ax.xaxis.set_major_locator(mdates.MinuteLocator(interval=10))
        elif time_range <= timedelta(hours=24):
            # Less than 1 day: show hours
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            ax.xaxis.set_major_locator(mdates.HourLocator(interval=2))
        elif time_range <= timedelta(days=7):
            # Less than 1 week: show days
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
            ax.xaxis.set_major_locator(mdates.DayLocator())
        else:
            # More than 1 week: show weeks
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
            ax.xaxis.set_major_locator(mdates.WeekdayLocator())
            
        # Rotate labels for better readability
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
    def _add_value_annotations(self, ax, timestamps: List[datetime], rates: List[float]):
        """Add value annotations at key points"""
        if len(rates) < 2:
            return
            
        # Annotate min and max values
        min_idx = rates.index(min(rates))
        max_idx = rates.index(max(rates))
        
        # Min value annotation
        ax.annotate(f'Min: {rates[min_idx]:.6f}',
                   xy=(timestamps[min_idx], rates[min_idx]),
                   xytext=(10, 10), textcoords='offset points',
                   bbox=dict(boxstyle='round,pad=0.5', fc=self.colors['danger'], alpha=0.7),
                   arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'))
                   
        # Max value annotation
        ax.annotate(f'Max: {rates[max_idx]:.6f}',
                   xy=(timestamps[max_idx], rates[max_idx]),
                   xytext=(10, -20), textcoords='offset points',
                   bbox=dict(boxstyle='round,pad=0.5', fc=self.colors['success'], alpha=0.7),
                   arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'))
                   
        # Current value annotation
        current_rate = rates[-1]
        ax.annotate(f'Current: {current_rate:.6f}',
                   xy=(timestamps[-1], current_rate),
                   xytext=(10, 0), textcoords='offset points',
                   bbox=dict(boxstyle='round,pad=0.5', fc=self.colors['primary'], alpha=0.7),
                   arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0'))
                   
    def _add_statistics_box(self, ax, data: List[float]):
        """Add statistics information box to chart"""
        if not data:
            return
            
        # Calculate statistics
        mean_val = np.mean(data)
        std_val = np.std(data)
        min_val = min(data)
        max_val = max(data)
        
        # Create text box
        stats_text = f'Mean: {mean_val:.3f}%\nStd: {std_val:.3f}%\nRange: {min_val:.3f}% to {max_val:.3f}%'
        
        # Position box in upper right
        ax.text(0.02, 0.98, stats_text,
               transform=ax.transAxes, fontsize=9,
               verticalalignment='top',
               bbox=dict(boxstyle='round,pad=0.5', facecolor='white', alpha=0.8))
               
    def _add_volume_subplot(self, main_ax, data: List[Dict[str, Any]], timestamps: List[datetime]):
        """Add volume subplot below main chart"""
        # This would typically create a secondary axis or subplot
        # For now, we'll add volume as bars with transparency
        volumes = [point.get('volume', 0) for point in data]
        
        if any(vol > 0 for vol in volumes):
            # Normalize volumes to fit in chart
            max_vol = max(volumes) if volumes else 1
            normalized_vols = [vol / max_vol * 0.1 for vol in volumes]  # Scale to 10% of chart height
            
            main_ax.bar(timestamps, normalized_vols, alpha=0.2, color=self.colors['info'], 
                       label='Volume (scaled)')
                       
    def export_chart(self, fig, filename: str, format: str = 'png', dpi: int = 300):
        """Export chart to file"""
        try:
            fig.savefig(filename, format=format, dpi=dpi, bbox_inches='tight', 
                       facecolor='white', edgecolor='none')
            return True
        except Exception as e:
            print(f"Error exporting chart: {e}")
            return False