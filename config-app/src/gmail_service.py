#!/usr/bin/env python3
"""
Gmail Service - OAuth and email fetching for e-reader
Uses Google Gmail API to fetch recent emails
"""

import os
import json
import base64
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass
from typing import List, Optional

# Google API imports
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Scopes - read-only access to Gmail and Calendar
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/calendar.readonly'
]

# Paths
CREDENTIALS_FILE = Path(__file__).parent.parent / "credentials.json"
TOKEN_FILE = Path(__file__).parent.parent / "token.json"


@dataclass
class Email:
    """Represents an email message."""
    id: str
    subject: str
    sender: str
    sender_email: str
    snippet: str
    date: str
    is_unread: bool

    def to_dict(self):
        return {
            "id": self.id,
            "subject": self.subject,
            "sender": self.sender,
            "sender_email": self.sender_email,
            "snippet": self.snippet,
            "date": self.date,
            "is_unread": self.is_unread
        }


class GmailService:
    """Handles Gmail OAuth and email fetching."""

    def __init__(self):
        self.creds = None
        self.service = None
        self._load_credentials()

    def _load_credentials(self):
        """Load saved credentials if they exist."""
        if TOKEN_FILE.exists():
            try:
                self.creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
            except Exception as e:
                print(f"Error loading token: {e}")
                self.creds = None

    def is_authenticated(self) -> bool:
        """Check if we have valid credentials."""
        if not self.creds:
            return False
        if self.creds.expired and self.creds.refresh_token:
            try:
                self.creds.refresh(Request())
                self._save_credentials()
                return True
            except Exception:
                return False
        return self.creds.valid

    def _save_credentials(self):
        """Save credentials to file."""
        if self.creds:
            with open(TOKEN_FILE, 'w') as f:
                f.write(self.creds.to_json())

    def get_auth_url(self) -> str:
        """Get the OAuth authorization URL."""
        if not CREDENTIALS_FILE.exists():
            raise FileNotFoundError(f"credentials.json not found at {CREDENTIALS_FILE}")

        flow = InstalledAppFlow.from_client_secrets_file(
            str(CREDENTIALS_FILE),
            SCOPES,
            redirect_uri='urn:ietf:wg:oauth:2.0:oob'  # Manual code entry
        )

        auth_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )

        return auth_url

    def authenticate_with_code(self, auth_code: str) -> bool:
        """Complete OAuth flow with authorization code."""
        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE),
                SCOPES,
                redirect_uri='urn:ietf:wg:oauth:2.0:oob'
            )

            flow.fetch_token(code=auth_code)
            self.creds = flow.credentials
            self._save_credentials()
            return True
        except Exception as e:
            print(f"Auth error: {e}")
            return False

    def disconnect(self):
        """Remove saved credentials."""
        if TOKEN_FILE.exists():
            TOKEN_FILE.unlink()
        self.creds = None
        self.service = None

    def _get_service(self):
        """Get or create Gmail API service."""
        if not self.is_authenticated():
            raise Exception("Not authenticated")

        if not self.service:
            self.service = build('gmail', 'v1', credentials=self.creds)

        return self.service

    def fetch_emails(self, max_results: int = 10, unread_only: bool = False) -> List[Email]:
        """Fetch recent emails from inbox."""
        service = self._get_service()

        # Build query
        query = 'in:inbox'
        if unread_only:
            query += ' is:unread'

        # Get message list
        results = service.users().messages().list(
            userId='me',
            q=query,
            maxResults=max_results
        ).execute()

        messages = results.get('messages', [])
        emails = []

        for msg in messages:
            email = self._get_email_details(service, msg['id'])
            if email:
                emails.append(email)

        return emails

    def _get_email_details(self, service, msg_id: str) -> Optional[Email]:
        """Get details for a single email."""
        try:
            msg = service.users().messages().get(
                userId='me',
                id=msg_id,
                format='metadata',
                metadataHeaders=['From', 'Subject', 'Date']
            ).execute()

            headers = {h['name']: h['value'] for h in msg.get('payload', {}).get('headers', [])}

            # Parse sender
            from_header = headers.get('From', 'Unknown')
            if '<' in from_header:
                sender = from_header.split('<')[0].strip().strip('"')
                sender_email = from_header.split('<')[1].rstrip('>')
            else:
                sender = from_header
                sender_email = from_header

            # Parse date
            date_str = headers.get('Date', '')
            try:
                # Simplified date parsing
                if date_str:
                    # Remove timezone info for simple parsing
                    date_parts = date_str.split()
                    if len(date_parts) >= 4:
                        date_str = f"{date_parts[1]} {date_parts[2]} {date_parts[3]}"
                    else:
                        date_str = date_str[:20]
            except:
                date_str = "Unknown"

            # Check if unread
            is_unread = 'UNREAD' in msg.get('labelIds', [])

            return Email(
                id=msg_id,
                subject=headers.get('Subject', '(No Subject)'),
                sender=sender,
                sender_email=sender_email,
                snippet=msg.get('snippet', ''),
                date=date_str,
                is_unread=is_unread
            )
        except Exception as e:
            print(f"Error fetching email {msg_id}: {e}")
            return None

    def get_unread_count(self) -> int:
        """Get count of unread emails in inbox."""
        try:
            service = self._get_service()
            results = service.users().messages().list(
                userId='me',
                q='in:inbox is:unread',
                maxResults=1
            ).execute()
            return results.get('resultSizeEstimate', 0)
        except:
            return 0


# Singleton instance
_gmail_service = None

def get_gmail_service() -> GmailService:
    """Get singleton Gmail service instance."""
    global _gmail_service
    if _gmail_service is None:
        _gmail_service = GmailService()
    return _gmail_service


if __name__ == "__main__":
    # Test the service
    gmail = get_gmail_service()

    if not gmail.is_authenticated():
        print("Not authenticated. Getting auth URL...")
        url = gmail.get_auth_url()
        print(f"\nOpen this URL in your browser:\n{url}\n")
        code = input("Enter the authorization code: ").strip()

        if gmail.authenticate_with_code(code):
            print("Authentication successful!")
        else:
            print("Authentication failed!")
            exit(1)

    print("\nFetching emails...")
    emails = gmail.fetch_emails(max_results=5)

    for email in emails:
        unread = "[NEW] " if email.is_unread else ""
        print(f"\n{unread}{email.subject}")
        print(f"  From: {email.sender}")
        print(f"  Date: {email.date}")
        print(f"  Preview: {email.snippet[:60]}...")
