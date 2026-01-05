// frontend/js/backtesting.js
console.log("backtesting.js loaded");

// Helper function to get CSS variable values
function getCssVariable(varName) {
    return getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
}

// const BACKEND_API_BASE_URL = 'http://127.0.0.1:8000'; // Ensure this is correct - This will now be set globally via HTML script tag

// Constants for backtest result polling
const BACKTEST_POLL_INTERVAL_MS = 5000; // Interval in milliseconds for polling backtest results
const BACKTEST_MAX_POLL_ATTEMPTS = 360;  // Maximum number of polling attempts (e.g., 360 * 5s = 30 minutes)

document.addEventListener('DOMContentLoaded', () => {
    const authToken = localStorage.getItem('authToken');
    const userId = localStorage.getItem('userId');

    if (!authToken || !userId) {
        console.warn("User not authenticated. Redirecting to login.");
        window.location.href = 'login.html';
        return;
    }

    const backtestSetupForm = document.getElementById('backtestSetupForm');
    const strategySelect = document.getElementById('strategySelect'); // Changed from backtestStrategySelect
    const paramsContainer = document.getElementById('strategyParameters'); // Changed from backtestStrategyParamsContainer
    const resultsSection = document.getElementById('resultsContent'); // Changed from backtestResultsSection
    const resultsLoading = document.getElementById('loadingState'); // Changed from resultsLoading
    const resultsContent = document.getElementById('successState'); // Changed from resultsContent
    const metricsSummaryContainer = document.getElementById('performanceMetrics'); // Changed from metricsSummaryContainer
    const priceChartContainer = document.getElementById('tradingview_chart'); // Changed from priceChartContainer
    const equityChartContainer = document.getElementById('equityChartContainer'); // This element doesn't exist in backtesting.html
    const tradesLogTableBody = document.getElementById('tradesTableBody'); // Changed from tradesLogTableBody

    let priceChart = null;
    let equityChart = null; // Still need to handle this if equity chart is added later
    let candlestickSeries = null;
    let equitySeries = null;

    // Function to define common chart options
    const commonChartOptions = (isDarkMode) => ({
        width: priceChartContainer.clientWidth, // This will be specific to each chart container
        height: 400,
        layout: {
            textColor: isDarkMode ? getCssVariable('--dm-text-color') : getCssVariable('--text-color'),
            background: { 
                type: 'solid', 
                color: isDarkMode ? getCssVariable('--dm-surface-color') : getCssVariable('--card-background')
            },
            fontSize: 12,
        },
        grid: {
            vertLines: {
                color: isDarkMode ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
            },
            horzLines: {
                color: isDarkMode ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)',
            }
        },
        crosshair: {
            mode: LightweightCharts.CrosshairMode.Normal,
            vertLine: {
                color: isDarkMode ? getCssVariable('--dm-text-color-muted') : getCssVariable('--dark-gray'),
                style: LightweightCharts.LineStyle.Dashed,
            },
            horzLine: {
                color: isDarkMode ? getCssVariable('--dm-text-color-muted') : getCssVariable('--dark-gray'),
                style: LightweightCharts.LineStyle.Dashed,
            }
        },
        timeScale: {
            borderColor: isDarkMode ? getCssVariable('--dm-border-color') : getCssVariable('--border-color'),
        },
        rightPriceScale: {
            borderColor: isDarkMode ? getCssVariable('--dm-border-color') : getCssVariable('--border-color'),
        }
    });


    class ProfessionalBacktestingInterface {
        constructor() {
            this.chart = null;
            this.strategies = {};
            this.marketData = {};
            this.currentResults = null;
            this.dailyBacktestCalls = 0;
            this.dailyBacktestLimit = 0;
            
            this.init();
        }

        async init() {
            await this.loadStrategies();
            await this.loadMarketData();
            await this.fetchUserBacktestLimits(); // Fetch backtest limits on init
            this.setupEventListeners();
            this.setDefaultDates();
        }

        async fetchUserBacktestLimits() {
            try {
                const token = localStorage.getItem('access_token');
                const userId = localStorage.getItem('userId');
                if (!userId) {
                    console.error("User ID not found for fetching backtest limits.");
                    return;
                }

                const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/user_data/users/${userId}/backtest-limits`, {
                    headers: {
                        'Authorization': `Bearer ${token}`,
                        'Content-Type': 'application/json'
                    }
                });

                if (response.ok) {
                    const data = await response.json();
                    this.dailyBacktestCalls = data.daily_backtest_calls;
                    this.dailyBacktestLimit = data.daily_backtest_limit;
                    document.getElementById('dailyBacktestCalls').textContent = this.dailyBacktestCalls;
                    document.getElementById('dailyBacktestLimit').textContent = this.dailyBacktestLimit;
                    this.validateForm(); // Re-validate form after loading limits
                } else {
                    console.error('Failed to load user backtest limits');
                    // Optionally show an error message on the UI
                }
            } catch (error) {
                console.error('Error loading user backtest limits:', error);
            }
        }

        async loadStrategies() {
            try {
                const token = localStorage.getItem('access_token');
                // Updated endpoint for strategies
                const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/backtests/strategies`, {
                    headers: {
                        'Authorization': `Bearer ${token}`,
                        'Content-Type': 'application/json'
                    }
                });

                if (response.ok) {
                    const data = await response.json();
                    // Assuming the API now returns an array of strategy objects directly
                    this.strategies = data.strategies.reduce((acc, strategy) => {
                        acc[strategy.id] = strategy;
                        return acc;
                    }, {});
                    this.populateStrategySelect();
                } else {
                    console.error('Failed to load strategies');
                    this.showError('Failed to load trading strategies');
                }
            } catch (error) {
                console.error('Error loading strategies:', error);
                this.showError('Error loading strategies: ' + error.message);
            }
        }

        async loadMarketData() {
            try {
                const token = localStorage.getItem('access_token');
                const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/backtests/market-data`, {
                    headers: {
                        'Authorization': `Bearer ${token}`,
                        'Content-Type': 'application/json'
                    }
                });

                if (response.ok) {
                    const data = await response.json();
                    this.marketData = data.market_data;
                    this.populateMarketDataSelects();
                } else {
                    console.error('Failed to load market data');
                }
            } catch (error) {
                console.error('Error loading market data:', error);
            }
        }

        populateStrategySelect() {
            const select = document.getElementById('strategySelect');
            select.innerHTML = '<option value="">Select a strategy...</option>';
            
            Object.values(this.strategies).forEach(strategy => { // Changed from Object.entries to Object.values
                const option = document.createElement('option');
                option.value = strategy.id;
                option.textContent = strategy.name;
                select.appendChild(option);
            });
        }

        populateMarketDataSelects() {
            this.updateSymbolSelect();
            this.updateTimeframeSelect();
        }

        updateSymbolSelect() {
            const exchangeSelect = document.getElementById('exchangeSelect');
            const symbolSelect = document.getElementById('symbolSelect');
            const selectedExchange = exchangeSelect.value;
            
            symbolSelect.innerHTML = '';
            
            if (this.marketData.exchanges && this.marketData.exchanges[selectedExchange]) {
                const symbols = this.marketData.exchanges[selectedExchange].symbols;
                symbols.forEach(symbol => {
                    const option = document.createElement('option');
                    option.value = symbol;
                    option.textContent = symbol;
                    symbolSelect.appendChild(option);
                });
            }
        }

        updateTimeframeSelect() {
            const exchangeSelect = document.getElementById('exchangeSelect');
            const timeframeSelect = document.getElementById('timeframeSelect');
            const selectedExchange = exchangeSelect.value;
            
            timeframeSelect.innerHTML = '';
            
            if (this.marketData.exchanges && this.marketData.exchanges[selectedExchange]) {
                const timeframes = this.marketData.exchanges[selectedExchange].timeframes;
                timeframes.forEach(tf => {
                    const option = document.createElement('option');
                    option.value = tf;
                    option.textContent = this.formatTimeframe(tf);
                    timeframeSelect.appendChild(option);
                });
            }
        }

        formatTimeframe(tf) {
            const timeframeMap = {
                '1m': '1 Minute', '5m': '5 Minutes', '15m': '15 Minutes', '30m': '30 Minutes',
                '1h': '1 Hour', '4h': '4 Hours', '6h': '6 Hours', '1d': '1 Day',
                '1w': '1 Week', '1mo': '1 Month'
            };
            return timeframeMap[tf] || tf;
        }

        setupEventListeners() {
            document.getElementById('strategySelect').addEventListener('change', (e) => {
                this.onStrategyChange(e.target.value);
            });

            document.getElementById('exchangeSelect').addEventListener('change', () => {
                this.updateSymbolSelect();
                this.updateTimeframeSelect();
            });

            document.getElementById('runBacktestBtn').addEventListener('click', () => {
                this.runBacktest();
            });

            this.setupFormValidation();
        }

        onStrategyChange(strategyId) {
            const strategy = this.strategies[strategyId];
            
            if (strategy) {
                const descElement = document.getElementById('strategyDescription');
                descElement.textContent = strategy.description;
                descElement.style.display = 'block';
                
                this.renderStrategyParameters(strategy.parameters_definition); // Changed to parameters_definition
                this.validateForm();
            } else {
                document.getElementById('strategyDescription').style.display = 'none';
                document.getElementById('strategyParametersSection').style.display = 'none';
                this.validateForm();
            }
        }

        renderStrategyParameters(parameters) {
            const container = document.getElementById('strategyParameters');
            const section = document.getElementById('strategyParametersSection');
            
            container.innerHTML = '';
            
            if (Object.keys(parameters).length === 0) {
                section.style.display = 'none';
                return;
            }
            
            section.style.display = 'block';
            
            Object.entries(parameters).forEach(([key, param]) => {
                const formGroup = document.createElement('div');
                formGroup.className = 'form-group';
                
                const label = document.createElement('label');
                label.className = 'form-label';
                label.textContent = param.label || key;
                
                let input;
                
                if (param.type === 'int' || param.type === 'float') {
                    input = document.createElement('input');
                    input.type = 'number';
                    input.className = 'form-input';
                    input.value = param.default || 0;
                    input.step = param.type === 'float' ? 0.1 : 1;
                    if (param.min !== undefined) input.min = param.min;
                    if (param.max !== undefined) input.max = param.max;
                } else if (param.options) {
                    input = document.createElement('select');
                    input.className = 'form-select';
                    param.options.forEach(option => {
                        const optionElement = document.createElement('option');
                        optionElement.value = option;
                        optionElement.textContent = option;
                        if (option === param.default) optionElement.selected = true;
                        input.appendChild(optionElement);
                    });
                } else {
                    input = document.createElement('input');
                    input.type = 'text';
                    input.className = 'form-input';
                    input.value = param.default || '';
                }
                
                input.id = `param_${key}`;
                input.addEventListener('change', () => this.validateForm());
                
                formGroup.appendChild(label);
                formGroup.appendChild(input);
                container.appendChild(formGroup);
            });
        }

        setupFormValidation() {
            const inputs = ['strategySelect', 'exchangeSelect', 'symbolSelect', 'timeframeSelect', 'startDate', 'endDate', 'initialCapital'];
            inputs.forEach(id => {
                const element = document.getElementById(id);
                if (element) {
                    element.addEventListener('change', () => this.validateForm());
                    element.addEventListener('input', () => this.validateForm());
                }
            });
        }

        validateForm() {
            const strategy = document.getElementById('strategySelect').value;
            const exchange = document.getElementById('exchangeSelect').value;
            const symbol = document.getElementById('symbolSelect').value;
            const timeframe = document.getElementById('timeframeSelect').value;
            const startDate = document.getElementById('startDate').value;
            const endDate = document.getElementById('endDate').value;
            const capital = document.getElementById('initialCapital').value;
            
            const isBacktestLimitReached = this.dailyBacktestCalls >= this.dailyBacktestLimit;

            const isValid = strategy && exchange && symbol && timeframe && startDate && endDate && capital && parseFloat(capital) > 0 && !isBacktestLimitReached;
            
            document.getElementById('runBacktestBtn').disabled = !isValid;
        }

        setDefaultDates() {
            const endDate = new Date();
            const startDate = new Date();
            startDate.setMonth(startDate.getMonth() - 3);
            
            document.getElementById('endDate').value = endDate.toISOString().split('T')[0];
            document.getElementById('startDate').value = startDate.toISOString().split('T')[0];
        }

        async runBacktest() {
            this.showLoadingState();
            
            try {
                const config = this.getBacktestConfig();
                const token = localStorage.getItem('access_token');
                
                const response = await fetch(`${window.BACKEND_API_BASE_URL}/api/v1/backtests/run`, { // Updated endpoint
                    method: 'POST',
                    headers: {
                        'Authorization': `Bearer ${token}`,
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(config)
                });
                
                const data = await response.json();
                
                if (response.ok && data.status === 'success') {
                    this.currentResults = data.results;
                    this.showResults(data.results);
                    this.fetchUserBacktestLimits(); // Refresh limits after successful backtest
                } else {
                    this.showError(data.message || 'Backtest failed');
                }
            } catch (error) {
                console.error('Backtest error:', error);
                this.showError('Error running backtest: ' + error.message);
            }
        }

        getBacktestConfig() {
            const strategyParameters = {};
            const strategy = this.strategies[document.getElementById('strategySelect').value];
            
            if (strategy && strategy.parameters_definition) { // Changed to parameters_definition
                Object.keys(strategy.parameters_definition).forEach(key => { // Changed to parameters_definition
                    const input = document.getElementById(`param_${key}`);
                    if (input) {
                        let value = input.value;
                        const param = strategy.parameters_definition[key]; // Changed to parameters_definition
                        
                        if (param.type === 'int') {
                            value = parseInt(value);
                        } else if (param.type === 'float') {
                            value = parseFloat(value);
                        } else if (param.type === 'bool') {
                            value = value === 'true' || value === true;
                        }
                        
                        strategyParameters[key] = value;
                    }
                });
            }
            
            return {
                strategy_id: document.getElementById('strategySelect').value,
                exchange: document.getElementById('exchangeSelect').value,
                symbol: document.getElementById('symbolSelect').value,
                timeframe: document.getElementById('timeframeSelect').value,
                start_date: document.getElementById('startDate').value + 'T00:00:00Z',
                end_date: document.getElementById('endDate').value + 'T23:59:59Z',
                initial_capital: parseFloat(document.getElementById('initialCapital').value),
                parameters: strategyParameters
            };
        }

        showLoadingState() {
            document.getElementById('initialState').style.display = 'none';
            document.getElementById('errorState').style.display = 'none';
            document.getElementById('successState').style.display = 'none';
            document.getElementById('loadingState').style.display = 'flex';
        }

        showError(message) {
            document.getElementById('loadingState').style.display = 'none';
            document.getElementById('successState').style.display = 'none';
            document.getElementById('initialState').style.display = 'none';
            document.getElementById('errorMessage').textContent = message;
            document.getElementById('errorState').style.display = 'block';
        }

        showResults(results) {
            document.getElementById('loadingState').style.display = 'none';
            document.getElementById('errorState').style.display = 'none';
            document.getElementById('initialState').style.display = 'none';
            
            this.renderPerformanceMetrics(results.analysis || {});
            this.renderChart(results.chart_data || {});
            this.renderTradeHistory(results.trades_log || []);
            
            document.getElementById('successState').style.display = 'block';
        }

        renderPerformanceMetrics(analysis) {
            const container = document.getElementById('performanceMetrics');
            container.innerHTML = '';
            
            const metrics = [
                { label: 'Total Return', value: (analysis.total_return || 0).toFixed(2) + '%', className: analysis.total_return >= 0 ? 'positive' : 'negative' },
                { label: 'Net Profit', value: '$' + (analysis.net_profit || 0).toFixed(2), className: analysis.net_profit >= 0 ? 'positive' : 'negative' },
                { label: 'Total Trades', value: analysis.total_trades || 0 },
                { label: 'Win Rate', value: (analysis.win_rate || 0).toFixed(1) + '%' },
                { label: 'Profit Factor', value: (analysis.profit_factor || 0).toFixed(2) },
                { label: 'Max Drawdown', value: (analysis.max_drawdown || 0).toFixed(2) + '%', className: 'negative' },
                { label: 'Sharpe Ratio', value: (analysis.sharpe_ratio || 0).toFixed(2) },
                { label: 'Volatility', value: (analysis.volatility || 0).toFixed(2) + '%' }
            ];
            
            metrics.forEach(metric => {
                const card = document.createElement('div');
                card.className = 'metric-card';
                
                card.innerHTML = `
                    <div class="metric-label">${metric.label}</div>
                    <div class="metric-value ${metric.className || ''}">${metric.value}</div>
                `;
                
                container.appendChild(card);
            });
        }

        renderChart(chartData) {
            const container = document.getElementById('tradingview_chart');
            container.innerHTML = '';
            
            if (!chartData.candlestick || chartData.candlestick.length === 0) {
                container.innerHTML = '<div style="display: flex; justify-content: center; align-items: center; height: 100%; color: var(--text-muted);">No chart data available</div>';
                return;
            }
            
            const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
            
            this.chart = LightweightCharts.createChart(container, {
                width: container.clientWidth,
                height: 500,
                layout: {
                    background: { color: isDark ? '#0f172a' : '#ffffff' },
                    textColor: isDark ? '#f8fafc' : '#0f172a',
                },
                grid: {
                    vertLines: { color: isDark ? '#475569' : '#e2e8f0' },
                    horzLines: { color: isDark ? '#475569' : '#e2e8f0' },
                },
                crosshair: {
                    mode: LightweightCharts.CrosshairMode.Normal,
                },
                rightPriceScale: {
                    borderColor: isDark ? '#475569' : '#e2e8f0',
                },
                timeScale: {
                    borderColor: isDark ? '#475569' : '#e2e8f0',
                    timeVisible: true,
                    secondsVisible: false,
                },
            });
            
            const candlestickSeries = this.chart.addCandlestickSeries({
                upColor: '#22c55e',
                downColor: '#ef4444',
                borderUpColor: '#22c55e',
                borderDownColor: '#ef4444',
                wickUpColor: '#22c55e',
                wickDownColor: '#ef4444',
            });
            
            candlestickSeries.setData(chartData.candlestick);
            
            if (chartData.indicators) {
                Object.entries(chartData.indicators).forEach(([name, data], index) => {
                    if (data && data.length > 0) {
                        const colors = ['#3b82f6', '#f59e0b', '#8b5cf6', '#10b981', '#f97316'];
                        const lineSeries = this.chart.addLineSeries({
                            color: colors[index % colors.length],
                            lineWidth: 2,
                            title: name.toUpperCase()
                        });
                        lineSeries.setData(data);
                    }
                });
            }
            
            if (chartData.trades && chartData.trades.length > 0) {
                const markers = chartData.trades.map(trade => ({
                    time: trade.time / 1000,
                    position: trade.side === 'buy' ? 'belowBar' : 'aboveBar',
                    color: trade.side === 'buy' ? '#22c55e' : '#ef4444',
                    shape: trade.side === 'buy' ? 'arrowUp' : 'arrowDown',
                    text: `${trade.side.toUpperCase()}: $${trade.price.toFixed(2)}`
                }));
                
                candlestickSeries.setMarkers(markers);
            }
            
            window.addEventListener('resize', () => {
                if (this.chart) {
                    this.chart.applyOptions({ width: container.clientWidth });
                }
            });
        }

        renderTradeHistory(trades) {
            const tbody = document.getElementById('tradesTableBody');
            tbody.innerHTML = '';
            
            if (trades.length === 0) {
                tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; color: var(--text-muted);">No trades executed</td></tr>';
                return;
            }
            
            trades.forEach(trade => {
                const row = document.createElement('tr');
                const pnlClass = trade.pnl_realized >= 0 ? 'positive' : 'negative';
                const pnlSign = trade.pnl_realized >= 0 ? '+' : '';
                
                row.innerHTML = `
                    <td>${moment(trade.timestamp).format('MMM DD HH:mm')}</td>
                    <td><span style="text-transform: uppercase; font-weight: 600;">${trade.type}</span></td>
                    <td>$${trade.price.toFixed(2)}</td>
                    <td>${trade.quantity.toFixed(6)}</td>
                    <td class="trade-pnl ${pnlClass}">${pnlSign}$${trade.pnl_realized.toFixed(2)}</td>
                    <td>${trade.reason || '-'}</td>
                `;
                
                tbody.appendChild(row);
            });
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        new ProfessionalBacktestingInterface();
    });
});
