// ============================================
// Core UI Functions
// ============================================

// Smooth scrolling for navigation links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth',
                block: 'start'
            });
        }
    });
});

// Mobile menu toggle
const hamburger = document.querySelector('.hamburger');
const navLinks = document.querySelector('.nav-links');

if (hamburger) {
    hamburger.addEventListener('click', () => {
        navLinks.classList.toggle('active');
    });
}

// Scroll animations
const observerOptions = {
    threshold: 0.1,
    rootMargin: '0px 0px -100px 0px'
};

const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
        if (entry.isIntersecting) {
            entry.target.style.opacity = '1';
            entry.target.style.transform = 'translateY(0)';
        }
    });
}, observerOptions);

// Observe all cards and sections
document.querySelectorAll('.about-card, .step, .feature-card').forEach(el => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(30px)';
    el.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
    observer.observe(el);
});

// Navbar background on scroll
window.addEventListener('scroll', () => {
    const navbar = document.querySelector('.navbar');
    if (navbar) {
        if (window.scrollY > 50) {
            navbar.style.background = 'rgba(10, 14, 39, 0.98)';
        } else {
            navbar.style.background = 'rgba(10, 14, 39, 0.95)';
        }
    }
});

// Parallax effect for hero section
window.addEventListener('scroll', () => {
    const scrolled = window.pageYOffset;
    const heroBackground = document.querySelector('.hero-background');
    if (heroBackground) {
        heroBackground.style.transform = `translateY(${scrolled * 0.5}px)`;
    }
});

// Add active class to nav links on scroll
const sections = document.querySelectorAll('section[id]');
window.addEventListener('scroll', () => {
    const scrollY = window.pageYOffset;
    
    sections.forEach(section => {
        const sectionHeight = section.offsetHeight;
        const sectionTop = section.offsetTop - 100;
        const sectionId = section.getAttribute('id');
        const navLink = document.querySelector(`.nav-links a[href="#${sectionId}"]`);
        
        if (scrollY > sectionTop && scrollY <= sectionTop + sectionHeight) {
            document.querySelectorAll('.nav-links a').forEach(link => {
                link.classList.remove('active');
            });
            if (navLink) {
                navLink.classList.add('active');
            }
        }
    });
});

// Typing animation for hero card
function typeWriter(element, text, speed = 50) {
    if (!element) return;
    let i = 0;
    element.textContent = '';
    function type() {
        if (i < text.length) {
            element.textContent += text.charAt(i);
            i++;
            setTimeout(type, speed);
        }
    }
    type();
}

// Initialize typing animation on load
window.addEventListener('load', () => {
    const commandElement = document.querySelector('.floating-card .command');
    if (commandElement) {
        setTimeout(() => {
            typeWriter(commandElement, 'show unread emails', 100);
        }, 1000);
    }
});

// Add active link styling
const style = document.createElement('style');
style.textContent = `
    .nav-links a.active {
        color: var(--primary-color);
        border-bottom: 2px solid var(--primary-color);
    }
`;
document.head.appendChild(style);

// ============================================
// API Integration - Connect Frontend to Backend
// ============================================

