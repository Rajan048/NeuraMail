"""
Flask API Server for Voice Email ML
Connects the frontend website to the Python backend
"""

from flask import Flask, request, jsonify, send_from_directory, session
from flask_cors import CORS
import os
import sys
import tempfile
import traceback
import secrets
import json
from datetime import timedelta

# Python 3.13 compatibility: aifc module was removed, provide compatibility shim
try:
    import aifc
except ImportError:
    # aifc was removed in Python 3.13, create a stub for speech_recognition
    try:
        from aifc_compat import aifc_module
        sys.modules['aifc'] = aifc_module
    except ImportError:
        pass  # aifc_compat not found, will try to import speech_recognition anyway

from gmail_manager import GmailManager
from nlp_intent import IntentDetector
from googleapiclient.errors import HttpError

# Optional import for speech recognition (only needed for /api/process-voice endpoint)
# Frontend uses browser Web Speech API, so this is optional
try:
    import speech_recognition as sr
    SPEECH_RECOGNITION_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    print(f"Warning: speech_recognition not available: {e}")
    print("   Voice endpoint will be disabled, but text commands will work fine.")
    print("   Frontend uses browser Web Speech API, so this is optional.")
    SPEECH_RECOGNITION_AVAILABLE = False
    sr = None

app = Flask(__name__, static_folder='', static_url_path='')

# Session configuration for multi-user support
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config['SESSION_TYPE'] = 'filesystem'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Security: Configure CORS properly
ALLOWED_ORIGINS = os.environ.get('ALLOWED_ORIGINS', '*').split(',')
CORS(app, resources={r"/*": {
    "origins": ALLOWED_ORIGINS if ALLOWED_ORIGINS != ['*'] else "*",
    "methods": ["GET", "POST", "OPTIONS"],
    "allow_headers": ["Content-Type", "Authorization"],
    "supports_credentials": True
}})

# Setup security headers
try:
    from security_config import setup_security_headers, rate_limit, validate_input, sanitize_email_id, sanitize_command
    setup_security_headers(app)
    SECURITY_ENABLED = True
except ImportError:
    print("Warning: security_config.py not found. Running without enhanced security.")
    SECURITY_ENABLED = False
    def rate_limit(*args, **kwargs):
        def decorator(f):
            return f
        return decorator
    def validate_input(text, max_length=1000, allowed_chars=None):
        return True, None
    def sanitize_email_id(email_id):
        return email_id if email_id and isinstance(email_id, str) else None
    def sanitize_command(command):
        return command.strip() if command else ""

# Initialize components
intent_detector = None

# User session management - store GmailManager instances per session
# Format: {session_id: GmailManager instance}
user_gmail_managers = {}

# Directory to store user tokens
TOKENS_DIR = 'user_tokens'
os.makedirs(TOKENS_DIR, exist_ok=True)

def init_components():
    """Initialize Intent Detector (Gmail Manager is per-user now)"""
    global intent_detector
    try:
        if intent_detector is None:
            intent_detector = IntentDetector()
        return True, "Intent detector initialized successfully"
    except Exception as e:
        error_msg = str(e)
        print(f"Initialization error: {error_msg}")
        print(traceback.format_exc())
        return False, error_msg

def get_user_gmail_manager(session_id):
    """Get or create GmailManager for a specific session/user"""
    # Create unique token file for this user
    token_file = os.path.join(TOKENS_DIR, f'token_{session_id}.json')
    
    # If already in cache and service exists, return it
    if session_id in user_gmail_managers:
        gmail_mgr = user_gmail_managers[session_id]
        if gmail_mgr.service is not None:
            return gmail_mgr
    
    # Create new GmailManager - use env var if available (for cloud deployment)
    credentials_file = 'env' if os.environ.get('GOOGLE_CREDENTIALS') else 'credentials.json'
    gmail_mgr = GmailManager(credentials_file=credentials_file, token_file=token_file)
    
    # If token exists, try to authenticate
    if os.path.exists(token_file):
        try:
            gmail_mgr._authenticate()
            user_gmail_managers[session_id] = gmail_mgr
            return gmail_mgr
        except Exception as e:
            print(f"Failed to authenticate session {session_id}: {e}")
            # Remove invalid token
            if os.path.exists(token_file):
                try:
                    os.remove(token_file)
                except:
                    pass
            raise Exception("Please click Connect button to authenticate with your Gmail account")
    else:
        raise Exception("Please click Connect button to authenticate with your Gmail account")

# Initialize on startup (but don't fail if credentials missing)
try:
    init_components()
