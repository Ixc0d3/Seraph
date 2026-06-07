// Global state
let devices = [];
let activeFilter = 'all';
let searchQuery = '';
let statusPollingInterval = null;

// DOM Elements
const btnScan = document.getElementById('btn-scan');
const btnConfig = document.getElementById('btn-config');
const btnCancelConfig = document.getElementById('btn-cancel-config');
const btnCloseModal = document.getElementById('modal-close');
const configModal = document.getElementById('config-modal');
const configForm = document.getElementById('config-form');

const statusPanel = document.getElementById('status-panel');
const statusMsg = document.getElementById('status-msg');
const statusPct = document.getElementById('status-pct');
const progressBar = document.getElementById('progress-bar');

const searchInput = document.getElementById('search-input');
const filterBtns = document.querySelectorAll('.filter-btn');
const devicesGrid = document.getElementById('devices-grid');

const statTotal = document.getElementById('stat-total-devices');
const statSafe = document.getElementById('stat-safe-devices');
const statAlert = document.getElementById('stat-alert-devices');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    // Initial UI Icons setup
    lucide.createIcons();
    
    // Load config from backend
    loadConfig();
    
    // Event Listeners
    btnScan.addEventListener('click', triggerScan);
    btnConfig.addEventListener('click', openModal);
    btnCloseModal.addEventListener('click', closeModal);
    btnCancelConfig.addEventListener('click', closeModal);
    configForm.addEventListener('submit', saveConfig);
    
    // Search & Filter Events
    searchInput.addEventListener('input', (e) => {
        searchQuery = e.target.value.toLowerCase().trim();
        renderDevices();
    });
    
    filterBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            filterBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            activeFilter = btn.dataset.filter;
            renderDevices();
        });
    });
    
    // Check if a scan is already running on page load
    checkCurrentScanStatus();
});

// --- Modal Functions ---
function openModal() {
    configModal.classList.remove('hidden');
    // Load fresh config when opening
    loadConfig();
}

function closeModal() {
    configModal.classList.add('hidden');
}

// --- Configuration Backend Calls ---
async function loadConfig() {
    try {
        const response = await fetch('/api/config');
        if (response.ok) {
            const config = await response.json();
            document.getElementById('input-authorized-ports').value = config.authorized_ports.join(', ');
            document.getElementById('input-common-ports').value = config.common_ports.join(', ');
            document.getElementById('input-timeout').value = config.scan_timeout;
        }
    } catch (error) {
        console.error('Error loading config:', error);
    }
}

async function saveConfig(e) {
    e.preventDefault();
    
    const authorizedPortsStr = document.getElementById('input-authorized-ports').value;
    const commonPortsStr = document.getElementById('input-common-ports').value;
    const timeoutVal = parseFloat(document.getElementById('input-timeout').value);
    
    // Parse strings into arrays of integers
    const authorized_ports = authorizedPortsStr.split(',')
        .map(p => p.trim())
        .filter(p => p !== "")
        .map(Number);
        
    const common_ports = commonPortsStr.split(',')
        .map(p => p.trim())
        .filter(p => p !== "")
        .map(Number);
        
    const configData = {
        authorized_ports,
        common_ports,
        scan_timeout: timeoutVal
    };
    
    try {
        const response = await fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(configData)
        });
        
        if (response.ok) {
            closeModal();
            // Show subtle feedback
            alert('Configuración guardada correctamente.');
        } else {
            const err = await response.json();
            alert('Error al guardar: ' + err.message);
        }
    } catch (error) {
        alert('Error de red al guardar la configuración.');
    }
}

// --- Scanning Functions ---
async function triggerScan() {
    if (btnScan.disabled) return;
    
    try {
        btnScan.disabled = true;
        btnScan.classList.add('btn-secondary');
        btnScan.classList.remove('btn-primary');
        
        const response = await fetch('/api/scan', { method: 'POST' });
        const data = await response.json();
        
        if (response.ok) {
            // Show progress panel
            statusPanel.classList.remove('hidden');
            updateProgressUI('Iniciando escaneo...', 0);
            
            // Start polling
            startPolling();
        } else {
            alert(data.message || 'No se pudo iniciar el escaneo.');
            btnScan.disabled = false;
            btnScan.classList.remove('btn-secondary');
            btnScan.classList.add('btn-primary');
        }
    } catch (error) {
        console.error('Error initiating scan:', error);
        alert('Error al conectar con el servidor.');
        btnScan.disabled = false;
        btnScan.classList.remove('btn-secondary');
        btnScan.classList.add('btn-primary');
    }
}

function startPolling() {
    if (statusPollingInterval) clearInterval(statusPollingInterval);
    
    statusPollingInterval = setInterval(checkCurrentScanStatus, 800);
}

async function checkCurrentScanStatus() {
    try {
        const response = await fetch('/api/status');
        if (!response.ok) return;
        
        const state = await response.json();
        
        if (state.status === 'scanning') {
            btnScan.disabled = true;
            btnScan.classList.add('btn-secondary');
            btnScan.classList.remove('btn-primary');
            statusPanel.classList.remove('hidden');
            updateProgressUI(state.message, state.progress);
            
            if (!statusPollingInterval) startPolling(); // Ensure polling runs if page was reloaded
        } 
        else if (state.status === 'completed') {
            clearInterval(statusPollingInterval);
            statusPollingInterval = null;
            
            updateProgressUI(state.message, 100);
            devices = state.results;
            renderDevices();
            
            // Reset scan button
            btnScan.disabled = false;
            btnScan.classList.remove('btn-secondary');
            btnScan.classList.add('btn-primary');
            
            // Hide progress panel after a short delay
            setTimeout(() => {
                statusPanel.classList.add('hidden');
            }, 2000);
        } 
        else if (state.status === 'failed') {
            clearInterval(statusPollingInterval);
            statusPollingInterval = null;
            
            updateProgressUI(state.message, 0);
            
            btnScan.disabled = false;
            btnScan.classList.remove('btn-secondary');
            btnScan.classList.add('btn-primary');
            
            setTimeout(() => {
                statusPanel.classList.add('hidden');
            }, 3000);
        }
    } catch (error) {
        console.error('Error fetching scan status:', error);
    }
}