// Detect API URL - try localhost:5000 first, then fallback to current origin
const API_BASE_URL = (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') 
    ? 'http://localhost:5000/api' 
    : window.location.origin + '/api';

console.log('API Base URL:', API_BASE_URL);
console.log('Current location:', window.location.href);
let isConnected = false;
let lastConnectionState = null; // Track previous connection state to avoid spam
let demoRunning = false;
let isRecording = false;
let isInitializing = false; // Prevent multiple simultaneous initialization attempts

// Update connection status
function updateConnectionStatus(connected, message = '', showMessage = false) {
    const statusEl = document.getElementById('connection-status');
    const statusText = document.getElementById('status-text');
    
    // Only show terminal messages if status changed or explicitly requested
    const statusChanged = lastConnectionState !== connected;
    lastConnectionState = connected;
    
    if (statusEl && statusText) {
        if (connected) {
            statusEl.innerHTML = '<i class="fas fa-circle" style="color: #10b981;"></i> <span>Connected</span>';
            isConnected = true;
        } else {
            statusEl.innerHTML = '<i class="fas fa-circle" style="color: #ef4444;"></i> <span>Disconnected</span>';
            isConnected = false;
        }
        if (message) {
            statusText.textContent = message;
        }
    }
    
    // Only show terminal message if status changed from connected to disconnected
    if (showMessage && statusChanged && !connected) {
        // Don't spam - only show once when backend goes down
        const terminalOutput = document.getElementById('terminal-output');
        if (terminalOutput) {
            const lastLine = terminalOutput.lastElementChild;
            const lastText = lastLine ? lastLine.textContent : '';
            // Only add if we haven't already shown this message recently
            if (!lastText.includes('Backend server not running')) {
                addTerminalLine('⚠️', 'Backend server disconnected', 'error');
                addTerminalLine('', 'Please start the backend: python app.py', 'info');
            }
        }
    }
}

// Check if backend is running (silent check - doesn't spam messages)
async function checkBackendHealth(silent = true) {
    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 3000); // 3 second timeout
        
        const response = await fetch(`${API_BASE_URL}/health`, {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' },
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const data = await response.json();
        const healthy = data.status === 'healthy';
        updateConnectionStatus(healthy, '', !silent); // Only show message if not silent
        return healthy;
    } catch (error) {
        if (error.name === 'AbortError') {
            console.error('Backend health check timeout');
        } else {
            console.error('Backend not available:', error);
        }
        updateConnectionStatus(false, '', !silent); // Only show message if not silent
        return false;
    }
}

// Initialize Gmail connection
async function initializeConnection() {
    // Prevent multiple simultaneous initialization attempts
    if (isInitializing) {
        addTerminalLine('⏳', 'Connection already in progress...', 'info');
        return false;
    }
    
    isInitializing = true;
    
    // First check if backend is running (not silent - show errors)
    const isHealthy = await checkBackendHealth(false);
    if (!isHealthy) {
        addTerminalLine('❌', 'Backend server not running!', 'error');
        addTerminalLine('', 'Please start the backend: python app.py', 'info');
        addTerminalLine('', 'Then try connecting again.', 'info');
        isInitializing = false;
        return false;
    }
    
    try {
        addTerminalLine('🔄', 'Initializing Gmail connection...', 'info');
        
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 60000); // 60 second timeout for OAuth
        
        const response = await fetch(`${API_BASE_URL}/init`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        if (!response.ok) {
            const errorText = await response.text();
            throw new Error(`HTTP ${response.status}: ${errorText}`);
        }
        
        const data = await response.json();
        
        if (data.success) {
            addTerminalLine('✅', `Connected to: ${data.email || 'Gmail'}`, 'success');
            updateConnectionStatus(true, 'Connected');
            isInitializing = false;
            return true;
        } else {
            addTerminalLine('❌', `Error: ${data.message}`, 'error');
            updateConnectionStatus(false);
            isInitializing = false;
            return false;
        }
    } catch (error) {
        if (error.name === 'AbortError') {
            addTerminalLine('❌', 'Connection timeout. OAuth may be taking too long.', 'error');
        } else if (error.message.includes('Failed to fetch') || error.message.includes('NetworkError')) {
            addTerminalLine('❌', 'Cannot connect to backend server.', 'error');
            addTerminalLine('', 'Make sure "python app.py" is running', 'info');
        } else {
            addTerminalLine('❌', `Connection error: ${error.message}`, 'error');
        }
        updateConnectionStatus(false);
        isInitializing = false;
        return false;
    }
}

// Process text command
async function processCommand(commandText) {
    if (!commandText || !commandText.trim()) {
        addTerminalLine('⚠️', 'Please enter a command', 'error');
        return;
    }
    
    // Check if backend is connected first
    const isHealthy = await checkBackendHealth();
    if (!isHealthy) {
        addTerminalLine('❌', 'Backend server not running. Please start: python app.py', 'error');
        addTerminalLine('', 'Then click "Connect" button above.', 'info');
        return;
    }
    
    try {
        addTerminalLine('⚡', `Executing: "${commandText}"`, 'command');
        
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 60000); // 60 second timeout for email operations
        
        const response = await fetch(`${API_BASE_URL}/process-command`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: commandText }),
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        if (!response.ok) {
            const errorText = await response.text();
            throw new Error(`HTTP ${response.status}: ${errorText}`);
        }
        
        const data = await response.json();
        
        if (data.success) {
            // Add to command history
            addToCommandHistory(commandText);
            
            // Show result
            if (data.result) {
                if (data.result.action === 'show' && data.result.emails) {
                    addTerminalLine('✅', `Found ${data.result.count} email(s)`, 'success');
                    // Display emails in new email cards section
                    displayEmails(data.result.emails);
                } else {
                    addTerminalLine('✅', data.result.message || 'Command executed successfully', 'success');
                }
            }
        } else {
            addTerminalLine('❌', data.message || 'Command failed', 'error');
        }
    } catch (error) {
        if (error.name === 'AbortError') {
            addTerminalLine('❌', 'Request timeout. Backend may be slow or unresponsive.', 'error');
            addTerminalLine('', 'This can happen when fetching many emails. Try a more specific query or wait a moment and try again.', 'info');
        } else if (error.message.includes('Failed to fetch') || error.message.includes('NetworkError')) {
            addTerminalLine('❌', 'Cannot connect to backend server.', 'error');
            addTerminalLine('', 'Make sure "python app.py" is running on port 5000', 'info');
        } else {
            addTerminalLine('❌', `Error: ${error.message}`, 'error');
        }
        console.error('Process command error:', error);
        updateConnectionStatus(false);
    }
}

