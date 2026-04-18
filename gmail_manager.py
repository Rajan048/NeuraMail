"""
Gmail API Manager
Handles all Gmail API operations including listing, deleting, starring, and composing emails.
"""

import os
import base64
import re
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from datetime import datetime, timedelta

console = Console()

# Gmail API scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.modify', 
          'https://www.googleapis.com/auth/gmail.send',
          'https://www.googleapis.com/auth/gmail.compose']


class GmailManager:
    """Manages Gmail API operations."""
    
    def __init__(self, credentials_file='credentials.json', token_file='token.json'):
        """
        Initialize Gmail Manager with OAuth credentials.
        
        Args:
            credentials_file: Path to OAuth credentials JSON file, or 'env' to load from GOOGLE_CREDENTIALS env var
            token_file: Path to store/load OAuth token (unique per user)
        """
        # Check if credentials should be loaded from environment variable (for cloud deployment)
        if credentials_file == 'env' or os.environ.get('GOOGLE_CREDENTIALS'):
            # Load credentials from environment variable
            creds_json = os.environ.get('GOOGLE_CREDENTIALS')
            if creds_json:
                import tempfile
                import json
                # Create temporary file for credentials
                temp_creds = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
                temp_creds.write(creds_json)
                temp_creds.close()
                self.credentials_file = temp_creds.name
                self._temp_creds_file = True
            else:
                self.credentials_file = 'credentials.json'
                self._temp_creds_file = False
        else:
            self.credentials_file = credentials_file
            self._temp_creds_file = False
        
        self.token_file = token_file
        self.service = None
        self.creds = None
        # Authentication is called manually when needed
    
    def _authenticate(self):
        """Authenticate and build Gmail service."""
        if self.service is not None:
            return  # Already authenticated
        
        creds = None
        
        # Check for credentials file (try both names)
        if not os.path.exists(self.credentials_file):
            # Try alternative filename
            alt_file = 'credential.json' if self.credentials_file == 'credentials.json' else 'credentials.json'
            if os.path.exists(alt_file):
                console.print(f"[yellow]⚠️  Found {alt_file}, using it instead of {self.credentials_file}[/yellow]")
                self.credentials_file = alt_file
        
        # Load existing token if available
        if os.path.exists(self.token_file):
            try:
                creds = Credentials.from_authorized_user_file(self.token_file, SCOPES)
            except Exception as e:
                console.print(f"[yellow]⚠️  Token file exists but invalid. Re-authenticating...[/yellow]")
        
        # If no valid credentials, authenticate
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                console.print("[cyan]🔄 Refreshing access token...[/cyan]")
                creds.refresh(Request())
            else:
                if not os.path.exists(self.credentials_file):
                    # Check if temp creds file exists (from env var)
                    if hasattr(self, '_temp_creds_file') and self._temp_creds_file:
                        # Temp file should exist, continue
                        pass
                    else:
                        console.print(f"[red]❌ Error: {self.credentials_file} not found![/red]")
                        console.print("[yellow]Please download OAuth credentials from Google Cloud Console.[/yellow]")
                        console.print("[yellow]Looking for: credentials.json or credential.json[/yellow]")
                        console.print("[yellow]Or set GOOGLE_CREDENTIALS environment variable for cloud deployment.[/yellow]")
                        raise FileNotFoundError(f"{self.credentials_file} not found")
                
                console.print("[cyan]🔐 Starting OAuth flow...[/cyan]")
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_file, SCOPES)
                console.print("[yellow]⚠️  IMPORTANT: Please grant ALL permissions when prompted (especially Gmail modify/delete)[/yellow]")
                console.print("[yellow]Browser will open automatically. If it doesn't, check the URL below:[/yellow]")
                try:
                    # Force consent screen to show all permissions
                    creds = flow.run_local_server(port=8080, open_browser=True, prompt='consent')
                except Exception as e:
                    console.print(f"[red]OAuth Server Exception: {e}[/red]")
                    console.print(f"[yellow]⚠️  Browser didn't open automatically. Trying alternative method...[/yellow]")
                    # Get authorization URL manually
                    auth_url, _ = flow.authorization_url(prompt='consent')
                    console.print(f"\n[bold cyan]Please open this URL in your browser:[/bold cyan]")
                    console.print(f"[cyan]{auth_url}[/cyan]\n")
                    console.print("[yellow]After authorization, paste the code you receive here:[/yellow]")
                    code = input("Enter authorization code: ").strip()
                    flow.fetch_token(code=code)
                    creds = flow.credentials
            
            # Save credentials for next run
            with open(self.token_file, 'w') as token:
                token.write(creds.to_json())
            console.print("[green]✅ Authentication successful![/green]")
        
        # Build Gmail service
        try:
            self.service = build('gmail', 'v1', credentials=creds)
            console.print("[green]📧 Gmail API service initialized[/green]")
        except HttpError as error:
            console.print(f"[red]❌ Gmail API error: {error}[/red]")
            raise
    
    def list_emails(self, query='', max_results=50, label='', company_name=None, date=None):
        """
        List emails based on query, label, company name, and/or date.
        
        Args:
            query: Gmail search query (e.g., 'is:unread', 'category:promotions')
            max_results: Maximum number of emails to return
            label: Specific label to filter (e.g., 'UNREAD', 'INBOX', 'STARRED')
            company_name: Company/sender name to filter by (e.g., 'Google', 'LinkedIn')
            date: Date to filter by in format 'YYYY/MM/DD' or 'YYYY-MM-DD'
        
        Returns:
            List of email dictionaries with id, subject, sender, snippet
        """
        try:
            console.print(f"[cyan]📬 Fetching emails... (query: '{query}', label: '{label}')[/cyan]")
            
            # Build query parameters - use labelIds for inbox (more reliable)
            list_params = {
                'userId': 'me',
                'maxResults': max_results
            }
            
            search_query = query
            use_inbox_label = False
            
            # Add company name filter if provided
            if company_name:
                # Use Gmail's from: operator to search by sender name
                company_filter = f'from:{company_name}'
                if search_query:
                    search_query = f"{search_query} {company_filter}"
                else:
                    search_query = company_filter
                console.print(f"[cyan]🏢 Filtering by company: {company_name}[/cyan]")
            
            # Add date filter if provided
            if date:
                try:
                    # Parse date and create Gmail date query
                    # Gmail uses format: after:YYYY/MM/DD or newer_than:ND (N days)
                    if '/' in date:
                        date_parts = date.split('/')
                    elif '-' in date:
                        date_parts = date.split('-')
                    else:
                        date_parts = None
                    
                    if date_parts and len(date_parts) == 3:
                        year, month, day = date_parts[0], date_parts[1], date_parts[2]
                        # Handle 2-digit years
                        if len(year) == 2:
                            year = '20' + year
                        # Normalize to YYYY/MM/DD format for Gmail
                        gmail_date = f"{year}/{month.zfill(2)}/{day.zfill(2)}"
                        date_filter = f"after:{gmail_date}"
                        
                        # Also add before filter for next day to get only that specific date
                        try:
                            date_obj = datetime(int(year), int(month), int(day))
                            next_day = date_obj + timedelta(days=1)
                            next_day_str = next_day.strftime('%Y/%m/%d')
                            date_filter = f"after:{gmail_date} before:{next_day_str}"
                        except Exception as e:
                            # Fallback to just after: if date parsing fails
                            date_filter = f"after:{gmail_date}"
                            console.print(f"[yellow]⚠️  Could not calculate next day, using after: only[/yellow]")
                        
                        if search_query:
                            search_query = f"{search_query} {date_filter}"
                        else:
                            search_query = date_filter
                        console.print(f"[cyan]📅 Filtering by date: {date} (Gmail query: {date_filter})[/cyan]")
                except Exception as e:
                    console.print(f"[yellow]⚠️  Could not parse date '{date}': {e}[/yellow]")
            
            if label:
                if label.upper() == 'INBOX':
                    use_inbox_label = True
                    search_query = query if query else ""
                elif label.upper() == 'UNREAD':
                    use_inbox_label = True
                    search_query = "is:unread" if not query else f"{query} is:unread"
                elif label.upper() == 'STARRED':
                    search_query = f"{query} is:starred" if query else "is:starred"
                elif label.upper() == 'PROMOTIONS':
                    search_query = f"{query} category:promotions" if query else "category:promotions"
                elif label.upper() == 'SOCIAL':
                    search_query = f"{query} category:social" if query else "category:social"
                elif label.upper() == 'IMPORTANT':
                    use_inbox_label = True
                    search_query = "is:important" if not query else f"{query} is:important"
                elif label.upper() == 'SENT':
                    list_params['labelIds'] = ['SENT']
                    search_query = query if query else ""
                elif label.upper() == 'DRAFTS':
                    list_params['labelIds'] = ['DRAFT']
                    search_query = query if query else ""
                elif label.upper() == 'SPAM':
                    list_params['labelIds'] = ['SPAM']
                    search_query = query if query else ""
                elif label.upper() == 'TRASH':
                    list_params['labelIds'] = ['TRASH']
                    search_query = query if query else ""
            
            # If no label specified, default to inbox
            if not label:
                use_inbox_label = True
            
            # Use labelIds for inbox (this is the proper way)
            if use_inbox_label:
                list_params['labelIds'] = ['INBOX']
            
            # Add query parameter ONLY if we have a non-empty query
            # Don't pass empty string as it can cause issues
            if search_query and search_query.strip():
                list_params['q'] = search_query.strip()
            
            # Debug: print what we're sending
            query_str = list_params.get('q', 'None')
            label_str = list_params.get('labelIds', 'None')
            console.print(f"[cyan]🔍 Gmail API - labelIds: {label_str}, q: '{query_str}'[/cyan]")
            
            # Get message list
            try:
                console.print(f"[cyan]📡 Calling Gmail API with: {list_params}[/cyan]")
                results = self.service.users().messages().list(**list_params).execute()
                console.print(f"[cyan]📥 API Response received: {type(results)}[/cyan]")
            except HttpError as error:
                console.print(f"[red]❌ Gmail API error: {error}[/red]")
                console.print(f"[red]Error details: {error.error_details if hasattr(error, 'error_details') else 'N/A'}[/red]")
                console.print(f"[red]Error status: {error.resp.status if hasattr(error, 'resp') else 'N/A'}[/red]")
                return []
            except Exception as e:
                console.print(f"[red]❌ Unexpected error: {e}[/red]")
                import traceback
                console.print(f"[red]{traceback.format_exc()}[/red]")
                return []
            
            messages = results.get('messages', [])
            result_size_estimate = results.get('resultSizeEstimate', 0)
            
            # Debug: show how many messages found
            console.print(f"[cyan]📊 Found {len(messages)} message(s) from API[/cyan]")
            console.print(f"[cyan]📊 Result size estimate: {result_size_estimate} (total matching emails)[/cyan]")
            
            if not messages:
                console.print(f"[yellow]📭 No emails found with labelIds={list_params.get('labelIds')} q='{search_query}'[/yellow]")
                # Try a simpler fallback - just inbox with no query
                if search_query:
                    console.print("[cyan]🔄 Trying fallback: inbox only (no query filter)[/cyan]")
                    try:
                        fallback_results = self.service.users().messages().list(
                            userId='me',
                            labelIds=['INBOX'],
                            maxResults=max_results
                        ).execute()
                        fallback_messages = fallback_results.get('messages', [])
                        if fallback_messages:
                            console.print(f"[green]✅ Found {len(fallback_messages)} email(s) in inbox (fallback)[/green]")
                            messages = fallback_messages
                        else:
                            console.print("[yellow]⚠️  No emails found even with inbox-only query. Your inbox might be empty or there's a permission issue.[/yellow]")
                            return []
                    except Exception as e:
                        console.print(f"[red]❌ Fallback query failed: {e}[/red]")
                        return []
                else:
                    return []
            
            # Fetch full message details
            email_list = []
            console.print(f"[cyan]📧 Fetching details for {len(messages)} message(s)...[/cyan]")
            
            # Fetch email details sequentially with retry logic to avoid SSL errors
            # Gmail API service object is not fully thread-safe, so sequential is safer
            import time
            
            def fetch_email_with_retry(msg_id, max_retries=3):
                """Fetch email details with retry logic for SSL errors"""
                for attempt in range(max_retries):
                    try:
                        message = self.service.users().messages().get(
                            userId='me',
                            id=msg_id,
                            format='metadata',
                            metadataHeaders=['From', 'Subject', 'Date']
                        ).execute()
                        
                        headers = message['payload'].get('headers', [])
                        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
                        sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
                        date = next((h['value'] for h in headers if h['name'] == 'Date'), '')
                        snippet = message.get('snippet', '')
                        
                        # Get internalDate for proper sorting (timestamp in milliseconds)
                        internal_date = message.get('internalDate', 0)
                        try:
                            internal_date = int(internal_date) if internal_date else 0
                        except:
                            internal_date = 0
                        
                        return {
                            'id': msg_id,
                            'subject': subject,
                            'sender': sender,
                            'date': date,
                            'snippet': snippet,
                            'internalDate': internal_date
                        }
                    except Exception as e:
                        error_str = str(e)
                        # Check if it's an SSL error
                        if 'SSL' in error_str or 'WRONG_VERSION_NUMBER' in error_str:
                            if attempt < max_retries - 1:
                                # Wait before retry (exponential backoff)
                                wait_time = (attempt + 1) * 0.5
                                time.sleep(wait_time)
                                continue
                            else:
                                console.print(f"[red]⚠️  SSL error fetching message {msg_id} after {max_retries} attempts[/red]")
                                return None
                        else:
                            # Other errors, don't retry
                            console.print(f"[red]⚠️  Error fetching message {msg_id}: {e}[/red]")
                            return None
                return None
            
            # Fetch emails sequentially (safer for SSL, still reasonably fast)
            for idx, msg in enumerate(messages, 1):
                email_data = fetch_email_with_retry(msg['id'])
                if email_data:
                    email_list.append(email_data)
                
                # Show progress for large batches
                if len(messages) > 10 and idx % 10 == 0:
                    console.print(f"[cyan]  Progress: {idx}/{len(messages)} emails fetched...[/cyan]")
            
            # Sort by internalDate (most recent first) - Gmail API should already do this, but let's ensure
            email_list.sort(key=lambda x: x.get('internalDate', 0), reverse=True)
            
            # Remove internalDate from final result (not needed in response)
            for email in email_list:
                email.pop('internalDate', None)
            
            console.print(f"[green]✅ Successfully fetched {len(email_list)} email(s) (sorted by date, newest first)[/green]")
            return email_list
            
        except HttpError as error:
            console.print(f"[red]❌ Error listing emails: {error}[/red]")
            return []
    
    def display_emails(self, emails):
        """
        Display emails in a formatted table.
        
        Args:
            emails: List of email dictionaries
        """
        if not emails:
            console.print("[yellow]📭 No emails to display[/yellow]")
            return
        
        table = Table(title="📧 Your Emails", show_header=True, header_style="bold magenta")
        table.add_column("From", style="cyan", width=30)
        table.add_column("Subject", style="yellow", width=40)
        table.add_column("Preview", style="dim", width=50)
        
        for email in emails:
            sender = email['sender'].split('<')[0].strip() if '<' in email['sender'] else email['sender']
            subject = email['subject'][:40] + '...' if len(email['subject']) > 40 else email['subject']
            snippet = email['snippet'][:50] + '...' if len(email['snippet']) > 50 else email['snippet']
            
            table.add_row(sender, subject, snippet)
        
        console.print(table)
        console.print(f"[green]✅ Displayed {len(emails)} email(s)[/green]")
    
    def delete_emails(self, query='', label='', email_ids=None):
        """
        Delete emails matching query/label or by specific email IDs.
        
        Args:
            query: Gmail search query
            label: Label to filter (e.g., 'promotions')
            email_ids: List of specific email IDs to delete
        
        Returns:
            Number of emails deleted
        """
        try:
            console.print(f"[yellow]🗑️  Deleting emails...[/yellow]")
            
            if email_ids:
                messages = [{'id': email_id} for email_id in email_ids]
            else:
                # Build query
                search_query = query
                if label:
                    if label.upper() == 'PROMOTIONS':
                        search_query = f"{search_query} category:promotions" if search_query else "category:promotions"
                    elif label.upper() == 'SOCIAL':
                        search_query = f"{search_query} category:social" if search_query else "category:social"
                
                # Get message IDs
                results = self.service.users().messages().list(
                    userId='me',
                    q=search_query,
                    maxResults=500  # Gmail API limit
                ).execute()
                
                messages = results.get('messages', [])
            
            if not messages:
                console.print("[yellow]📭 No emails found to delete[/yellow]")
                return 0
            
            # Delete messages
            deleted_count = 0
            for msg in messages:
                try:
                    self.service.users().messages().delete(userId='me', id=msg['id']).execute()
                    deleted_count += 1
                except HttpError as error:
                    console.print(f"[red]⚠️  Error deleting message {msg['id']}: {error}[/red]")
            
            console.print(f"[green]✅ Deleted {deleted_count} email(s)[/green]")
            return deleted_count
            
        except HttpError as error:
            console.print(f"[red]❌ Error deleting emails: {error}[/red]")
            return 0
    
    def star_emails(self, query='', label='', email_ids=None):
        """
        Star emails matching query/label or by specific email IDs.
        
        Args:
            query: Gmail search query
            label: Label to filter
            email_ids: List of specific email IDs to star
        
        Returns:
            Number of emails starred
        """
        try:
            console.print(f"[yellow]⭐ Starring emails...[/yellow]")
            
            if email_ids:
                messages = [{'id': email_id} for email_id in email_ids]
            else:
                # Build query
                search_query = query
                if label:
                    if label.upper() == 'IMPORTANT':
                        search_query = f"{search_query} is:important" if search_query else "is:important"
                
                # Get message IDs
                results = self.service.users().messages().list(
                    userId='me',
                    q=search_query,
                    maxResults=100
                ).execute()
                
                messages = results.get('messages', [])
            
            if not messages:
                console.print("[yellow]📭 No emails found to star[/yellow]")
                return 0
            
            # Add STARRED label
            starred_count = 0
            for msg in messages:
                try:
                    self.service.users().messages().modify(
                        userId='me',
                        id=msg['id'],
                        body={'addLabelIds': ['STARRED']}
                    ).execute()
                    starred_count += 1
                except HttpError as error:
                    console.print(f"[red]⚠️  Error starring message {msg['id']}: {error}[/red]")
            
            console.print(f"[green]✅ Starred {starred_count} email(s)[/green]")
            return starred_count
            
        except HttpError as error:
            console.print(f"[red]❌ Error starring emails: {error}[/red]")
            return 0
    
    def compose_email(self, to_email, subject, body):
        """
        Compose and send an email.
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            body: Email body text
        
        Returns:
            True if sent successfully, False otherwise
        """
        try:
            console.print(f"[cyan]✉️  Composing email to {to_email}...[/cyan]")
            
            # Create message
            message = MIMEMultipart()
            message['to'] = to_email
            message['subject'] = subject
            message.attach(MIMEText(body, 'plain'))
            
            # Encode message
            raw_message = base64.urlsafe_b64encode(
                message.as_bytes()
            ).decode('utf-8')
            
            # Send message
            send_message = {
                'raw': raw_message
            }
            
            result = self.service.users().messages().send(
                userId='me',
                body=send_message
            ).execute()
            
            console.print(f"[green]✅ Email sent successfully! (Message ID: {result['id']})[/green]")
            return True
            
        except HttpError as error:
            console.print(f"[red]❌ Error sending email: {error}[/red]")
            return False
    
    def get_email_address(self):
        """Get the authenticated user's email address."""
        try:
            profile = self.service.users().getProfile(userId='me').execute()
            return profile.get('emailAddress', '')
        except HttpError as error:
            console.print(f"[red]❌ Error getting email address: {error}[/red]")
            return ''
    
    def test_connection(self):
        """Test Gmail API connection by trying to retrieve any emails."""
        try:
            console.print("[cyan]🧪 Testing Gmail API connection...[/cyan]")
            
            # Test 1: Try with labelIds only (no q parameter)
            console.print("[cyan]Test 1: Using labelIds=['INBOX'] only...[/cyan]")
            results1 = self.service.users().messages().list(
                userId='me',
                labelIds=['INBOX'],
                maxResults=10
            ).execute()
            messages1 = results1.get('messages', [])
            result_size1 = results1.get('resultSizeEstimate', 0)
            console.print(f"[cyan]Result: Found {len(messages1)} messages, estimate: {result_size1}[/cyan]")
            
            if messages1:
                console.print(f"[green]✅ Test 1 PASSED! Found {len(messages1)} email(s) using labelIds[/green]")
                return True
            
            # Test 2: Try with q='in:inbox'
            console.print("[cyan]Test 2: Using q='in:inbox'...[/cyan]")
            results2 = self.service.users().messages().list(
                userId='me',
                q='in:inbox',
                maxResults=10
            ).execute()
            messages2 = results2.get('messages', [])
            result_size2 = results2.get('resultSizeEstimate', 0)
            console.print(f"[cyan]Result: Found {len(messages2)} messages, estimate: {result_size2}[/cyan]")
            
            if messages2:
                console.print(f"[green]✅ Test 2 PASSED! Found {len(messages2)} email(s) using q parameter[/green]")
                return True
            
            # Test 3: Try without any filter
            console.print("[cyan]Test 3: No filter (all mail)...[/cyan]")
            results3 = self.service.users().messages().list(
                userId='me',
                maxResults=10
            ).execute()
            messages3 = results3.get('messages', [])
            result_size3 = results3.get('resultSizeEstimate', 0)
            console.print(f"[cyan]Result: Found {len(messages3)} messages, estimate: {result_size3}[/cyan]")
            
            if messages3:
                console.print(f"[green]✅ Test 3 PASSED! Found {len(messages3)} email(s) in all mail[/green]")
                return True
            else:
                console.print("[yellow]⚠️  All tests failed - No emails found. Check Gmail API permissions.[/yellow]")
                return False
                
        except HttpError as error:
            console.print(f"[red]❌ Gmail API test failed: {error}[/red]")
            console.print(f"[red]Error status: {error.resp.status if hasattr(error, 'resp') else 'N/A'}[/red]")
            return False
        except Exception as e:
            console.print(f"[red]❌ Test error: {e}[/red]")
            import traceback
            console.print(f"[red]{traceback.format_exc()}[/red]")
            return False
    
    def archive_emails(self, query='', label='', email_ids=None):
        """
        Archive emails (remove from inbox).
        
        Args:
            query: Gmail search query
            label: Label to filter
            email_ids: List of specific email IDs to archive
        
        Returns:
            Number of emails archived
        """
        try:
            console.print(f"[yellow]📦 Archiving emails...[/yellow]")
            
            if email_ids:
                messages = [{'id': email_id} for email_id in email_ids]
            else:
                # Build query
                search_query = query
                if label:
                    if label.upper() == 'PROMOTIONS':
                        search_query = f"{search_query} category:promotions" if search_query else "category:promotions"
                    elif label.upper() == 'SOCIAL':
                        search_query = f"{search_query} category:social" if search_query else "category:social"
                
                # Get message IDs
                results = self.service.users().messages().list(
                    userId='me',
                    q=search_query,
                    labelIds=['INBOX'],
                    maxResults=100
                ).execute()
                messages = results.get('messages', [])
            
            if not messages:
                console.print("[yellow]📭 No emails found to archive[/yellow]")
                return 0
            
            # Remove INBOX label (archives the email)
            archived_count = 0
            for msg in messages:
                try:
                    self.service.users().messages().modify(
                        userId='me',
                        id=msg['id'],
                        body={'removeLabelIds': ['INBOX']}
                    ).execute()
                    archived_count += 1
                except HttpError as error:
                    console.print(f"[red]⚠️  Error archiving message {msg['id']}: {error}[/red]")
            
            console.print(f"[green]✅ Archived {archived_count} email(s)[/green]")
            return archived_count
            
        except HttpError as error:
            console.print(f"[red]❌ Error archiving emails: {error}[/red]")
            return 0
    
    def mark_as_read(self, email_ids=None, query='', label=''):
        """
        Mark emails as read.
        
        Args:
            email_ids: List of email IDs to mark as read
            query: Gmail search query
            label: Label to filter
        
        Returns:
            Number of emails marked as read
        """
        try:
            console.print(f"[yellow]📖 Marking emails as read...[/yellow]")
            
            if email_ids:
                messages = [{'id': email_id} for email_id in email_ids]
            else:
                search_query = query
                if label:
                    if label.upper() == 'UNREAD':
                        search_query = "is:unread" if not search_query else f"{search_query} is:unread"
                
                results = self.service.users().messages().list(
                    userId='me',
                    q=search_query if search_query else "is:unread",
                    labelIds=['INBOX'],
                    maxResults=100
                ).execute()
                messages = results.get('messages', [])
            
            if not messages:
                console.print("[yellow]📭 No emails found to mark as read[/yellow]")
                return 0
            
            read_count = 0
            for msg in messages:
                try:
                    self.service.users().messages().modify(
                        userId='me',
                        id=msg['id'],
                        body={'removeLabelIds': ['UNREAD']}
                    ).execute()
                    read_count += 1
                except HttpError as error:
                    console.print(f"[red]⚠️  Error marking message {msg['id']} as read: {error}[/red]")
            
            console.print(f"[green]✅ Marked {read_count} email(s) as read[/green]")
            return read_count
            
        except HttpError as error:
            console.print(f"[red]❌ Error marking emails as read: {error}[/red]")
            return 0
    
    def mark_as_unread(self, email_ids=None, query='', label=''):
        """
        Mark emails as unread.
        
        Args:
            email_ids: List of email IDs to mark as unread
            query: Gmail search query
            label: Label to filter
        
        Returns:
            Number of emails marked as unread
        """
        try:
            console.print(f"[yellow]📬 Marking emails as unread...[/yellow]")
            
            if email_ids:
                messages = [{'id': email_id} for email_id in email_ids]
            else:
                search_query = query
                results = self.service.users().messages().list(
                    userId='me',
                    q=search_query if search_query else "",
                    labelIds=['INBOX'],
                    maxResults=100
                ).execute()
                messages = results.get('messages', [])
            
            if not messages:
                console.print("[yellow]📭 No emails found to mark as unread[/yellow]")
                return 0
            
            unread_count = 0
            for msg in messages:
                try:
                    self.service.users().messages().modify(
                        userId='me',
                        id=msg['id'],
                        body={'addLabelIds': ['UNREAD']}
                    ).execute()
                    unread_count += 1
                except HttpError as error:
                    console.print(f"[red]⚠️  Error marking message {msg['id']} as unread: {error}[/red]")
            
            console.print(f"[green]✅ Marked {unread_count} email(s) as unread[/green]")
            return unread_count
            
        except HttpError as error:
            console.print(f"[red]❌ Error marking emails as unread: {error}[/red]")
            return 0
    
    def reply_to_email(self, email_id, body):
        """
        Reply to an email.
        
        Args:
            email_id: ID of the email to reply to
            body: Reply message body
        
        Returns:
            True if sent successfully, False otherwise
        """
        try:
            console.print(f"[cyan]↩️  Replying to email {email_id}...[/cyan]")
            
            # Get the original message
            original = self.service.users().messages().get(
                userId='me',
                id=email_id,
                format='full'
            ).execute()
            
            # Extract headers
            headers = original['payload'].get('headers', [])
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'Re: No Subject')
            from_email = next((h['value'] for h in headers if h['name'] == 'From'), '')
            
            # Extract email address from From header
            from_match = re.search(r'<(.+)>', from_email)
            to_email = from_match.group(1) if from_match else from_email
            
            # Ensure subject starts with Re:
            if not subject.startswith('Re:'):
                subject = f"Re: {subject}"
            
            # Create reply message
            message = MIMEText(body)
            message['to'] = to_email
            message['subject'] = subject
            message['In-Reply-To'] = original['id']
            message['References'] = original['id']
            
            # Encode message
            raw_message = base64.urlsafe_b64encode(
                message.as_bytes()
            ).decode('utf-8')
            
            # Send reply
            send_message = {'raw': raw_message, 'threadId': original.get('threadId')}
            result = self.service.users().messages().send(
                userId='me',
                body=send_message
            ).execute()
            
            console.print(f"[green]✅ Reply sent successfully! (Message ID: {result['id']})[/green]")
            return True
            
        except HttpError as error:
            console.print(f"[red]❌ Error replying to email: {error}[/red]")
            return False
        except Exception as e:
            console.print(f"[red]❌ Error replying to email: {e}[/red]")
            return False
    
    def forward_email(self, email_id, to_email, body=''):
        """
        Forward an email.
        
        Args:
            email_id: ID of the email to forward
            to_email: Recipient email address
            body: Additional message body (optional)
        
        Returns:
            True if sent successfully, False otherwise
        """
        try:
            console.print(f"[cyan]↪️  Forwarding email {email_id} to {to_email}...[/cyan]")
            
            # Get the original message
            original = self.service.users().messages().get(
                userId='me',
                id=email_id,
                format='full'
            ).execute()
            
            # Extract headers
            headers = original['payload'].get('headers', [])
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            from_email = next((h['value'] for h in headers if h['name'] == 'From'), '')
            
            # Ensure subject starts with Fwd:
            if not subject.startswith('Fwd:'):
                subject = f"Fwd: {subject}"
            
            # Get email body/snippet
            snippet = original.get('snippet', '')
            
            # Create forward message
            forward_body = f"---------- Forwarded message ----------\n"
            forward_body += f"From: {from_email}\n"
            forward_body += f"Subject: {subject}\n\n"
            forward_body += f"{snippet}\n\n"
            if body:
                forward_body += f"{body}\n"
            
            message = MIMEText(forward_body)
            message['to'] = to_email
            message['subject'] = subject
            
            # Encode message
            raw_message = base64.urlsafe_b64encode(
                message.as_bytes()
            ).decode('utf-8')
            
            # Send forward
            send_message = {'raw': raw_message}
            result = self.service.users().messages().send(
                userId='me',
                body=send_message
            ).execute()
            
            console.print(f"[green]✅ Email forwarded successfully! (Message ID: {result['id']})[/green]")
            return True
            
        except HttpError as error:
            console.print(f"[red]❌ Error forwarding email: {error}[/red]")
            return False
        except Exception as e:
            console.print(f"[red]❌ Error forwarding email: {e}[/red]")
            return False

