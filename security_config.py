"""
Security Configuration Module
Handles security headers, input validation, and rate limiting
"""

from functools import wraps
from flask import request, jsonify
import re
import time
from collections import defaultdict

# Rate limiting storage (in production, use Redis)
rate_limit_storage = defaultdict(list)

# Maximum requests per minute per IP
RATE_LIMIT_MAX_REQUESTS = 60
RATE_LIMIT_WINDOW = 60  # seconds

def setup_security_headers(app):
    """Add security headers to Flask app"""
    
    @app.after_request
    def set_security_headers(response):
        """Set security headers for all responses"""
        # Prevent clickjacking
        response.headers['X-Frame-Options'] = 'DENY'
        # Prevent MIME type sniffing
        response.headers['X-Content-Type-Options'] = 'nosniff'
        # Enable XSS protection
        response.headers['X-XSS-Protection'] = '1; mode=block'
        # Referrer policy
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        # Content Security Policy (relaxed for development)
        csp = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdnjs.cloudflare.com; "
            "style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com; "
            "font-src 'self' https://cdnjs.cloudflare.com; "
            "img-src 'self' data: https:; "
            "connect-src 'self' https://gmail.googleapis.com https://accounts.google.com; "
            "frame-ancestors 'none';"
        )
        response.headers['Content-Security-Policy'] = csp
        return response

def rate_limit(max_requests=RATE_LIMIT_MAX_REQUESTS, window=RATE_LIMIT_WINDOW):
    """Rate limiting decorator"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Get client IP
            client_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
            if client_ip:
                client_ip = client_ip.split(',')[0].strip()
            else:
                client_ip = 'unknown'
            
            # Clean old entries
            current_time = time.time()
            rate_limit_storage[client_ip] = [
                req_time for req_time in rate_limit_storage[client_ip]
                if current_time - req_time < window
            ]
            
            # Check if limit exceeded
            if len(rate_limit_storage[client_ip]) >= max_requests:
                return jsonify({
                    'success': False,
                    'message': 'Rate limit exceeded. Please try again later.'
                }), 429
            
            # Add current request
            rate_limit_storage[client_ip].append(current_time)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def validate_input(text, max_length=1000, allowed_chars=None):
    """
    Validate user input
    
    Args:
        text: Input text to validate
        max_length: Maximum allowed length
        allowed_chars: Regex pattern for allowed characters (None = all)
    
    Returns:
        (is_valid, error_message)
    """
    if not text:
        return False, "Input cannot be empty"
    
    if not isinstance(text, str):
        return False, "Input must be a string"
    
    if len(text) > max_length:
        return False, f"Input too long (max {max_length} characters)"
    
    # Check for potential XSS patterns
    dangerous_patterns = [
        r'<script',
        r'javascript:',
        r'onerror=',
        r'onload=',
        r'eval\(',
        r'expression\(',
    ]
    
    text_lower = text.lower()
    for pattern in dangerous_patterns:
        if re.search(pattern, text_lower):
            return False, "Input contains potentially dangerous content"
    
    # Check allowed characters if specified
    if allowed_chars and not re.match(allowed_chars, text):
        return False, "Input contains invalid characters"
    
    return True, None

def sanitize_email_id(email_id):
    """Sanitize email ID to prevent injection"""
    # Email IDs should only contain alphanumeric characters
    if not re.match(r'^[a-zA-Z0-9]+$', email_id):
        return None
    return email_id

def sanitize_command(command):
    """Sanitize command input"""
    # Remove any HTML tags
    command = re.sub(r'<[^>]+>', '', command)
    # Remove null bytes
    command = command.replace('\x00', '')
    # Limit length
    if len(command) > 500:
        command = command[:500]
    return command.strip()

def validate_email_address(email):
    """Validate email address format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

