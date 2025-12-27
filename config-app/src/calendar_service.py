#!/usr/bin/env python3
"""
Calendar Service - Google Calendar API for e-reader config app
Fetches today's calendar events using Google Calendar API
"""

import os
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime, timedelta

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Use the same scopes as gmail_service
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/calendar.readonly'
]

# Paths - same as gmail_service
CREDENTIALS_FILE = Path(__file__).parent.parent / "credentials.json"
TOKEN_FILE = Path(__file__).parent.parent / "token.json"


@dataclass
class CalendarEvent:
    """Represents a calendar event."""
    id: str
    title: str
    start_time: str  # Formatted time string like "9:00 AM" or "All Day"
    end_time: str
    is_all_day: bool
    start_datetime: datetime  # For sorting
    location: Optional[str] = None
    description: Optional[str] = None

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "is_all_day": self.is_all_day,
            "location": self.location,
            "description": self.description
        }


class CalendarService:
    """Handles Google Calendar API interactions."""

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

    def _get_service(self):
        """Get or create Calendar API service."""
        if not self.is_authenticated():
            raise Exception("Not authenticated")

        if not self.service:
            self.service = build('calendar', 'v3', credentials=self.creds)

        return self.service

    def fetch_todays_events(self, timezone: str = "America/New_York") -> List[CalendarEvent]:
        """Fetch today's calendar events."""
        service = self._get_service()

        # Get today's date range in the specified timezone
        try:
            import pytz
            tz = pytz.timezone(timezone)
            now = datetime.now(tz)
            # Start of today in local timezone
            start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
            # End of today in local timezone
            end_of_day = now.replace(hour=23, minute=59, second=59, microsecond=999999)
            # Convert to ISO format with timezone offset
            time_min = start_of_day.isoformat()
            time_max = end_of_day.isoformat()
        except ImportError:
            # Fallback if pytz not available - use UTC
            from datetime import date
            today = date.today()
            time_min = f"{today.isoformat()}T00:00:00Z"
            time_max = f"{today.isoformat()}T23:59:59Z"

        # Fetch events
        events_result = service.events().list(
            calendarId='primary',
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy='startTime',
            timeZone=timezone  # Tell API to return times in this timezone
        ).execute()

        events = events_result.get('items', [])
        calendar_events = []

        for event in events:
            cal_event = self._parse_event(event, timezone)
            if cal_event:
                calendar_events.append(cal_event)

        # Sort by start time
        calendar_events.sort(key=lambda e: e.start_datetime)

        return calendar_events

    def _parse_event(self, event: dict, timezone: str = None) -> Optional[CalendarEvent]:
        """Parse a calendar event from API response."""
        try:
            import pytz
        except ImportError:
            pytz = None

        try:
            event_id = event.get('id', '')
            title = event.get('summary', '(No Title)')
            location = event.get('location')
            description = event.get('description')

            start = event.get('start', {})
            end = event.get('end', {})

            # Check if all-day event
            if 'date' in start:
                # All-day event
                is_all_day = True
                start_time = "All Day"
                end_time = ""
                # Parse date for sorting (make timezone-aware to match timed events)
                start_datetime = datetime.strptime(start['date'], '%Y-%m-%d')
                if pytz and timezone:
                    tz = pytz.timezone(timezone)
                    start_datetime = tz.localize(start_datetime)
            else:
                # Timed event
                is_all_day = False
                start_dt_str = start.get('dateTime', '')
                end_dt_str = end.get('dateTime', '')

                # Parse datetime
                start_datetime = datetime.fromisoformat(start_dt_str.replace('Z', '+00:00'))
                end_datetime = datetime.fromisoformat(end_dt_str.replace('Z', '+00:00'))

                # Convert to local timezone if available
                if pytz and timezone:
                    tz = pytz.timezone(timezone)
                    if start_datetime.tzinfo:
                        start_datetime = start_datetime.astimezone(tz)
                        end_datetime = end_datetime.astimezone(tz)

                # Format times
                start_time = start_datetime.strftime("%I:%M %p").lstrip("0")
                end_time = end_datetime.strftime("%I:%M %p").lstrip("0")

            return CalendarEvent(
                id=event_id,
                title=title,
                start_time=start_time,
                end_time=end_time,
                is_all_day=is_all_day,
                start_datetime=start_datetime,
                location=location,
                description=description
            )
        except Exception as e:
            print(f"Error parsing event: {e}")
            return None

    def get_upcoming_events(self, max_results: int = 10) -> List[CalendarEvent]:
        """Fetch upcoming calendar events."""
        try:
            import pytz
            tz = pytz.timezone("America/New_York")
            now = datetime.now(tz).isoformat()
        except ImportError:
            now = datetime.utcnow().isoformat() + 'Z'

        service = self._get_service()

        events_result = service.events().list(
            calendarId='primary',
            timeMin=now,
            maxResults=max_results,
            singleEvents=True,
            orderBy='startTime'
        ).execute()

        events = events_result.get('items', [])
        calendar_events = []

        for event in events:
            cal_event = self._parse_event(event, "America/New_York")
            if cal_event:
                calendar_events.append(cal_event)

        return calendar_events


# Singleton instance
_calendar_service = None

def get_calendar_service() -> CalendarService:
    """Get singleton Calendar service instance."""
    global _calendar_service
    if _calendar_service is None:
        _calendar_service = CalendarService()
    return _calendar_service


if __name__ == "__main__":
    # Test the service
    calendar = get_calendar_service()

    if not calendar.is_authenticated():
        print("Not authenticated - run Gmail OAuth first to get token with calendar scope")
    else:
        print("Authenticated! Fetching today's events...")
        events = calendar.fetch_todays_events()

        if not events:
            print("No events today")
        else:
            for event in events:
                print(f"\n{event.start_time}: {event.title}")
                if event.location:
                    print(f"  Location: {event.location}")
