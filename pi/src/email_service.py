#!/usr/bin/env python3
"""
Email Service for Pi - fetches emails from Gmail
"""

import os
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly"
]

# Paths relative to ereader directory
EREADER_DIR = Path(__file__).parent.parent
CREDENTIALS_FILE = EREADER_DIR / "credentials.json"
TOKEN_FILE = EREADER_DIR / "token.json"


@dataclass
class Email:
    """Represents an email for display."""
    subject: str
    sender: str
    date: str
    is_unread: bool

    def to_dict(self):
        return {
            "subject": self.subject,
            "sender": self.sender,
            "date": self.date,
            "is_unread": self.is_unread
        }


class EmailService:
    """Fetches emails from Gmail."""

    def __init__(self):
        self.creds = None
        self.service = None
        self._load_credentials()

    def _load_credentials(self):
        """Load saved credentials."""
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
        """Save refreshed credentials."""
        if self.creds:
            with open(TOKEN_FILE, "w") as f:
                f.write(self.creds.to_json())

    def _get_service(self):
        """Get Gmail API service."""
        if not self.is_authenticated():
            raise Exception("Not authenticated")
        if not self.service:
            self.service = build("gmail", "v1", credentials=self.creds)
        return self.service

    def fetch_emails(self, max_results: int = 10) -> List[Email]:
        """Fetch recent emails from inbox."""
        try:
            service = self._get_service()

            results = service.users().messages().list(
                userId="me",
                q="in:inbox category:primary",
                maxResults=max_results
            ).execute()

            messages = results.get("messages", [])
            emails = []

            for msg in messages:
                email = self._get_email_details(service, msg["id"])
                if email:
                    emails.append(email)

            return emails
        except Exception as e:
            print(f"Error fetching emails: {e}")
            return []

    def _get_email_details(self, service, msg_id: str) -> Optional[Email]:
        """Get details for a single email."""
        try:
            msg = service.users().messages().get(
                userId="me",
                id=msg_id,
                format="metadata",
                metadataHeaders=["From", "Subject", "Date"]
            ).execute()

            headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}

            # Parse sender - just get the name part
            from_header = headers.get("From", "Unknown")
            if "<" in from_header:
                sender = from_header.split("<")[0].strip().strip('"')
            else:
                sender = from_header

            # Truncate long sender names
            if len(sender) > 60:
                sender = sender[:57] + "..."

            # Parse date - simplify to "Dec 8" or "Dec 8, 2:30 PM"
            date_str = headers.get("Date", "")
            try:
                from email.utils import parsedate_to_datetime
                dt = parsedate_to_datetime(date_str)
                now = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()

                if dt.date() == now.date():
                    # Today - show time
                    date_display = dt.strftime("%I:%M %p").lstrip("0")
                elif (now - dt).days < 7:
                    # This week - show day and time
                    date_display = dt.strftime("%a %I:%M %p").lstrip("0")
                else:
                    # Older - show date
                    date_display = dt.strftime("%b %d")
            except:
                date_display = "Unknown"

            # Check if unread
            is_unread = "UNREAD" in msg.get("labelIds", [])

            # Get subject and truncate if needed
            subject = headers.get("Subject", "(No Subject)")
            if len(subject) > 120:
                subject = subject[:117] + "..."

            return Email(
                subject=subject,
                sender=sender,
                date=date_display,
                is_unread=is_unread
            )
        except Exception as e:
            print(f"Error fetching email {msg_id}: {e}")
            return None


# Singleton
_email_service = None

def get_email_service() -> EmailService:
    """Get singleton email service."""
    global _email_service
    if _email_service is None:
        _email_service = EmailService()
    return _email_service


if __name__ == "__main__":
    # Test
    service = get_email_service()
    if service.is_authenticated():
        print("Authenticated! Fetching emails...")
        emails = service.fetch_emails(5)
        for e in emails:
            unread = "[NEW] " if e.is_unread else ""
            print(f"{unread}{e.subject}")
            print(f"  From: {e.sender} | {e.date}")
    else:
        print("Not authenticated - check token.json")