// Execute quick command
async function executeQuickCommand(command) {
    await processCommand(command);
}

// ============================================
// Voice Commands (Browser Web Speech API)
// ============================================

const BrowserSpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognitionInstance = null;
let speechResultReceived = false;

function startVoiceRecognition() {
    if (!BrowserSpeechRecognition) {
        addTerminalLine('⚠️', 'Voice commands require a browser with Web Speech API (Chrome/Edge).', 'error');
        addTerminalLine('', 'You can still type commands or use the quick buttons.', 'info');
        console.error('Web Speech API not available in this browser');
        return;
    }

    if (isRecording) {
        addTerminalLine('ℹ️', 'Already recording. Click again to stop.', 'info');
        return;
    }
    
    // Check if we're on HTTPS or localhost (required for microphone access)
    if (location.protocol !== 'https:' && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
        addTerminalLine('⚠️', 'Microphone access requires HTTPS or localhost. Using localhost is fine.', 'error');
    }

    recognitionInstance = new BrowserSpeechRecognition();
    recognitionInstance.lang = 'en-US';
    recognitionInstance.interimResults = false;
    recognitionInstance.maxAlternatives = 1;
    recognitionInstance.continuous = false; // Stop after first result
    recognitionInstance.maxResults = 1;
    speechResultReceived = false;
    
    // Increase timeout for speech detection
    recognitionInstance.onaudiostart = () => {
        console.log('Audio input started');
    };
    
    recognitionInstance.onaudioend = () => {
        console.log('Audio input ended');
    };
    
    recognitionInstance.onsoundstart = () => {
        // Sound detected - no need to show message
    };
    
    recognitionInstance.onspeechstart = () => {
        // Speech detected - no need to show message
    };

    recognitionInstance.onstart = () => {
        isRecording = true;
        addTerminalLine('🎙️', 'Listening... Speak your command', 'info');
        const voiceBtn = document.getElementById('voice-btn');
        const voiceBtnText = document.getElementById('voice-btn-text');
        if (voiceBtn) voiceBtn.classList.add('recording');
        if (voiceBtnText) voiceBtnText.textContent = 'Stop';
    };

    recognitionInstance.onerror = (event) => {
        let message = 'Voice recognition error';
        if (event.error === 'not-allowed') {
            message = 'Microphone access denied. Please allow microphone permissions in browser settings.';
            addTerminalLine('❌', message, 'error');
            addTerminalLine('', 'Click the lock icon in address bar > Site settings > Microphone > Allow', 'info');
        } else if (event.error === 'no-speech') {
            message = 'No speech detected. Please try again and speak clearly.';
            addTerminalLine('⚠️', message, 'error');
        } else if (event.error === 'network') {
            message = 'Network error during speech recognition. Check your internet connection.';
            addTerminalLine('❌', message, 'error');
        } else {
            message = `Voice recognition error: ${event.error}`;
            addTerminalLine('❌', message, 'error');
        }
        console.error('Speech recognition error:', event.error, event);
        isRecording = false;
    };

    recognitionInstance.onresult = (event) => {
        speechResultReceived = true;
        const transcript = event.results[0][0].transcript.trim();
        processCommand(transcript);
    };

    recognitionInstance.onend = () => {
        const voiceBtn = document.getElementById('voice-btn');
        const voiceBtnText = document.getElementById('voice-btn-text');
        if (voiceBtn) voiceBtn.classList.remove('recording');
        if (voiceBtnText) voiceBtnText.textContent = 'Voice';

        if (!speechResultReceived && isRecording) {
            addTerminalLine('⚠️', 'No speech detected. Try again or type the command.', 'error');
        }
        isRecording = false;
        recognitionInstance = null;
    };

    try {
        recognitionInstance.start();
    } catch (error) {
        addTerminalLine('❌', `Unable to start voice recognition: ${error.message}`, 'error');
        console.error('Voice recognition start error:', error);
        isRecording = false;
        recognitionInstance = null;
    }
}

