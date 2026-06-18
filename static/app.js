// Global state variables
let activeTab = 'batch-pipeline';
let checkStatusInterval;

// Chart.js instances
let batchHoursChart = null;
let batchPaymentChart = null;
let batchCategoryChart = null;
let liveRevenueChart = null;

// Leaflet Map instances
let batchMap = null;
let liveMap = null;
let batchMapMarkers = [];
let liveMapLayers = [];

// Real-time EventSource
let liveEventSource = null;
let liveTripCount = 0;
let liveCumulativeRevenue = 0.0;
let liveRevenueTimelineData = [];
let liveRevenueTimelineLabels = [];
let currentLiveCity = '';

// Initialize everything on DOM Load
document.addEventListener('DOMContentLoaded', () => {
    initMaps();
    initCharts();
    checkETLStatus();
    loadBatchAnalytics();
    
    // Periodically check ETL/DB status
    checkStatusInterval = setInterval(checkETLStatus, 5000);
});

// Tab switching logic
function switchTab(tabId) {
    activeTab = tabId;
    
    // Toggle active classes on buttons
    document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));
    document.getElementById(`btn-${tabId}`).classList.add('active');
    
    // Toggle active classes on sections
    document.querySelectorAll('.tab-content').forEach(tab => tab.classList.remove('active'));
    document.getElementById(`tab-${tabId}`).classList.add('active');
    
    // Update headers
    const title = document.getElementById('page-title');
    const subtitle = document.getElementById('page-subtitle');
    
    if (tabId === 'batch-pipeline') {
        title.innerText = 'Batch ETL Pipeline';
        subtitle.innerText = 'Pure Uber Data Warehousing: Storage -> ETL Stack -> SQLite Warehouse -> Looker Studio Analytics';
        // Invalidate map size so Leaflet renders properly if hidden previously
        setTimeout(() => batchMap.invalidateSize(), 100);
    } else {
        title.innerText = 'Real-Time API Pipeline';
        subtitle.innerText = 'Live-ingesting Uber Ride API Streams: API Server -> Real-time ETL Ingestion -> SQLite Warehouse -> WebSockets/SSE';
        setTimeout(() => liveMap.invalidateSize(), 100);
    }
}

// Map Initialization (Using CartoDB Dark Matter tiles)
function initMaps() {
    // 1. Batch Map
    batchMap = L.map('map-batch-pickup').setView([40.75, -73.98], 11);
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 20
    }).addTo(batchMap);

    // 2. Live Map
    liveMap = L.map('map-live-stream').setView([40.75, -73.98], 11);
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 20
    }).addTo(liveMap);
}

