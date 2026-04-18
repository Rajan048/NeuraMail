"""
NLP Intent Detection Module
Extracts user intent and parameters from voice command text using rule-based + keyword matching.

Note: This implementation uses rule-based keyword matching for simplicity and reliability.
For more advanced NLP, you can enhance this with spaCy or transformers for better
context understanding and entity extraction.
"""

import re
from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
from rich.console import Console

console = Console()


class IntentDetector:
    """Detects user intent from natural language text."""
    
    def __init__(self):
        """Initialize intent detector with keyword patterns."""
        # Intent keywords
        # Note: 'important' removed from 'star' - it's a label, not an intent
        self.intent_keywords = {
            'show': ['show', 'display', 'list', 'fetch', 'get', 'read', 'see', 'view', 'so'],
            'delete': ['delete', 'remove', 'trash', 'clear', 'erase'],
            'star': ['star', 'mark', 'favorite', 'highlight'],
            'compose': ['compose', 'write', 'send', 'create', 'draft', 'email'],
            'archive': ['archive', 'move to archive'],
            'mark_read': ['mark as read', 'mark read', 'read', 'open'],
            'mark_unread': ['mark as unread', 'mark unread', 'unread'],
            'reply': ['reply', 'respond', 'answer'],
            'forward': ['forward', 'send forward']
        }
        
        # Label keywords
        self.label_keywords = {
            'unread': ['unread', 'new', 'unopened'],
            'promotions': ['promotion', 'promotional', 'promo', 'advertisement', 'ads', 'marketing'],
            'social': ['social', 'facebook', 'twitter', 'instagram', 'linkedin'],
            'starred': ['starred', 'star', 'favorite', 'favorites'],
            'important': ['important', 'priority', 'urgent'],
            'inbox': ['inbox', 'all emails', 'all'],
            'sent': ['sent', 'sent emails', 'outbox', 'outgoing'],
            'drafts': ['draft', 'drafts', 'unsent'],
            'spam': ['spam', 'junk'],
            'trash': ['trash', 'deleted', 'bin']
        }
        
        # Email extraction patterns
        self.email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    
    def detect_intent(self, text: str) -> Dict[str, any]:
        """
        Detect intent and extract parameters from text.
        
        Args:
            text: User's voice command text
        
        Returns:
            Dictionary with 'intent', 'label', 'query', 'to_email', 'subject', 'body'
        """
        text_lower = text.lower().strip()
        
        result = {
            'intent': None,
            'label': None,
            'query': '',
            'to_email': None,
            'subject': None,
            'body': None,
            'company_name': None,  # For company-based search
            'date': None,  # For date-based search
            'max_results': None  # For limiting results (e.g., "top 5")
        }
        
        # Detect intent - prioritize 'show' when email-related words are present
        # Check for 'show' intent first if email-related words are present
        has_email_words = any(word in text_lower for word in ['email', 'emails', 'mail', 'message', 'messages', 'important', 'unread', 'inbox'])
        
        if has_email_words:
            # If email-related words present, prioritize 'show' intent
            if any(keyword in text_lower for keyword in self.intent_keywords['show']):
                result['intent'] = 'show'
            elif any(keyword in text_lower for keyword in self.intent_keywords['delete']):
                result['intent'] = 'delete'
            elif any(keyword in text_lower for keyword in self.intent_keywords['star']):
                result['intent'] = 'star'
            elif any(keyword in text_lower for keyword in self.intent_keywords['compose']):
                result['intent'] = 'compose'
        else:
            # Normal detection if no email-related words
            for intent, keywords in self.intent_keywords.items():
                if any(keyword in text_lower for keyword in keywords):
                    result['intent'] = intent
                    break
        
        # Default to 'show' if no intent detected but email-related words are present
        if not result['intent'] and has_email_words:
            result['intent'] = 'show'
        
        # Detect label
        for label, keywords in self.label_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                result['label'] = label
                break
        
        # Extract email address if present
        email_match = re.search(self.email_pattern, text)
        if email_match:
            result['to_email'] = email_match.group(0)
        
        # Special handling for compose intent
        if result['intent'] == 'compose':
            result = self._extract_compose_params(text, result)
        
        # Extract company name, date, and max_results for show/delete/star operations
        if result['intent'] in ['show', 'delete', 'star', 'archive', 'mark_read', 'mark_unread']:
            result = self._extract_query_params(text, result)
            result = self._extract_company_name(text, result)
            result = self._extract_date(text, result)
            result = self._extract_max_results(text, result)
        
        # Extract reply/forward parameters
        if result['intent'] in ['reply', 'forward']:
            result = self._extract_reply_params(text, result)
        
        return result
    
    def _extract_compose_params(self, text: str, result: Dict) -> Dict:
        """
        Extract compose email parameters (to, subject, body).
        
        Args:
            text: Original text
            result: Current result dictionary
        
        Returns:
            Updated result dictionary
        """
        text_lower = text.lower()
        
        # Extract recipient
        # Patterns: "to [name/email]", "email [name/email]", "send to [name/email]"
        to_patterns = [
            r'to\s+([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})',
            r'email\s+([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})',
            r'send\s+to\s+([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})',
            r'compose\s+to\s+([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})'
        ]
        
        for pattern in to_patterns:
            match = re.search(pattern, text_lower)
            if match:
                result['to_email'] = match.group(1)
                break
        
        # Extract subject (look for "subject:", "about:", "regarding:")
        subject_patterns = [
            r'subject[:\s]+(.+?)(?:body|content|message|$)',
            r'about[:\s]+(.+?)(?:body|content|message|$)',
            r'regarding[:\s]+(.+?)(?:body|content|message|$)',
            r'titled[:\s]+(.+?)(?:body|content|message|$)'
        ]
        
        for pattern in subject_patterns:
            match = re.search(pattern, text_lower, re.IGNORECASE)
            if match:
                result['subject'] = match.group(1).strip()
                break
        
        # Extract body (look for "body:", "content:", "message:", or text after subject)
        body_patterns = [
            r'body[:\s]+(.+?)$',
            r'content[:\s]+(.+?)$',
            r'message[:\s]+(.+?)$',
            r'saying[:\s]+(.+?)$'
        ]
        
        for pattern in body_patterns:
            match = re.search(pattern, text_lower, re.IGNORECASE)
            if match:
                result['body'] = match.group(1).strip()
                break
        
        # If no explicit body found, try to extract text after "that says" or "saying"
        if not result['body']:
            saying_match = re.search(r'(?:that says|saying|with message)[:\s]+(.+?)$', text_lower)
            if saying_match:
                result['body'] = saying_match.group(1).strip()
        
        return result
    
    def _extract_query_params(self, text: str, result: Dict) -> Dict:
        """
        Extract query parameters for show/delete/star operations.
        
        Args:
            text: Original text
            result: Current result dictionary
        
        Returns:
            Updated result dictionary
        """
        # If label is already detected, use it
        if result['label']:
            return result
        
        # Look for quantity indicators
        quantity_patterns = {
            'all': ['all', 'every'],
            'recent': ['recent', 'latest', 'newest'],
            'old': ['old', 'older']
        }
        
        text_lower = text.lower()
        for quantity, keywords in quantity_patterns.items():
            if any(keyword in text_lower for keyword in keywords):
                result['query'] = quantity
                break
        
        return result
    
    def _extract_company_name(self, text: str, result: Dict) -> Dict:
        """
        Extract company name from text.
        Patterns: "from [company]", "emails from [company]", "[company] emails"
        
        Args:
            text: Original text
            result: Current result dictionary
        
        Returns:
            Updated result dictionary with company_name
        """
        text_lower = text.lower()
        
        # Common patterns for company extraction
        company_patterns = [
            r'(?:emails?\s+)?from\s+([a-z0-9\s&]+?)(?:\s+emails?|\s+mail|\s+message|$)',
            r'([a-z0-9\s&]+?)\s+emails?',
            r'([a-z0-9\s&]+?)\s+mail',
            r'show\s+([a-z0-9\s&]+?)(?:\s+emails?|\s+mail|$)',
            r'display\s+([a-z0-9\s&]+?)(?:\s+emails?|\s+mail|$)',
            r'get\s+([a-z0-9\s&]+?)(?:\s+emails?|\s+mail|$)',
        ]
        
        # Exclude common words that shouldn't be treated as company names
        exclude_words = ['unread', 'read', 'important', 'starred', 'promotional', 
                        'promotions', 'social', 'inbox', 'all', 'new', 'old', 
                        'recent', 'latest', 'today', 'yesterday', 'tomorrow',
                        'show', 'display', 'get', 'list', 'fetch', 'from', 'emails', 'email']
        
        for pattern in company_patterns:
            match = re.search(pattern, text_lower)
            if match:
                potential_company = match.group(1).strip()
                # Clean up the company name
                potential_company = re.sub(r'\s+(emails?|mail|message|from|show|display|get|list)', '', potential_company, flags=re.IGNORECASE)
                potential_company = potential_company.strip()
                
                # Check if it's not an excluded word and has reasonable length
                if potential_company and len(potential_company) > 1:
                    # Check if it's not a date or common word
                    if not any(excluded in potential_company.lower() for excluded in exclude_words):
                        # Check if it doesn't look like a date
                        if not re.match(r'^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$', potential_company):
                            result['company_name'] = potential_company
                            console.print(f"[cyan]🏢 Detected company name: {potential_company}[/cyan]")
                            break
        
        return result
    
    def _extract_date(self, text: str, result: Dict) -> Dict:
        """
        Extract date from text.
        Patterns: "from [date]", "on [date]", "today", "yesterday", "[date] emails"
        
        Args:
            text: Original text
            result: Current result dictionary
        
        Returns:
            Updated result dictionary with date
        """
        text_lower = text.lower()
        today = datetime.now()
        
        # Check for relative dates first
        if 'today' in text_lower:
            result['date'] = today.strftime('%Y/%m/%d')
            console.print(f"[cyan]📅 Detected date: today ({result['date']})[/cyan]")
            return result
        
        if 'yesterday' in text_lower:
            yesterday = today - timedelta(days=1)
            result['date'] = yesterday.strftime('%Y/%m/%d')
            console.print(f"[cyan]📅 Detected date: yesterday ({result['date']})[/cyan]")
            return result
        
        if 'tomorrow' in text_lower:
            tomorrow = today + timedelta(days=1)
            result['date'] = tomorrow.strftime('%Y/%m/%d')
            console.print(f"[cyan]📅 Detected date: tomorrow ({result['date']})[/cyan]")
            return result
        
        # Check for "last week", "this week", etc.
        if 'last week' in text_lower:
            last_week = today - timedelta(weeks=1)
            result['date'] = last_week.strftime('%Y/%m/%d')
            console.print(f"[cyan]📅 Detected date: last week ({result['date']})[/cyan]")
            return result
        
        if 'this week' in text_lower:
            # Start of this week (Monday)
            days_since_monday = today.weekday()
            this_week = today - timedelta(days=days_since_monday)
            result['date'] = this_week.strftime('%Y/%m/%d')
            console.print(f"[cyan]📅 Detected date: this week ({result['date']})[/cyan]")
            return result
        
        # Check for explicit date patterns
        date_patterns = [
            r'(?:from|on|dated?|date)\s+(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',  # DD/MM/YYYY or DD-MM-YYYY
            r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})(?:\s+emails?|\s+mail|$)',  # Date at start/end
            r'(\d{4}[/-]\d{1,2}[/-]\d{1,2})',  # YYYY/MM/DD or YYYY-MM-DD
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text_lower)
            if match:
                date_str = match.group(1)
                # Try to parse and normalize the date
                try:
                    # Try different date formats (try DD/MM/YYYY first, then YYYY/MM/DD)
                    date_formats = [
                        ('%d/%m/%Y', '/'), ('%d-%m-%Y', '-'),  # DD/MM/YYYY
                        ('%d/%m/%y', '/'), ('%d-%m-%y', '-'),  # DD/MM/YY
                        ('%Y/%m/%d', '/'), ('%Y-%m-%d', '-'),  # YYYY/MM/DD
                    ]
                    
                    for fmt, sep in date_formats:
                        try:
                            parsed_date = datetime.strptime(date_str, fmt)
                            result['date'] = parsed_date.strftime('%Y/%m/%d')
                            console.print(f"[cyan]📅 Detected date: {result['date']}[/cyan]")
                            return result
                        except ValueError:
                            continue
                except Exception as e:
                    console.print(f"[yellow]  Could not parse date: {date_str}[/yellow]")
                    continue
        
        return result
    
    def _extract_max_results(self, text: str, result: Dict) -> Dict:
        """
        Extract max results limit from text.
        Patterns: "top 5", "top 10", "first 5", "limit 10", "show 5 emails"
        
        Args:
            text: Original text
            result: Current result dictionary
        
        Returns:
            Updated result dictionary with max_results
        """
        text_lower = text.lower()
        
        # Patterns for extracting number
        patterns = [
            r'top\s+(\d+)',  # "top 5", "top 10"
            r'first\s+(\d+)',  # "first 5"
            r'limit\s+(\d+)',  # "limit 10"
            r'show\s+(\d+)\s+emails?',  # "show 5 emails"
            r'get\s+(\d+)\s+emails?',  # "get 5 emails"
            r'(\d+)\s+emails?',  # "5 emails" (if near show/get)
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text_lower)
            if match:
                try:
                    num = int(match.group(1))
                    if 1 <= num <= 100:  # Reasonable limit
                        result['max_results'] = num
                        console.print(f"[cyan]📊 Detected limit: top {num} emails[/cyan]")
                        return result
                except ValueError:
                    continue
        
        return result
    
    def _extract_reply_params(self, text: str, result: Dict) -> Dict:
        """
        Extract reply/forward parameters from text.
        
        Args:
            text: Original text
            result: Current result dictionary
        
        Returns:
            Updated result dictionary with reply/forward parameters
        """
        text_lower = text.lower()
        
        # Extract email ID if mentioned (for reply/forward to specific email)
        # Patterns: "reply to email", "forward email", "reply email id"
        email_id_patterns = [
            r'email\s+id[:\s]+([a-zA-Z0-9]+)',
            r'id[:\s]+([a-zA-Z0-9]+)',
            r'message\s+id[:\s]+([a-zA-Z0-9]+)'
        ]
        
        for pattern in email_id_patterns:
            match = re.search(pattern, text_lower)
            if match:
                result['email_id'] = match.group(1)
                break
        
        # Extract reply body if present
        body_patterns = [
            r'reply[:\s]+(.+?)(?:forward|$)',
            r'respond[:\s]+(.+?)(?:forward|$)',
            r'answer[:\s]+(.+?)(?:forward|$)',
            r'saying[:\s]+(.+?)$',
            r'with[:\s]+(.+?)$'
        ]
        
        for pattern in body_patterns:
            match = re.search(pattern, text_lower)
            if match:
                result['body'] = match.group(1).strip()
                break
        
        return result
    
    def format_intent_result(self, result: Dict) -> str:
        """
        Format intent detection result for display.
        
        Args:
            result: Intent detection result dictionary
        
        Returns:
            Formatted string
        """
        intent = result.get('intent', 'unknown')
        label = result.get('label', 'none')
        
        output = f"Intent: {intent.upper()}"
        if label:
            output += f" | Label: {label.upper()}"
        if result.get('company_name'):
            output += f" | Company: {result['company_name']}"
        if result.get('date'):
            output += f" | Date: {result['date']}"
        if result.get('to_email'):
            output += f" | To: {result['to_email']}"
        if result.get('subject'):
            output += f" | Subject: {result['subject'][:30]}..."
        
        return output

