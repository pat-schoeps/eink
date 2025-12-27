#!/usr/bin/env python3
"""
Calendar Service for Pi - fetches events from Google Calendar
"""

import os
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime, timedelta
import pytz

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Updated scopes - token should already have calendar access
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly"
]

# Paths relative to ereader directory
EREADER_DIR = Path(__file__).parent.parent
CREDENTIALS_FILE = EREADER_DIR / "credentials.json"
TOKEN_FILE = EREADER_DIR / "token.json"


@dataclass
class CalendarEvent:
    """Represents a calendar event for display."""
    title: str
    start_time: str  # Formatted time string like "9:00 AM" or "All Day"
    end_time: str    # Formatted time string
    is_all_day: bool
    start_datetime: datetime  # For sorting
    location: Optional[str] = None
    response_status: str = "accepted"  # accepted, declined, tentative, needsAction

    def to_dict(self):
        return {
            "title": self.title,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "is_all_day": self.is_all_day,
            "location": self.location
        }


class CalendarService:
    """Fetches events from Google Calendar."""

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
            except Exception as e:
                print(f"Error refreshing credentials: {e}")
                return False
        return self.creds.valid

    def _save_credentials(self):
        """Save refreshed credentials."""
        if self.creds:
            with open(TOKEN_FILE, "w") as f:
                f.write(self.creds.to_json())

    def _get_service(self):
        """Get Calendar API service."""
        if not self.is_authenticated():
            raise Exception("Not authenticated")
        if not self.service:
            self.service = build("calendar", "v3", credentials=self.creds)
        return self.service

    def fetch_todays_events(self, timezone: str = "America/New_York") -> List[CalendarEvent]:
        """Fetch all events happening today."""
        try:
            service = self._get_service()
            
            # Get start and end of today in the specified timezone
            tz = pytz.timezone(timezone)
            now = datetime.now(tz)
            
            # Start of day (midnight)
            start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
            # End of day (23:59:59)
            end_of_day = now.replace(hour=23, minute=59, second=59, microsecond=999999)
            
            # Convert to RFC3339 format for API
            time_min = start_of_day.isoformat()
            time_max = end_of_day.isoformat()
            
            print(f"Fetching events from {time_min} to {time_max}")
            
            # Fetch events
            events_result = service.events().list(
                calendarId="primary",
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime"
            ).execute()
            
            events = events_result.get("items", [])
            calendar_events = []
            
            for event in events:
                cal_event = self._parse_event(event, tz)
                if cal_event:
                    calendar_events.append(cal_event)
            
            # Sort by start time (all-day events first, then by time)
            calendar_events.sort(key=lambda e: (not e.is_all_day, e.start_datetime))
            
            return calendar_events
            
        except Exception as e:
            print(f"Error fetching calendar events: {e}")
            import traceback
            traceback.print_exc()
            return []

    def _parse_event(self, event: dict, tz) -> Optional[CalendarEvent]:
        """Parse a Google Calendar event into our format."""
        try:
            title = event.get("summary", "(No Title)")
            location = event.get("location")
            
            # Truncate long titles
            if len(title) > 50:
                title = title[:47] + "..."
            
            start = event.get("start", {})
            end = event.get("end", {})
            
            # Check if all-day event (has date instead of dateTime)
            # Get my response status from attendees
            response_status = "accepted"  # default if no attendees or not found
            for attendee in event.get("attendees", []):
                if attendee.get("self"):
                    response_status = attendee.get("responseStatus", "accepted")
                    break
            
            if "date" in start:
                # All-day event
                start_dt = datetime.strptime(start["date"], "%Y-%m-%d")
                start_dt = tz.localize(start_dt)
                return CalendarEvent(
                    title=title,
                    start_time="All Day",
                    end_time="",
                    is_all_day=True,
                    start_datetime=start_dt,
                    location=location,
                    response_status=response_status
                )
            else:
                # Timed event
                start_str = start.get("dateTime", "")
                end_str = end.get("dateTime", "")
                
                # Parse ISO format datetime
                start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
                end_dt = datetime.fromisoformat(end_str.replace("Z", "+00:00"))
                
                # Convert to local timezone
                start_dt = start_dt.astimezone(tz)
                end_dt = end_dt.astimezone(tz)
                
                # Format times for display (e.g., "9:00 AM")
                start_time_str = start_dt.strftime("%I:%M %p").lstrip("0")
                end_time_str = end_dt.strftime("%I:%M %p").lstrip("0")
                
                return CalendarEvent(
                    title=title,
                    start_time=start_time_str,
                    end_time=end_time_str,
                    is_all_day=False,
                    start_datetime=start_dt,
                    location=location,
                    response_status=response_status
                )
                
        except Exception as e:
            print(f"Error parsing event: {e}")
            return None


# Singleton
_calendar_service = None

def get_calendar_service() -> CalendarService:
    """Get singleton calendar service."""
    global _calendar_service
    if _calendar_service is None:
        _calendar_service = CalendarService()
    return _calendar_service


if __name__ == "__main__":
    # Test
    service = get_calendar_service()
    if service.is_authenticated():
        print("Authenticated! Fetching today's events...")
        events = service.fetch_todays_events()
        if events:
            for e in events:
                if e.is_all_day:
                    print(f"[All Day] {e.title}")
                else:
                    print(f"[{e.start_time} - {e.end_time}] {e.title}")
                if e.location:
                    print(f"  Location: {e.location}")
        else:
            print("No events today!")
    else:
        print("Not authenticated - check token.json")