// Chart Initializations
function initCharts() {
    const ctxHours = document.getElementById('chart-batch-hours').getContext('2d');
    const ctxPayment = document.getElementById('chart-batch-payment').getContext('2d');
    const ctxCategory = document.getElementById('chart-batch-category').getContext('2d');
    const ctxLiveTimeline = document.getElementById('chart-live-revenue-timeline').getContext('2d');

    // Chart.js Theme Defaults
    Chart.defaults.color = '#9CA3AF';
    Chart.defaults.font.family = 'Outfit, sans-serif';

    // 1. Peak Hours Line Chart
    batchHoursChart = new Chart(ctxHours, {
        type: 'line',
        data: {
            labels: Array.from({length: 24}, (_, i) => `${i.toString().padStart(2, '0')}:00`),
            datasets: [{
                label: 'Trips by Hour',
                data: Array(24).fill(0),
                borderColor: '#8B5CF6',
                backgroundColor: 'rgba(139, 92, 246, 0.1)',
                tension: 0.4,
                fill: true,
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { grid: { color: 'rgba(255, 255, 255, 0.05)' } },
                x: { grid: { display: false } }
            }
        }
    });

    // 2. Payments Doughnut Chart (Mapped to Pure Uber payment types)
    batchPaymentChart = new Chart(ctxPayment, {
        type: 'doughnut',
        data: {
            labels: ['Credit Card', 'Uber Cash (Wallet)', 'PayPal', 'Promo Discount', 'Unknown'],
            datasets: [{
                data: [0, 0, 0, 0, 0],
                backgroundColor: ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#6B7280'],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: 'right' } }
        }
    });

    // 3. Uber Category Horizontal Bar Chart (Mapped to Pure Uber category/rate codes)
    batchCategoryChart = new Chart(ctxCategory, {
        type: 'bar',
        data: {
            labels: [
                'UberX (Standard)', 'Uber Airport (JFK)', 'Uber Airport (Newark)',
                'Uber Out of Town', 'Uber VIP (Negotiated)', 'Uber Share (Group)'
            ],
            datasets: [{
                data: [0, 0, 0, 0, 0, 0],
                backgroundColor: '#3B82F6',
                borderRadius: 5
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { grid: { color: 'rgba(255, 255, 255, 0.05)' } },
                y: { grid: { display: false } }
            }
        }
    });

    // 4. Live Revenue Timeline Chart (Rolling)
    liveRevenueChart = new Chart(ctxLiveTimeline, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: 'Cumulative Revenue ($)',
                data: [],
                borderColor: '#10B981',
                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                tension: 0.3,
                fill: true,
                borderWidth: 2,
                pointRadius: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { grid: { color: 'rgba(255, 255, 255, 0.05)' } },
                x: { grid: { display: false } }
            }
        }
    });
}

// Check local ETL/Database Status
function checkETLStatus() {
    fetch('/api/etl-status')
        .then(res => res.json())
        .then(data => {
            const dot = document.getElementById('system-status-dot');
            const text = document.getElementById('system-status-text');
            
            if (data.status === 'ready') {
                dot.style.backgroundColor = '#10B981'; // Green
                text.innerText = `DB Ready (${data.total_rides.toLocaleString()} rides)`;
            } else if (data.status === 'uninitialized') {
                dot.style.backgroundColor = '#F59E0B'; // Orange
                text.innerText = 'DB Empty (Run ETL)';
            } else {
                dot.style.backgroundColor = '#EF4444'; // Red
                text.innerText = 'DB Connection Error';
            }
        })
        .catch(() => {
            document.getElementById('system-status-dot').style.backgroundColor = '#EF4444';
            document.getElementById('system-status-text').innerText = 'Offline';
        });
}

// Log message to console window
function logToConsole(message, type = 'info') {
    const consoleLogs = document.getElementById('console-logs');
    const line = document.createElement('div');
    line.className = `log-line ${type}`;
    line.innerText = `[${new Date().toLocaleTimeString()}] ${message}`;
    consoleLogs.appendChild(line);
    consoleLogs.scrollTop = consoleLogs.scrollHeight;
}

// Clear console
function clearConsole() {
    document.getElementById('console-logs').innerHTML = '<div class="log-line text-muted">[System] Console cleared.</div>';
}

// Replicate visual pipeline state transitions
function updateDAGVisual(stage) {
    document.querySelectorAll('.dag-node').forEach(node => node.className = 'dag-node');
    
    if (stage === 'loader') {
        document.getElementById('node-loader').classList.add('active');
    } else if (stage === 'transformer') {
        document.getElementById('node-loader').classList.add('completed');
        document.getElementById('node-transformer').classList.add('active');
    } else if (stage === 'exporter') {
        document.getElementById('node-loader').classList.add('completed');
        document.getElementById('node-transformer').classList.add('completed');
        document.getElementById('node-exporter').classList.add('active');
    } else if (stage === 'warehouse') {
        document.getElementById('node-loader').classList.add('completed');
        document.getElementById('node-transformer').classList.add('completed');
        document.getElementById('node-exporter').classList.add('completed');
        document.getElementById('node-warehouse').classList.add('active');
    } else if (stage === 'completed') {
        document.getElementById('node-loader').classList.add('completed');
        document.getElementById('node-transformer').classList.add('completed');
        document.getElementById('node-exporter').classList.add('completed');
        document.getElementById('node-warehouse').classList.add('completed');
    }
}

// Run batch ETL Pipeline
function runBatchETL() {
    const btn = document.getElementById('btn-trigger-etl');
    const loader = document.getElementById('etl-loader');
    
    btn.disabled = true;
    loader.style.display = 'flex';
    clearConsole();
    
    logToConsole('Requesting backend to trigger Uber ETL...', 'info');
    updateDAGVisual('loader');
    
    // Simulate pipeline steps visual
    setTimeout(() => {
        if (btn.disabled) {
            logToConsole('Uber Data Loader initialized. Ingesting uber_data.csv...', 'info');
            updateDAGVisual('transformer');
        }
    }, 2000);
    
    setTimeout(() => {
        if (btn.disabled) {
            logToConsole('Pandas Transformer building dimensional fact/dim matrices...', 'info');
            updateDAGVisual('exporter');
        }
    }, 4500);
    
    setTimeout(() => {
        if (btn.disabled) {
            logToConsole('Loading star schema dimensions into SQLite warehouse tables...', 'info');
            updateDAGVisual('warehouse');
        }
    }, 7000);

    fetch('/api/run-etl', { method: 'POST' })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                // Parse actual logs
                data.logs.forEach(l => logToConsole(l.substring(22), 'success'));
                updateDAGVisual('completed');
                logToConsole('Uber Pure ETL completed successfully!', 'success');
                
                // Load charts with new data
                loadBatchAnalytics();
                checkETLStatus();
            } else {
                logToConsole(`ETL Error: ${data.error}`, 'error');
                updateDAGVisual('');
            }
        })
        .catch(err => {
            logToConsole(`Orchestrator failed to contact backend: ${err}`, 'error');
            updateDAGVisual('');
        })
        .finally(() => {
            btn.disabled = false;
            loader.style.display = 'none';
        });
}