function stopVoiceRecognition(showMessage = true) {
    if (recognitionInstance && isRecording) {
        recognitionInstance.stop();
    }
    if (showMessage) {
        addTerminalLine('ℹ️', 'Voice command cancelled.', 'info');
    }
}

function toggleVoiceRecognition() {
    if (!BrowserSpeechRecognition) {
        addTerminalLine('⚠️', 'Voice commands require Chrome/Edge browser.', 'error');
        return;
    }

    if (!isRecording) {
        startVoiceRecognition();
    } else {
        stopVoiceRecognition(true);
    }
}

// Terminal functions
function addTerminalLine(icon, text, type = '') {
    const terminalOutput = document.getElementById('terminal-output');
    if (!terminalOutput) return;
    
    const line = document.createElement('div');
    line.className = `terminal-line ${type}`;
    
    if (icon) {
        line.innerHTML = `<span class="prompt">${icon}</span><span class="command">${text}</span>`;
    } else {
        line.innerHTML = `<span class="prompt">$</span><span class="command">${text}</span>`;
    }
    
    terminalOutput.appendChild(line);
    terminalOutput.scrollTop = terminalOutput.scrollHeight;
}

function clearTerminal() {
    const terminalOutput = document.getElementById('terminal-output');
    if (terminalOutput) {
        terminalOutput.innerHTML = `
            <div class="terminal-line info">
                <span class="prompt">✨</span>
                <span class="command">Terminal cleared</span>
            </div>
        `;
    }
}

function resetDemo() {
    demoRunning = false;
    const terminalOutput = document.getElementById('terminal-output');
    if (terminalOutput) {
        terminalOutput.innerHTML = `
            <div class="terminal-line info">
                <span class="prompt">✨</span>
                <span class="command">Ready to manage your emails</span>
            </div>
        `;
    }
    // Hide email display
    const emailsDisplay = document.getElementById('emails-display');
    if (emailsDisplay) emailsDisplay.style.display = 'none';
}

// Enhanced demo with real API calls
async function runDemo() {
    if (demoRunning) return;
    demoRunning = true;
    
    const terminalOutput = document.getElementById('terminal-output');
    if (!terminalOutput) {
        demoRunning = false;
        return;
    }
    
    // Check backend health
    const backendAvailable = await checkBackendHealth();
    
    if (!backendAvailable) {
        terminalOutput.innerHTML = `
            <div class="terminal-line error">
                ⚠️ Backend server not running!
            </div>
            <div class="terminal-line">
                Please start the backend server: <span class="command">python app.py</span>
            </div>
            <div class="terminal-line info">
                Then click "Connect" button to initialize.
            </div>
        `;
        demoRunning = false;
        return;
    }
    
    // Initialize backend
    const initialized = await initializeConnection();
    
    if (initialized) {
        // Run demo command
        setTimeout(async () => {
            await processCommand('show unread emails');
            setTimeout(() => {
                demoRunning = false;
            }, 2000);
        }, 1000);
    } else {
        demoRunning = false;
    }
}