except:
    pass  # Will initialize when user clicks init

@app.route('/')
def index():
    """Serve the main HTML file"""
    return send_from_directory('.', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    """Serve static files (CSS, JS, etc.)"""
    try:
        return send_from_directory('.', path)
    except:
        return "File not found", 404

@app.route('/api/health', methods=['GET', 'OPTIONS'])
def health_check():
    """Health check endpoint"""
    if request.method == 'OPTIONS':
        return '', 200
    
    # Initialize session
    if 'user_id' not in session:
        session['user_id'] = secrets.token_hex(16)
        session.permanent = True
    
    # Check if user has Gmail connected
    session_id = session['user_id']
    gmail_connected = False
    if session_id in user_gmail_managers:
        gmail_connected = user_gmail_managers[session_id].service is not None
    
    return jsonify({
        'status': 'healthy',
        'gmail_connected': gmail_connected,
        'intent_detector_ready': intent_detector is not None,
        'message': 'Backend is running',
        'session_id': session_id
    })

@app.route('/api/init', methods=['POST'])
def initialize():
    """Initialize Gmail connection for current user session"""
    try:
        # Initialize session if needed
        if 'user_id' not in session:
            session['user_id'] = secrets.token_hex(16)
            session.permanent = True
        
        session_id = session['user_id']
        success, message = init_components()
        
        if success:
            try:
                # Get or create GmailManager for this user
                token_file = os.path.join(TOKENS_DIR, f'token_{session_id}.json')
                credentials_file = 'env' if os.environ.get('GOOGLE_CREDENTIALS') else 'credentials.json'
                
                # If token doesn't exist, create GmailManager and authenticate
                if not os.path.exists(token_file):
                    gmail_mgr = GmailManager(credentials_file=credentials_file, token_file=token_file)
                    gmail_mgr._authenticate()
                    user_gmail_managers[session_id] = gmail_mgr
                    gmail_manager = gmail_mgr
                else:
                    gmail_manager = get_user_gmail_manager(session_id)
                
                # If manager exists but service not initialized, authenticate
                if not gmail_manager.service:
                    gmail_mgr = GmailManager(credentials_file=credentials_file, token_file=token_file)
                    gmail_mgr._authenticate()
                    user_gmail_managers[session_id] = gmail_mgr
                    gmail_manager = gmail_mgr
                
                user_email = gmail_manager.get_email_address()
                return jsonify({
                    'success': True,
                    'message': message,
                    'email': user_email
                })
            except Exception as e:
                error_str = str(e)
                print(f"Gmail init error for session {session_id}: {error_str}")
                return jsonify({
                    'success': False,
                    'message': f'Authentication required: {error_str}',
                    'requires_auth': True
                }), 401
        else:
            return jsonify({
                'success': False,
                'message': message
            }), 500
    except Exception as e:
        error_msg = str(e)
        print(f"Init error: {error_msg}")
        return jsonify({
            'success': False,
            'message': f'Initialization error: {error_msg}'
        }), 500

@app.route('/api/process-command', methods=['POST', 'OPTIONS'])
@rate_limit(max_requests=30, window=60)  # 30 requests per minute
def process_command():
    """Process a text command"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        data = request.get_json() or {}
        command_text = data.get('command', '').strip()
        
        # Validate and sanitize input
        is_valid, error_msg = validate_input(command_text, max_length=500)
        if not is_valid:
            return jsonify({
                'success': False,
                'message': error_msg or 'Invalid command'
            }), 400
        
        command_text = sanitize_command(command_text)
        print(f"Received command: {command_text}")
        
        if not command_text:
            return jsonify({
                'success': False,
                'message': 'No command provided'
            }), 400
        
        # Initialize session if needed
        if 'user_id' not in session:
            session['user_id'] = secrets.token_hex(16)
            session.permanent = True
        
        session_id = session['user_id']
        
        # Initialize components if needed
        success, msg = init_components()
        if not success:
            return jsonify({
                'success': False,
                'message': f'Backend not initialized: {msg}'
            }), 500
        
        # Get user's GmailManager
        try:
            gmail_manager = get_user_gmail_manager(session_id)
        except Exception as e:
            return jsonify({
                'success': False,
                'message': f'Gmail not connected. Please click Connect button first. Error: {str(e)}'
            }), 401
        
        # Detect intent
        intent_result = intent_detector.detect_intent(command_text)
        
        # Execute command with user's GmailManager
        result = execute_gmail_command(intent_result, gmail_manager)
        
        return jsonify({
            'success': True,
            'intent': intent_result,
            'result': result
        })
        
    except Exception as e:
        error_msg = str(e)
        print(f"Process command error: {error_msg}")
        print(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'Error processing command: {error_msg}'
        }), 500

@app.route('/api/process-voice', methods=['POST'])
def process_voice():
    """Process voice audio and execute command"""
    # Check if speech recognition is available
    if not SPEECH_RECOGNITION_AVAILABLE:
        return jsonify({
            'success': False,
            'message': 'Speech recognition not available. Please use text commands or browser voice input.'
        }), 503
    
    try:
        if 'audio' not in request.files:
            return jsonify({
                'success': False,
                'message': 'No audio file provided'
            }), 400
        
        audio_file = request.files['audio']
        
        # Save audio temporarily
        temp_dir = tempfile.gettempdir()
        audio_path = os.path.join(temp_dir, 'temp_audio.wav')
        audio_file.save(audio_path)
        
        # Convert speech to text
        recognizer = sr.Recognizer()
        try:
            with sr.AudioFile(audio_path) as source:
                audio = recognizer.record(source)
        except Exception as e:
            if os.path.exists(audio_path):
                os.remove(audio_path)
            return jsonify({
                'success': False,
                'message': f'Error reading audio file: {str(e)}'
            }), 400
        
        try:
            command_text = recognizer.recognize_google(audio)
        except sr.UnknownValueError:
            if os.path.exists(audio_path):
                os.remove(audio_path)
            return jsonify({
                'success': False,
                'message': 'Could not understand audio'
            }), 400
        except sr.RequestError as e:
            if os.path.exists(audio_path):
                os.remove(audio_path)
            return jsonify({
                'success': False,
                'message': f'Speech recognition error: {str(e)}'
            }), 500
        
        # Clean up temp file
        try:
            if os.path.exists(audio_path):
                os.remove(audio_path)
        except:
            pass
        
        # Initialize session if needed
        if 'user_id' not in session:
            session['user_id'] = secrets.token_hex(16)
            session.permanent = True
        
        session_id = session['user_id']
        
        # Initialize components if needed
        success, msg = init_components()
        if not success:
            return jsonify({
                'success': False,
                'message': f'Backend not initialized: {msg}'
            }), 500
        
        # Get user's GmailManager
        try:
            gmail_manager = get_user_gmail_manager(session_id)
        except Exception as e:
            return jsonify({
                'success': False,
                'message': f'Gmail not connected. Please click Connect button first. Error: {str(e)}'
            }), 401
        
        # Detect intent
        intent_result = intent_detector.detect_intent(command_text)
        
        # Execute command with user's GmailManager
        result = execute_gmail_command(intent_result, gmail_manager)
        
        return jsonify({
            'success': True,
            'recognized_text': command_text,
            'intent': intent_result,
            'result': result
        })
        
    except Exception as e:
        error_msg = str(e)
        print(f"Process voice error: {error_msg}")
        return jsonify({
            'success': False,
            'message': f'Error processing voice: {error_msg}'
        }), 500

@app.route('/api/list-emails', methods=['POST'])
def list_emails():
    """List emails based on query"""
    try:
        data = request.get_json() or {}
        query = data.get('query', '')
        label = data.get('label', '')
        max_results = data.get('max_results', 50)
        
        # Get user's GmailManager
        if 'user_id' not in session:
            return jsonify({
                'success': False,
                'message': 'Session not found. Please refresh the page.'
            }), 401
        
        session_id = session['user_id']
        try:
            gmail_manager = get_user_gmail_manager(session_id)
        except Exception as e:
            return jsonify({
                'success': False,
                'message': 'Gmail not connected. Please click Connect button first.'
            }), 401
        
        emails = gmail_manager.list_emails(query=query, label=label, max_results=max_results)
        
        return jsonify({
            'success': True,
            'emails': emails,
            'count': len(emails)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error listing emails: {str(e)}'
        }), 500

@app.route('/api/star-email', methods=['POST', 'OPTIONS'])
def star_email():
    """Star a specific email by ID"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        data = request.get_json() or {}
        email_id = data.get('email_id')
        
        if not email_id:
            return jsonify({
                'success': False,
                'message': 'Email ID required'
            }), 400
        
        # Get user's GmailManager
        if 'user_id' not in session:
            return jsonify({
                'success': False,
                'message': 'Session not found. Please refresh the page.'
            }), 401
        
        session_id = session['user_id']
        try:
            gmail_manager = get_user_gmail_manager(session_id)
        except Exception as e:
            return jsonify({
                'success': False,
                'message': 'Gmail not connected. Please click Connect button first.'
            }), 401
        
        # Star the email
        starred_count = gmail_manager.star_emails(email_ids=[email_id])
        
        return jsonify({
            'success': starred_count > 0,
            'message': 'Email starred successfully' if starred_count > 0 else 'Failed to star email'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error starring email: {str(e)}'
        }), 500

@app.route('/api/mark-read', methods=['POST', 'OPTIONS'])
def mark_read():
    """Mark a specific email as read by ID"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        data = request.get_json() or {}
        email_id = data.get('email_id')
        
        if not email_id:
            return jsonify({
                'success': False,
                'message': 'Email ID required'
            }), 400
        
        # Get user's GmailManager
        if 'user_id' not in session:
            return jsonify({
                'success': False,
                'message': 'Session not found. Please refresh the page.'
            }), 401
        
        session_id = session['user_id']
        try:
            gmail_manager = get_user_gmail_manager(session_id)
        except Exception as e:
            return jsonify({
                'success': False,
                'message': 'Gmail not connected. Please click Connect button first.'
            }), 401
        
        # Mark as read
        read_count = gmail_manager.mark_as_read(email_ids=[email_id])
        
        return jsonify({
            'success': read_count > 0,
            'message': 'Email marked as read' if read_count > 0 else 'Failed to mark as read'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error marking email as read: {str(e)}'
        }), 500

@app.route('/api/delete-email', methods=['POST', 'OPTIONS'])
@rate_limit(max_requests=20, window=60)  # 20 delete requests per minute
def delete_email():
    """Delete a specific email by ID"""
    if request.method == 'OPTIONS':
        return '', 200
    
    try:
        data = request.get_json() or {}
        email_id = data.get('email_id')
        
        # Sanitize email ID
        email_id = sanitize_email_id(email_id)
        
        if not email_id:
            return jsonify({
                'success': False,
                'message': 'Valid email ID required'
            }), 400
        
        # Get user's GmailManager
        if 'user_id' not in session:
            return jsonify({
                'success': False,
                'message': 'Session not found. Please refresh the page.'
            }), 401
        
        session_id = session['user_id']
        try:
            gmail_manager = get_user_gmail_manager(session_id)
        except Exception as e:
            return jsonify({
                'success': False,
                'message': 'Gmail not connected. Please click Connect button first.'
            }), 401
        
        # Delete the email
        deleted_count = gmail_manager.delete_emails(email_ids=[email_id])
        
        if deleted_count > 0:
            return jsonify({
                'success': True,
                'message': 'Email deleted successfully'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Failed to delete email. Your OAuth token may not have delete permissions. Please delete token.json and re-authenticate. See FIX_DELETE_PERMISSION.md for help.'
            }), 403
        
    except HttpError as e:
        error_message = str(e)
        if 'insufficient' in error_message.lower() or 'permission' in error_message.lower():
            return jsonify({
                'success': False,
                'message': 'Insufficient permissions. Please delete token.json file and re-authenticate to get delete permissions. See FIX_DELETE_PERMISSION.md'
            }), 403
        return jsonify({
            'success': False,
            'message': f'Error deleting email: {error_message}'
        }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error deleting email: {str(e)}'
        }), 500

@app.route('/api/get-commands', methods=['GET'])
def get_commands():
    """Get list of available commands"""
    return jsonify({
        'success': True,
        'commands': [
            {'text': 'Show unread emails', 'category': 'view'},
            {'text': 'Show important emails', 'category': 'view'},
            {'text': 'Show promotional emails', 'category': 'view'},
            {'text': 'Show starred emails', 'category': 'view'},
            {'text': 'Delete promotional mails', 'category': 'delete'},
            {'text': 'Delete social emails', 'category': 'delete'},
            {'text': 'Star important mails', 'category': 'organize'},
            {'text': 'Compose email', 'category': 'compose'}
        ]
    })

def execute_gmail_command(intent_result, gmail_manager):
    """Execute Gmail operation based on intent with user's GmailManager"""
    intent = intent_result.get('intent')
    
    if not intent:
        return {
            'success': False,
            'message': 'Could not detect intent'
        }
    
    try:
        if intent == 'show':
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            company_name = intent_result.get('company_name')
            date = intent_result.get('date')
            max_results = intent_result.get('max_results')
            
            # Reduce default for date queries to avoid timeouts
            if not max_results:
                if date:
                    max_results = 15  # Reduced for date queries
                else:
                    max_results = 30  # Reduced default from 50
            
            emails = gmail_manager.list_emails(
                query=query, 
                label=label, 
                max_results=max_results,
                company_name=company_name,
                date=date
            )
            return {
                'success': True,
                'action': 'show',
                'emails': emails,
                'count': len(emails),
                'message': f'Found {len(emails)} emails'
            }
        
        elif intent == 'delete':
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            deleted_count = gmail_manager.delete_emails(query=query, label=label)
            return {
                'success': True,
                'action': 'delete',
                'count': deleted_count,
                'message': f'Deleted {deleted_count} emails'
            }
        
        elif intent == 'star':
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            starred_count = gmail_manager.star_emails(query=query, label=label)
            return {
                'success': True,
                'action': 'star',
                'count': starred_count,
                'message': f'Starred {starred_count} emails'
            }
        
        elif intent == 'compose':
            to_email = intent_result.get('to_email')
            subject = intent_result.get('subject', 'No Subject')
            body = intent_result.get('body', '')
            
            if not to_email or not body:
                return {
                    'success': False,
                    'message': 'Missing email or body for compose'
                }
            
            success = gmail_manager.compose_email(to_email, subject, body)
            return {
                'success': success,
                'action': 'compose',
                'message': 'Email sent successfully' if success else 'Failed to send email'
            }
        
        elif intent == 'archive':
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            archived_count = gmail_manager.archive_emails(query=query, label=label)
            return {
                'success': True,
                'action': 'archive',
                'count': archived_count,
                'message': f'Archived {archived_count} emails'
            }
        
        elif intent == 'mark_read':
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            read_count = gmail_manager.mark_as_read(query=query, label=label)
            return {
                'success': True,
                'action': 'mark_read',
                'count': read_count,
                'message': f'Marked {read_count} emails as read'
            }
        
        elif intent == 'mark_unread':
            label = intent_result.get('label', '')
            query = intent_result.get('query', '')
            unread_count = gmail_manager.mark_as_unread(query=query, label=label)
            return {
                'success': True,
                'action': 'mark_unread',
                'count': unread_count,
                'message': f'Marked {unread_count} emails as unread'
            }
        
        elif intent == 'reply':
            email_id = intent_result.get('email_id')
            body = intent_result.get('body', '')
            
            if not email_id:
                return {
                    'success': False,
                    'message': 'Email ID required for reply. Please specify which email to reply to.'
                }
            
            if not body:
                return {
                    'success': False,
                    'message': 'Reply body is required'
                }
            
            success = gmail_manager.reply_to_email(email_id, body)
            return {
                'success': success,
                'action': 'reply',
                'message': 'Reply sent successfully' if success else 'Failed to send reply'
            }
        
        elif intent == 'forward':
            email_id = intent_result.get('email_id')
            to_email = intent_result.get('to_email')
            body = intent_result.get('body', '')
            
            if not email_id:
                return {
                    'success': False,
                    'message': 'Email ID required for forward. Please specify which email to forward.'
                }
            
            if not to_email:
                return {
                    'success': False,
                    'message': 'Recipient email required for forward'
                }
            
            success = gmail_manager.forward_email(email_id, to_email, body)
            return {
                'success': success,
                'action': 'forward',
                'message': 'Email forwarded successfully' if success else 'Failed to forward email'
            }
        
        else:
            return {
                'success': False,
                'message': f'Unknown intent: {intent}'
            }
    
    except Exception as e:
        error_msg = str(e)
        print(f"Execute command error: {error_msg}")
        return {
            'success': False,
            'message': f'Error executing command: {error_msg}'
        }

if __name__ == '__main__':
    print("=" * 60)
    print("🚀 Voice Email ML API Server Starting...")
    print("=" * 60)
    print("\n📡 API Endpoints:")
    print("   GET  /api/health - Health check")
    print("   POST /api/init - Initialize Gmail connection")
    print("   POST /api/process-command - Process text command")
    print("   POST /api/process-voice - Process voice command")
    print("   POST /api/list-emails - List emails")
    print("   GET  /api/get-commands - Get available commands")
    print("\n🌐 Frontend: http://localhost:5000")
    print("📱 Mobile Access: http://<your-ip>:5000")
    print("   (Find your IP with: ipconfig on Windows, ifconfig on Mac/Linux)")
    print("=" * 60)
    
    # Get port from environment variable or default to 5000
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_ENV') != 'production'
    
    print(f"\n🔒 Security: {'ENABLED' if SECURITY_ENABLED else 'DISABLED'}")
    print(f"🌍 Environment: {'Production' if not debug else 'Development'}")
    print(f"🚀 Starting server on port {port}...\n")
    
    app.run(debug=debug, port=port, host='0.0.0.0')