// Load batch analytical dashboard
function loadBatchAnalytics() {
    fetch('/api/analytics')
        .then(res => {
            if (!res.ok) throw new Error("Warehouse empty");
            return res.json();
        })
        .then(data => {
            // 1. Load KPIs
            document.getElementById('kpi-batch-trips').innerText = data.kpis.total_trips.toLocaleString();
            document.getElementById('kpi-batch-revenue').innerText = `$${data.kpis.total_revenue.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
            document.getElementById('kpi-batch-distance').innerText = data.kpis.total_distance.toLocaleString(undefined, {maximumFractionDigits: 1});
            document.getElementById('kpi-batch-tip').innerText = `$${data.kpis.avg_tip.toFixed(2)}`;

            // 2. Load Peak Hour Chart
            const hoursData = Array(24).fill(0);
            data.hourly.forEach(item => {
                const hourIdx = parseInt(item.hour);
                if (hourIdx >= 0 && hourIdx < 24) hoursData[hourIdx] = item.count;
            });
            batchHoursChart.data.datasets[0].data = hoursData;
            batchHoursChart.update();

            // 3. Load Payments Chart
            const paymentMapping = {
                'Credit Card': 0, 'Uber Cash (Wallet)': 1, 'PayPal': 2, 'Promo Discount': 3, 'Unknown': 4
            };
            const paymentsData = Array(5).fill(0);
            data.payment.forEach(item => {
                const idx = paymentMapping[item.name];
                if (idx !== undefined) paymentsData[idx] = item.count;
            });
            batchPaymentChart.data.datasets[0].data = paymentsData;
            batchPaymentChart.update();

            // 4. Load Category Chart
            const categoryMapping = {
                'UberX (Standard)': 0, 'Uber Airport (JFK)': 1, 'Uber Airport (Newark)': 2,
                'Uber Out of Town': 3, 'Uber VIP (Negotiated)': 4, 'Uber Share (Group)': 5
            };
            const categoryData = Array(6).fill(0);
            data.category.forEach(item => {
                const idx = categoryMapping[item.name];
                if (idx !== undefined) categoryData[idx] = item.count;
            });
            batchCategoryChart.data.datasets[0].data = categoryData;
            batchCategoryChart.update();

            // 5. Load Map Pins
            batchMapMarkers.forEach(m => batchMap.removeLayer(m));
            batchMapMarkers = [];

            data.spatial.forEach(pt => {
                if (pt.pick_lat && pt.pick_lng) {
                    const marker = L.circleMarker([pt.pick_lat, pt.pick_lng], {
                        radius: 3,
                        fillColor: '#8B5CF6',
                        color: '#3B82F6',
                        weight: 1,
                        opacity: 0.6,
                        fillOpacity: 0.4
                    });
                    marker.bindPopup(`<b>Ride Fare:</b> $${pt.amount.toFixed(2)}<br><b>Distance:</b> ${pt.distance} mi`);
                    marker.addTo(batchMap);
                    batchMapMarkers.push(marker);
                }
            });
            
            // Adjust bounds if we loaded elements
            if (batchMapMarkers.length > 0) {
                const group = new L.featureGroup(batchMapMarkers);
                batchMap.fitBounds(group.getBounds().pad(0.05));
            }
        })
        .catch(err => {
            console.log("Analytics Load Ignored:", err.message);
        });
}

// --- REAL-TIME API STREAM ---

// Start streaming live rides
function startStream() {
    const startBtn = document.getElementById('btn-start-stream');
    const stopBtn = document.getElementById('btn-stop-stream');
    const statusText = document.getElementById('stream-engine-status');
    const speed = document.getElementById('speed-slider').value;
    
    startBtn.disabled = true;
    stopBtn.disabled = false;
    statusText.innerHTML = '<span class="badge badge-live">Live</span>';
    
    // Clear live state
    liveTripCount = 0;
    liveCumulativeRevenue = 0.0;
    liveRevenueTimelineData = [];
    liveRevenueTimelineLabels = [];
    
    document.getElementById('live-trip-count').innerText = '0';
    document.getElementById('kpi-live-revenue').innerText = '$0.00';
    document.getElementById('kpi-live-fare').innerText = '$0.00';
    document.getElementById('kpi-live-distance').innerText = '0.0 mi';
    document.getElementById('kpi-live-payment').innerText = '-';
    
    liveRevenueChart.data.labels = [];
    liveRevenueChart.data.datasets[0].data = [];
    liveRevenueChart.update();
    
    // Clear live map layers
    liveMapLayers.forEach(layer => liveMap.removeLayer(layer));
    liveMapLayers = [];
    currentLiveCity = '';
    
    const country = document.getElementById('country-select').value;
    fetch('/api/simulation/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
            speed: parseFloat(speed),
            country: country
        })
    })
    .then(res => res.json())
    .then(resData => {
        document.getElementById('live-logs').innerHTML = `<div class="log-line text-muted">[API] Ingest service active. Listening for events...</div>`;
        
        liveEventSource = new EventSource('/api/live-stream');
        
        liveEventSource.onmessage = (event) => {
            const ride = JSON.parse(event.data);
            if (ride.message) {
                logLivePayload(ride.message, 'text-muted');
                return;
            }
            
            // Process and display live ride
            ingestLiveRideUIData(ride);
        };
        
        liveEventSource.onerror = () => {
            logLivePayload("API Connection lost. Retrying...", "error");
        };
    });
}

// Stop streaming live rides
function stopStream() {
    const startBtn = document.getElementById('btn-start-stream');
    const stopBtn = document.getElementById('btn-stop-stream');
    const statusText = document.getElementById('stream-engine-status');
    
    startBtn.disabled = false;
    stopBtn.disabled = true;
    statusText.innerHTML = '<span class="badge badge-red">Offline</span>';
    
    if (liveEventSource) {
        liveEventSource.close();
        liveEventSource = null;
    }
    
    fetch('/api/simulation/stop', { method: 'POST' })
        .then(() => {
            logLivePayload("API Stream simulation stopped.", "text-muted");
            checkETLStatus();
        });
}

// Change simulation delay speed dynamically
function changeSpeed(val) {
    document.getElementById('speed-display').innerText = val;
    fetch('/api/simulation/speed', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ speed: parseFloat(val) })
    });
}

function logLivePayload(message, className = '') {
    const liveLogs = document.getElementById('live-logs');
    const line = document.createElement('div');
    line.className = `log-line ${className}`;
    line.innerText = message;
    liveLogs.appendChild(line);
    
    // Maintain maximum 30 lines in console to prevent scroll lag
    if (liveLogs.childElementCount > 30) {
        liveLogs.removeChild(liveLogs.firstChild);
    }
    liveLogs.scrollTop = liveLogs.scrollHeight;
}

// Ingest live ride data, update KPIs, Map and Timeline chart
function ingestLiveRideUIData(ride) {
    const currency = ride.currency || '$';
    
    // 1. Update rolling numbers
    liveTripCount++;
    liveCumulativeRevenue += ride.total_amount;
    
    document.getElementById('live-trip-count').innerText = liveTripCount.toLocaleString();
    document.getElementById('kpi-live-revenue').innerText = `${currency}${liveCumulativeRevenue.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
    document.getElementById('kpi-live-fare').innerText = `${currency}${ride.base_fare.toFixed(2)}`;
    document.getElementById('kpi-live-distance').innerText = `${ride.trip_distance_miles.toFixed(1)} mi`;
    document.getElementById('kpi-live-payment').innerText = ride.payment_method_name;
    
    // 2. Append to rolling timeline chart
    const timeLabel = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit', second:'2-digit'});
    liveRevenueTimelineLabels.push(timeLabel);
    liveRevenueTimelineData.push(parseFloat(liveCumulativeRevenue.toFixed(2)));
    
    // Limit to last 20 ticks
    if (liveRevenueTimelineLabels.length > 20) {
        liveRevenueTimelineLabels.shift();
        liveRevenueTimelineData.shift();
    }
    
    liveRevenueChart.data.labels = liveRevenueTimelineLabels;
    liveRevenueChart.data.datasets[0].data = liveRevenueTimelineData;
    liveRevenueChart.data.datasets[0].label = `Cumulative Revenue (${currency})`;
    liveRevenueChart.update();
    
    // 3. Print payload to live console
    logLivePayload(JSON.stringify(ride), 'success');
    
    // 4. Render trip animation on Live Map
    if (ride.pickup_latitude && ride.pickup_longitude && ride.dropoff_latitude && ride.dropoff_longitude) {
        const pLat = ride.pickup_latitude;
        const pLng = ride.pickup_longitude;
        const dLat = ride.dropoff_latitude;
        const dLng = ride.dropoff_longitude;
        
        const pickupMarker = L.circleMarker([pLat, pLng], {
            radius: 6,
            fillColor: '#10B981',
            color: '#ffffff',
            weight: 1.5,
            opacity: 0.9,
            fillOpacity: 0.8
        }).addTo(liveMap);
        
        const dropoffMarker = L.circleMarker([dLat, dLng], {
            radius: 5,
            fillColor: '#3B82F6',
            color: '#ffffff',
            weight: 1,
            opacity: 0.8,
            fillOpacity: 0.6
        }).addTo(liveMap);
        
        const routeLine = L.polyline([[pLat, pLng], [dLat, dLng]], {
            color: '#8B5CF6',
            weight: 2,
            opacity: 0.6,
            dashArray: '5, 8'
        }).addTo(liveMap);
        
        liveMapLayers.push(pickupMarker, dropoffMarker, routeLine);
        
        // Fly/Pan map center dynamically to latest trip
        if (ride.city !== currentLiveCity) {
            currentLiveCity = ride.city;
            liveMap.flyTo([pLat, pLng], 12);
        } else {
            liveMap.panTo([pLat, pLng]);
        }
        
        // Fade out/remove visual layer elements after 12 seconds to keep map clean
        setTimeout(() => {
            if (liveMap.hasLayer(pickupMarker)) {
                liveMap.removeLayer(pickupMarker);
                liveMap.removeLayer(dropoffMarker);
                liveMap.removeLayer(routeLine);
                
                liveMapLayers = liveMapLayers.filter(l => l !== pickupMarker && l !== dropoffMarker && l !== routeLine);
            }
        }, 12000);
    }
}