// Add command input functionality
function addCommandInput() {
    const terminalOutput = document.getElementById('terminal-output');
    if (!terminalOutput) return;
    
    // Remove existing input if any
    const existingInput = document.getElementById('command-input');
    if (existingInput) existingInput.parentElement.remove();
    
    const inputLine = document.createElement('div');
    inputLine.className = 'terminal-line';
    inputLine.innerHTML = `
        <span class="prompt">$</span>
        <input type="text" id="command-input" class="command-input" placeholder="Type your command here..." autofocus>
    `;
    terminalOutput.appendChild(inputLine);
    
    const input = document.getElementById('command-input');
    if (input) {
        input.addEventListener('keypress', async (e) => {
            if (e.key === 'Enter') {
                const command = input.value.trim();
                if (command) {
                    input.disabled = true;
                    await processCommand(command);
                    inputLine.remove();
                    setTimeout(() => addCommandInput(), 500);
                }
            }
        });
        
        input.focus();
    }
}

// ============================================
// Email Display Functions
// ============================================

let commandHistory = [];
let currentEmails = [];

function displayEmails(emails) {
    if (!emails || emails.length === 0) {
        return;
    }
    
    currentEmails = emails;
    const emailsDisplay = document.getElementById('emails-display');
    const emailsList = document.getElementById('emails-list');
    const totalEmails = document.getElementById('total-emails');
    
    if (!emailsDisplay || !emailsList) return;
    
    // Show email display section
    emailsDisplay.style.display = 'block';
    
    // Update count
    if (totalEmails) totalEmails.textContent = emails.length;
    
    // Clear existing emails
    emailsList.innerHTML = '';
    
    // Create email cards
    emails.forEach((email, index) => {
        const emailCard = createEmailCard(email, index);
        emailsList.appendChild(emailCard);
    });
    
    // Scroll to emails section
    emailsDisplay.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function createEmailCard(email, index) {
    const card = document.createElement('div');
    card.className = 'email-card';
    card.onclick = () => showEmailPreview(email);
    
    const sender = email.sender.split('<')[0].trim() || email.sender;
    const senderEmail = email.sender.match(/<(.+)>/)?.[1] || '';
    const date = formatEmailDate(email.date);
    
    card.innerHTML = `
        <div class="email-content">
            <div class="email-sender">
                <i class="fas fa-user-circle"></i> ${sender}
            </div>
            <div class="email-subject">${escapeHtml(email.subject || 'No Subject')}</div>
            <div class="email-snippet">${escapeHtml(email.snippet || 'No preview available')}</div>
            <div class="email-meta">
                <span class="email-date"><i class="fas fa-clock"></i> ${date}</span>
                ${senderEmail ? `<span class="email-address">${senderEmail}</span>` : ''}
            </div>
        </div>
        <div class="email-actions">
            <button class="email-action-btn" onclick="event.stopPropagation(); starEmail('${email.id}')" title="Star">
                <i class="fas fa-star"></i>
            </button>
            <button class="email-action-btn" onclick="event.stopPropagation(); markAsRead('${email.id}')" title="Mark as Read">
                <i class="fas fa-envelope-open"></i>
            </button>
            <button class="email-action-btn danger" onclick="event.stopPropagation(); deleteEmail('${email.id}')" title="Delete">
                <i class="fas fa-trash"></i>
            </button>
        </div>
    `;
    
    return card;
}

function formatEmailDate(dateString) {
    if (!dateString) return 'Date unknown';
    try {
        const date = new Date(dateString);
        const now = new Date();
        const diff = now - date;
        const days = Math.floor(diff / (1000 * 60 * 60 * 24));
        
        if (days === 0) {
            const hours = Math.floor(diff / (1000 * 60 * 60));
            if (hours === 0) {
                const minutes = Math.floor(diff / (1000 * 60));
                return minutes <= 1 ? 'Just now' : `${minutes} minutes ago`;
            }
            return `${hours} hour${hours > 1 ? 's' : ''} ago`;
        } else if (days === 1) {
            return 'Yesterday';
        } else if (days < 7) {
            return `${days} days ago`;
        } else {
            return date.toLocaleDateString();
        }
    } catch {
        return dateString;
    }
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function showEmailPreview(email) {
    const modal = document.getElementById('email-modal');
    const modalBody = document.getElementById('email-modal-body');
    
    if (!modal || !modalBody) return;
    
    const sender = email.sender.split('<')[0].trim() || email.sender;
    const senderEmail = email.sender.match(/<(.+)>/)?.[1] || '';
    
    modalBody.innerHTML = `
        <div class="email-preview">
            <div class="preview-header">
                <div class="preview-sender">
                    <i class="fas fa-user-circle"></i>
                    <div>
                        <div class="preview-sender-name">${escapeHtml(sender)}</div>
                        ${senderEmail ? `<div class="preview-sender-email">${escapeHtml(senderEmail)}</div>` : ''}
                    </div>
                </div>
                <div class="preview-date">${formatEmailDate(email.date)}</div>
            </div>
            <div class="preview-subject">${escapeHtml(email.subject || 'No Subject')}</div>
            <div class="preview-body">
                <p>${escapeHtml(email.snippet || 'No content available')}</p>
                <p class="preview-note"><i class="fas fa-info-circle"></i> Full email content requires Gmail API enhancement</p>
            </div>
            <div class="preview-actions">
                <button class="preview-btn" onclick="starEmail('${email.id}'); closeEmailModal();">
                    <i class="fas fa-star"></i> Star
                </button>
                <button class="preview-btn" onclick="markAsRead('${email.id}'); closeEmailModal();">
                    <i class="fas fa-envelope-open"></i> Mark as Read
                </button>
                <button class="preview-btn danger" onclick="deleteEmail('${email.id}'); closeEmailModal();">
                    <i class="fas fa-trash"></i> Delete
                </button>
            </div>
        </div>
    `;
    
    modal.style.display = 'flex';
}

function closeEmailModal() {
    const modal = document.getElementById('email-modal');
    if (modal) {
        modal.style.display = 'none';
    }
}

// Close modal on Escape key
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeEmailModal();
    }
});