function updateProgressUI(msg, percent) {
    statusMsg.textContent = msg;
    statusPct.textContent = `${percent}%`;
    progressBar.style.width = `${percent}%`;
}

// --- Render Functions ---
function calculateStats() {
    const total = devices.length;
    const alertDevices = devices.filter(d => d.has_unauthorized_ports).length;
    const safeDevices = total - alertDevices;
    
    statTotal.textContent = total;
    statSafe.textContent = total > 0 ? safeDevices : 0;
    statAlert.textContent = total > 0 ? alertDevices : 0;
}

function renderDevices() {
    calculateStats();
    
    // Clear grid
    devicesGrid.innerHTML = '';
    
    // Filter devices based on tabs and search box
    const filtered = devices.filter(device => {
        // Tab Filter
        if (activeFilter === 'warning' && !device.has_unauthorized_ports) return false;
        if (activeFilter === 'safe' && device.has_unauthorized_ports) return false;
        
        // Search Filter
        if (searchQuery) {
            const matchesIp = device.ip.includes(searchQuery);
            const matchesMac = device.mac.toLowerCase().includes(searchQuery);
            const matchesHost = device.hostname.toLowerCase().includes(searchQuery);
            const matchesVendor = device.vendor.toLowerCase().includes(searchQuery);
            return matchesIp || matchesMac || matchesHost || matchesVendor;
        }
        
        return true;
    });
    
    if (filtered.length === 0) {
        devicesGrid.innerHTML = `
            <div class="empty-state">
                <i data-lucide="search-code" class="empty-icon"></i>
                <h3>No se encontraron dispositivos</h3>
                <p>Prueba buscando con otros términos o cambia la pestaña de filtro.</p>
            </div>
        `;
        lucide.createIcons();
        return;
    }
    
    // Generate cards
    filtered.forEach(device => {
        const card = document.createElement('div');
        card.className = `device-card ${device.has_unauthorized_ports ? 'alert-active' : ''}`;
        
        // Hostname display fallback
        const hostname = device.hostname && device.hostname !== 'Unknown Device' ? device.hostname : 'Dispositivo Desconocido';
        
        // Badge
        let badgeHtml = '';
        if (device.has_unauthorized_ports) {
            badgeHtml = `
                <span class="badge-status alert">
                    <i data-lucide="shield-alert"></i> Alerta de Puerto
                </span>`;
        } else if (device.ports.length > 0) {
            badgeHtml = `
                <span class="badge-status safe">
                    <i data-lucide="shield-check"></i> Seguro
                </span>`;
        } else {
            badgeHtml = `
                <span class="badge-status safe" style="background: rgba(148, 163, 184, 0.1); color: var(--color-text-muted);">
                    <i data-lucide="shield"></i> Sin Puertos Abiertos
                </span>`;
        }
        
        // Ports HTML list
        let portsListHtml = '';
        if (device.ports && device.ports.length > 0) {
            portsListHtml = `<div class="ports-detail-list">` + 
                device.ports.map(p => {
                    const versionText = p.version && p.version !== 'Desconocido' ? ` (${p.version})` : '';
                    const bannerHtml = p.banner ? `
                        <div class="port-banner" title="Banner detectado">
                            <code>${escapeHtml(p.banner)}</code>
                        </div>
                    ` : '';
                    
                    return `
                        <div class="port-detail-row ${p.authorized ? 'authorized' : 'unauthorized'}">
                            <div class="port-info-main">
                                <span class="port-number-badge">
                                    <i data-lucide="${p.authorized ? 'check-circle-2' : 'alert-circle'}"></i>
                                    ${p.port}/TCP
                                </span>
                                <span class="port-service-info">
                                    <strong>${escapeHtml(p.service)}</strong>${escapeHtml(versionText)}
                                </span>
                            </div>
                            ${bannerHtml}
                        </div>
                    `;
                }).join('') + `</div>`;
        } else {
            portsListHtml = '<span class="no-ports">Ninguno detectado en los puertos comunes.</span>';
        }
        
        card.innerHTML = `
            <div class="card-header-info">
                <div class="card-title-group">
                    <h4 title="${hostname}">${hostname}</h4>
                    ${device.is_self ? '<span class="badge-self">Este PC</span>' : ''}
                </div>
                ${badgeHtml}
            </div>
            
            <div class="card-body-details">
                <div class="detail-row">
                    <span class="detail-label">IP:</span>
                    <span class="detail-value">${device.ip}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">MAC:</span>
                    <span class="detail-value">${device.mac}</span>
                </div>
                <div class="detail-row">
                    <span class="detail-label">Fabricante:</span>
                    <span class="detail-value" style="font-family: inherit; font-size: 0.8rem; font-weight: 500;">
                        ${device.vendor}
                    </span>
                </div>
            </div>
            
            <div class="card-ports-area">
                <h5>Puertos Abiertos</h5>
                ${portsListHtml}
            </div>
        `;
        
        devicesGrid.appendChild(card);
    });
    
    // Refresh icons inside dynamic cards
    lucide.createIcons();
}

function escapeHtml(string) {
    if (!string) return '';
    return String(string)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}
