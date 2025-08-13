# main.py (Fixed version)
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.animation import FuncAnimation
import numpy as np

from api_manager import APIManager
from data_storage import DataStorage
from chart_generator import ChartGenerator
from config import Config

class CurrencyConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Currency Converter")
        self.root.geometry("1400x900")
        self.root.configure(bg='#f0f0f0')
        
        self.api_manager = APIManager()
        self.data_storage = DataStorage()
        self.chart_generator = ChartGenerator()
        self.config = Config()
        
        self.supported_currencies = []
        self.historical_data = {}
        self.real_time_data = {}
        
        self.setup_ui()
        self.load_currencies()
        self.start_real_time_updates()
        
    def setup_ui(self):
        """Create the user interface"""
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # Title
        title_label = ttk.Label(main_frame, text="Professional Currency Converter", 
                               font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # Converter section
        self.setup_converter_section(main_frame)
        
        # Chart section
        self.setup_chart_section(main_frame)
        
        # Status bar
        self.setup_status_bar(main_frame)
        
    def setup_converter_section(self, parent):
        """Setup currency converter interface"""
        converter_frame = ttk.LabelFrame(parent, text="Currency Conversion", padding="10")
        converter_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # Amount input
        ttk.Label(converter_frame, text="Amount:").grid(row=0, column=0, sticky=tk.W)
        self.amount_var = tk.StringVar(value="1.0")
        amount_entry = ttk.Entry(converter_frame, textvariable=self.amount_var, width=15)
        amount_entry.grid(row=0, column=1, padx=(5, 20))
        
        # From currency
        ttk.Label(converter_frame, text="From:").grid(row=0, column=2, sticky=tk.W)
        self.from_currency = tk.StringVar()
        from_combo = ttk.Combobox(converter_frame, textvariable=self.from_currency, 
                                 width=15, state="readonly")
        from_combo.grid(row=0, column=3, padx=(5, 20))
        self.from_combo = from_combo
        
        # To currency
        ttk.Label(converter_frame, text="To:").grid(row=0, column=4, sticky=tk.W)
        self.to_currency = tk.StringVar()
        to_combo = ttk.Combobox(converter_frame, textvariable=self.to_currency, 
                               width=15, state="readonly")
        to_combo.grid(row=0, column=5, padx=(5, 20))
        self.to_combo = to_combo
        
        # Convert button
        convert_btn = ttk.Button(converter_frame, text="Convert", command=self.convert_currency)
        convert_btn.grid(row=0, column=6, padx=(10, 0))
        
        # Result display
        result_frame = ttk.Frame(converter_frame)
        result_frame.grid(row=1, column=0, columnspan=7, pady=(10, 0), sticky=(tk.W, tk.E))
        
        self.result_var = tk.StringVar()
        result_label = ttk.Label(result_frame, textvariable=self.result_var, 
                               font=('Arial', 12, 'bold'), foreground='#2e7d32')
        result_label.pack(pady=10)
        
        # Exchange rate info
        self.rate_info_var = tk.StringVar()
        rate_info_label = ttk.Label(result_frame, textvariable=self.rate_info_var)
        rate_info_label.pack()
        
    def setup_chart_section(self, parent):
        """Setup chart display area"""
        chart_frame = ttk.LabelFrame(parent, text="Real-Time Exchange Rate Charts", padding="10")
        chart_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S))
        chart_frame.columnconfigure(0, weight=1)
        chart_frame.rowconfigure(1, weight=1)
        
        # Chart controls
        controls_frame = ttk.Frame(chart_frame)
        controls_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(controls_frame, text="Chart Currency Pair:").pack(side=tk.LEFT)
        
        self.chart_from = tk.StringVar()
        chart_from_combo = ttk.Combobox(controls_frame, textvariable=self.chart_from,
                                       width=10, state="readonly")
        chart_from_combo.pack(side=tk.LEFT, padx=(5, 5))
        self.chart_from_combo = chart_from_combo
        
        ttk.Label(controls_frame, text="to").pack(side=tk.LEFT, padx=(0, 5))
        
        self.chart_to = tk.StringVar()
        chart_to_combo = ttk.Combobox(controls_frame, textvariable=self.chart_to,
                                     width=10, state="readonly")
        chart_to_combo.pack(side=tk.LEFT, padx=(0, 10))
        self.chart_to_combo = chart_to_combo
        
        # Chart type selection
        self.chart_type = tk.StringVar(value="Line Chart")
        chart_types = ["Line Chart", "Candlestick Chart", "Volume Chart", "Comparison Chart"]
        chart_type_combo = ttk.Combobox(controls_frame, textvariable=self.chart_type,
                                       values=chart_types, width=15, state="readonly")
        chart_type_combo.pack(side=tk.LEFT, padx=(0, 10))
        
        # Time period selection
        self.time_period = tk.StringVar(value="1 Hour")
        time_periods = ["15 Minutes", "1 Hour", "4 Hours", "1 Day", "1 Week"]
        period_combo = ttk.Combobox(controls_frame, textvariable=self.time_period,
                                   values=time_periods, width=12, state="readonly")
        period_combo.pack(side=tk.LEFT, padx=(0, 10))
        
        # Update chart button
        update_btn = ttk.Button(controls_frame, text="Update Chart", command=self.update_chart)
        update_btn.pack(side=tk.LEFT, padx=(10, 0))
        
        # Auto-refresh toggle
        self.auto_refresh = tk.BooleanVar(value=True)
        auto_refresh_cb = ttk.Checkbutton(controls_frame, text="Auto-refresh", 
                                         variable=self.auto_refresh)
        auto_refresh_cb.pack(side=tk.LEFT, padx=(10, 0))
        
        # Chart canvas
        self.setup_chart_canvas(chart_frame)
        
    def setup_chart_canvas(self, parent):
        """Setup matplotlib chart canvas"""
        self.fig, self.ax = plt.subplots(figsize=(12, 6))
        self.fig.patch.set_facecolor('#f0f0f0')
        
        self.canvas = FigureCanvasTkAgg(self.fig, parent)
        self.canvas.get_tk_widget().grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Initialize chart
        self.ax.set_title("Select currency pair to view chart")
        self.ax.set_xlabel("Time")
        self.ax.set_ylabel("Exchange Rate")
        self.canvas.draw()
        
    def setup_status_bar(self, parent):
        """Setup status bar"""
        status_frame = ttk.Frame(parent)
        status_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(10, 0))
        
        self.status_var = tk.StringVar(value="Ready")
        status_label = ttk.Label(status_frame, textvariable=self.status_var)
        status_label.pack(side=tk.LEFT)
        
        # Last update time
        self.last_update_var = tk.StringVar()
        update_label = ttk.Label(status_frame, textvariable=self.last_update_var)
        update_label.pack(side=tk.RIGHT)
        
    def load_currencies(self):
        """Load available currencies from API"""
        def load_async():
            try:
                self.status_var.set("Loading currencies...")
                currencies = self.api_manager.get_supported_currencies()
                self.supported_currencies = currencies
                
                # Update UI on main thread
                self.root.after(0, self.update_currency_lists)
                
            except Exception as e:
                error_msg = f"Failed to load currencies: {str(e)}"
                self.root.after(0, lambda: messagebox.showerror("Error", error_msg))
                
        threading.Thread(target=load_async, daemon=True).start()
        
    def update_currency_lists(self):
        """Update currency combo boxes"""
        currency_codes = list(self.supported_currencies.keys())
        
        self.from_combo['values'] = currency_codes
        self.to_combo['values'] = currency_codes
        self.chart_from_combo['values'] = currency_codes
        self.chart_to_combo['values'] = currency_codes
        
        # Set default values
        if 'USD' in currency_codes:
            self.from_currency.set('USD')
            self.chart_from.set('USD')
        if 'EUR' in currency_codes:
            self.to_currency.set('EUR')
            self.chart_to.set('EUR')
            
        self.status_var.set(f"Loaded {len(currency_codes)} currencies")
        
    def convert_currency(self):
        """Perform currency conversion"""
        try:
            amount = float(self.amount_var.get())
            from_curr = self.from_currency.get()
            to_curr = self.to_currency.get()
            
            if not from_curr or not to_curr:
                messagebox.showwarning("Warning", "Please select currencies")
                return
                
            self.status_var.set("Converting...")
            
            def convert_async():
                try:
                    rate_data = self.api_manager.get_exchange_rate(from_curr, to_curr)
                    rate = rate_data['rate']
                    result = amount * rate
                    
                    # Update UI on main thread
                    self.root.after(0, lambda: self.display_conversion_result(
                        amount, from_curr, to_curr, result, rate, rate_data.get('timestamp')
                    ))
                    
                except Exception as e:
                    error_msg = f"Conversion failed: {str(e)}"
                    self.root.after(0, lambda: messagebox.showerror("Error", error_msg))
                    self.root.after(0, lambda: self.status_var.set("Conversion failed"))
                    
            threading.Thread(target=convert_async, daemon=True).start()
            
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid amount")
            
    def display_conversion_result(self, amount, from_curr, to_curr, result, rate, timestamp):
        """Display conversion result"""
        self.result_var.set(f"{amount:,.2f} {from_curr} = {result:,.2f} {to_curr}")
        
        rate_info = f"Exchange Rate: 1 {from_curr} = {rate:.6f} {to_curr}"
        if timestamp:
            rate_info += f"\nLast Updated: {timestamp}"
        self.rate_info_var.set(rate_info)
        
        self.status_var.set("Conversion completed")
        
    def update_chart(self):
        """Update the exchange rate chart"""
        from_curr = self.chart_from.get()
        to_curr = self.chart_to.get()
        
        if not from_curr or not to_curr:
            messagebox.showwarning("Warning", "Please select currency pair for chart")
            return
            
        def update_async():
            error_msg = None
            try:
                self.status_var.set("Updating chart...")
                
                # Get historical data
                period_hours = self.get_period_hours()
                historical_data = self.api_manager.get_historical_rates(
                    from_curr, to_curr, hours=period_hours
                )
                
                # Store data
                pair_key = f"{from_curr}_{to_curr}"
                self.historical_data[pair_key] = historical_data
                
                # Update chart on main thread
                self.root.after(0, lambda: self.render_chart(from_curr, to_curr, historical_data))
                
            except Exception as e:
                error_msg = f"Chart update failed: {str(e)}"
                self.root.after(0, lambda msg=error_msg: messagebox.showerror("Error", msg))
                self.root.after(0, lambda: self.status_var.set("Chart update failed"))
                
        threading.Thread(target=update_async, daemon=True).start()
        
    def get_period_hours(self):
        """Convert time period to hours"""
        period_map = {
            "15 Minutes": 0.25,
            "1 Hour": 1,
            "4 Hours": 4,
            "1 Day": 24,
            "1 Week": 168
        }
        return period_map.get(self.time_period.get(), 1)
        
    def render_chart(self, from_curr, to_curr, data):
        """Render the exchange rate chart"""
        try:
            self.ax.clear()
            
            chart_type = self.chart_type.get()
            
            if chart_type == "Line Chart":
                self.chart_generator.create_line_chart(self.ax, data, from_curr, to_curr)
            elif chart_type == "Candlestick Chart":
                self.chart_generator.create_candlestick_chart(self.ax, data, from_curr, to_curr)
            elif chart_type == "Volume Chart":
                self.chart_generator.create_volume_chart(self.ax, data, from_curr, to_curr)
            elif chart_type == "Comparison Chart":
                self.chart_generator.create_comparison_chart(self.ax, data, from_curr, to_curr)
                
            self.canvas.draw()
            self.status_var.set("Chart updated")
            self.last_update_var.set(f"Last Update: {datetime.now().strftime('%H:%M:%S')}")
            
        except Exception as e:
            print(f"Error rendering chart: {e}")
            self.ax.clear()
            self.ax.text(0.5, 0.5, f'Chart error: {str(e)}', ha='center', va='center', transform=self.ax.transAxes)
            self.canvas.draw()
            self.status_var.set("Chart rendering failed")
        
    def start_real_time_updates(self):
        """Start real-time data updates"""
        def update_loop():
            while True:
                try:
                    if self.auto_refresh.get():
                        # Update current chart if currencies are selected
                        from_curr = self.chart_from.get()
                        to_curr = self.chart_to.get()
                        
                        if from_curr and to_curr:
                            self.root.after(0, self.update_chart)
                            
                except Exception as e:
                    print(f"Real-time update error: {e}")
                    
                # Wait for next update (configurable interval)
                time.sleep(self.config.REAL_TIME_UPDATE_INTERVAL)
                
        threading.Thread(target=update_loop, daemon=True).start()
        
    def run(self):
        """Start the application"""
        try:
            self.root.mainloop()
        except Exception as e:
            print(f"Application error: {e}")

def main():
    try:
        root = tk.Tk()
        app = CurrencyConverterApp(root)
        app.run()
    except Exception as e:
        print(f"Failed to start application: {e}")
        messagebox.showerror("Fatal Error", f"Failed to start application: {e}")

if __name__ == "__main__":
    main()