// Email actions - implemented with API calls
async function starEmail(emailId) {
    try {
        addTerminalLine('⭐', `Starring email...`, 'info');
        
        const response = await fetch(`${API_BASE_URL}/star-email`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email_id: emailId })
        });
        
        const data = await response.json();
        
        if (data.success) {
            addTerminalLine('✅', 'Email starred successfully', 'success');
            // Update UI - add star visual indicator
            updateEmailCardStar(emailId, true);
        } else {
            addTerminalLine('❌', data.message || 'Failed to star email', 'error');
        }
    } catch (error) {
        addTerminalLine('❌', `Error: ${error.message}`, 'error');
        console.error('Star email error:', error);
    }
}

async function markAsRead(emailId) {
    try {
        addTerminalLine('📬', `Marking email as read...`, 'info');
        
        const response = await fetch(`${API_BASE_URL}/mark-read`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email_id: emailId })
        });
        
        const data = await response.json();
        
        if (data.success) {
            addTerminalLine('✅', 'Email marked as read', 'success');
            // Update UI - remove unread indicator
            updateEmailCardRead(emailId, true);
        } else {
            addTerminalLine('❌', data.message || 'Failed to mark as read', 'error');
        }
    } catch (error) {
        addTerminalLine('❌', `Error: ${error.message}`, 'error');
        console.error('Mark as read error:', error);
    }
}

async function deleteEmail(emailId) {
    if (!confirm('Are you sure you want to delete this email?')) {
        return;
    }
    
    try {
        addTerminalLine('🗑️', `Deleting email...`, 'info');
        
        const response = await fetch(`${API_BASE_URL}/delete-email`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email_id: emailId })
        });
        
        const data = await response.json();
        
        if (data.success) {
            addTerminalLine('✅', 'Email deleted successfully', 'success');
            // Remove from display
            removeEmailCard(emailId);
        } else {
            addTerminalLine('❌', data.message || 'Failed to delete email', 'error');
        }
    } catch (error) {
        addTerminalLine('❌', `Error: ${error.message}`, 'error');
        console.error('Delete email error:', error);
    }
}

// Helper functions to update UI
function updateEmailCardStar(emailId, isStarred) {
    const cards = document.querySelectorAll('.email-card');
    cards.forEach(card => {
        const starBtn = card.querySelector(`[onclick*="starEmail('${emailId}')"]`);
        if (starBtn) {
            if (isStarred) {
                starBtn.classList.add('starred');
                starBtn.querySelector('i').classList.add('fas', 'fa-star');
                starBtn.querySelector('i').classList.remove('far');
            }
        }
    });
}

function updateEmailCardRead(emailId, isRead) {
    const cards = document.querySelectorAll('.email-card');
    cards.forEach(card => {
        if (card.innerHTML.includes(emailId)) {
            if (isRead) {
                card.classList.add('read');
            } else {
                card.classList.remove('read');
            }
        }
    });
}

function removeEmailCard(emailId) {
    const cards = document.querySelectorAll('.email-card');
    cards.forEach(card => {
        if (card.innerHTML.includes(emailId)) {
            card.style.transition = 'opacity 0.3s, transform 0.3s';
            card.style.opacity = '0';
            card.style.transform = 'translateX(-20px)';
            setTimeout(() => {
                card.remove();
                // Update email count
                const totalEmails = document.getElementById('total-emails');
                if (totalEmails) {
                    const currentCount = parseInt(totalEmails.textContent) || 0;
                    totalEmails.textContent = Math.max(0, currentCount - 1);
                }
            }, 300);
        }
    });
}

// ============================================
// Command History & Suggestions
// ============================================

function addToCommandHistory(command) {
    if (command && command.trim()) {
        commandHistory.unshift(command.trim());
        // Keep only last 10 commands
        if (commandHistory.length > 10) {
            commandHistory.pop();
        }
        // Save to localStorage
        localStorage.setItem('commandHistory', JSON.stringify(commandHistory));
    }
}

function loadCommandHistory() {
    const saved = localStorage.getItem('commandHistory');
    if (saved) {
        try {
            commandHistory = JSON.parse(saved);
        } catch (e) {
            commandHistory = [];
        }
    }
}

function showCommandSuggestions(input) {
    const suggestionsDiv = document.getElementById('command-suggestions');
    if (!suggestionsDiv) return;
    
    const value = input.value.toLowerCase().trim();
    
    if (value.length === 0) {
        // Show recent commands
        if (commandHistory.length > 0) {
            suggestionsDiv.innerHTML = commandHistory.slice(0, 5).map(cmd => 
                `<div class="suggestion-item" onclick="selectSuggestion('${escapeHtml(cmd)}')">
                    <i class="fas fa-history"></i> ${escapeHtml(cmd)}
                </div>`
            ).join('');
            suggestionsDiv.style.display = 'block';
        } else {
            suggestionsDiv.style.display = 'none';
        }
        return;
    }
    
    // Common commands
    const commonCommands = [
        'show inbox',
        'show unread emails',
        'show important emails',
        'show promotional emails',
        'show social emails',
        'show starred emails',
        'delete promotional mails',
        'delete social emails',
        'star important emails'
    ];
    
    const matches = commonCommands.filter(cmd => 
        cmd.toLowerCase().includes(value)
    ).slice(0, 5);
    
    if (matches.length > 0) {
        suggestionsDiv.innerHTML = matches.map(cmd => 
            `<div class="suggestion-item" onclick="selectSuggestion('${escapeHtml(cmd)}')">
                <i class="fas fa-lightbulb"></i> ${escapeHtml(cmd)}
            </div>`
        ).join('');
        suggestionsDiv.style.display = 'block';
    } else {
        suggestionsDiv.style.display = 'none';
    }
}

function selectSuggestion(command) {
    const input = document.getElementById('command-input');
    if (input) {
        input.value = command;
        input.focus();
    }
    const suggestionsDiv = document.getElementById('command-suggestions');
    if (suggestionsDiv) {
        suggestionsDiv.style.display = 'none';
    }
}

// Close suggestions when clicking outside
document.addEventListener('click', (e) => {
    const suggestions = document.getElementById('command-suggestions');
    const input = document.getElementById('command-input');
    if (suggestions && input && !suggestions.contains(e.target) && e.target !== input) {
        suggestions.style.display = 'none';
    }
});

// ============================================
// Dark Mode Toggle
// ============================================

function initDarkMode() {
    const savedTheme = localStorage.getItem('theme') || 'dark';
    document.documentElement.setAttribute('data-theme', savedTheme);
    updateThemeToggle(savedTheme);
}

function toggleDarkMode() {
    const currentTheme = document.documentElement.getAttribute('data-theme') || 'dark';
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);
    updateThemeToggle(newTheme);
}

function updateThemeToggle(theme) {
    const toggle = document.getElementById('theme-toggle');
    if (toggle) {
        toggle.innerHTML = theme === 'dark' 
            ? '<i class="fas fa-sun"></i>' 
            : '<i class="fas fa-moon"></i>';
    }
}

// ============================================
// Statistics Dashboard
// ============================================


// Initialize on page load
window.addEventListener('load', async () => {
    // Load command history
    loadCommandHistory();
    
    // Initialize dark mode
    initDarkMode();
    
    // Check backend health silently
    const backendAvailable = await checkBackendHealth();
    
    if (backendAvailable) {
        updateConnectionStatus(true, 'Ready');
    } else {
        updateConnectionStatus(false, 'Not Connected');
    }
    
    // Check connection status periodically (only if page is visible)
    // Use silent mode to avoid spamming error messages
    setInterval(async () => {
        if (!document.hidden) {
            await checkBackendHealth(true); // Silent check - just update status
        }
    }, 15000); // Every 15 seconds
});

// Add CSS for command input and other styles
const inputStyle = document.createElement('style');
inputStyle.textContent = `
    .command-input {
        background: transparent;
        border: none;
        color: var(--text-primary);
        font-family: 'Courier New', monospace;
        font-size: 0.9rem;
        outline: none;
        width: 100%;
        flex: 1;
        margin-left: 5px;
    }
    .terminal-line.error {
        color: #ef4444;
    }
    #voice-btn.recording {
        background: #ef4444 !important;
        animation: pulse 1s infinite;
    }
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.7; }
    }
    .quick-commands-panel {
        background: var(--bg-card);
        border-radius: 16px;
        padding: 1.5rem;
        margin-bottom: 2rem;
        border: 1px solid rgba(0, 212, 255, 0.1);
    }
    .quick-commands-panel h3 {
        color: var(--primary-color);
        margin-bottom: 1rem;
        font-size: 1.2rem;
    }
    .commands-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 1rem;
    }
    .quick-cmd-btn {
        padding: 0.8rem 1rem;
        background: var(--bg-darker);
        border: 1px solid rgba(0, 212, 255, 0.2);
        border-radius: 8px;
        color: var(--text-primary);
        cursor: pointer;
        transition: all 0.3s;
        display: flex;
        align-items: center;
        gap: 0.5rem;
        font-size: 0.9rem;
    }
    .quick-cmd-btn:hover {
        background: var(--gradient-2);
        border-color: var(--primary-color);
        transform: translateY(-2px);
    }
    .quick-cmd-btn.danger:hover {
        background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
    }
    .connection-status {
        margin-left: auto;
        font-size: 0.85rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .demo-btn.primary {
        background: var(--gradient-2);
    }
`;
document.head.appendChild(inputStyle);

// ============================================
// Command Input Functions
// ============================================

function sendCommand() {
    const input = document.getElementById('command-input');
    if (input && input.value.trim()) {
        processCommand(input.value.trim());
        input.value = '';
        // Hide suggestions
        const suggestions = document.getElementById('command-suggestions');
        if (suggestions) suggestions.style.display = 'none';
    }
}

function handleCommandInput(event) {
    if (event.key === 'Enter') {
        sendCommand();
    } else if (event.key === 'Escape') {
        const suggestions = document.getElementById('command-suggestions');
        if (suggestions) suggestions.style.display = 'none';
    }
}
