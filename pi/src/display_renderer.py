"""
Display Renderer - Multiple layout support
Using Porsche Next fonts for a premium look
Display: 1200x825 pixels (9.7" e-paper)
"""

from PIL import Image, ImageDraw, ImageFont
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime
import time
import os

# Display dimensions
DISPLAY_WIDTH = 1200
DISPLAY_HEIGHT = 825

# Font paths
FONT_DIR = os.path.expanduser("~/ereader/assets/fonts")
FONT_REGULAR = os.path.join(FONT_DIR, "PorscheNext-Regular.ttf")
FONT_SEMIBOLD = os.path.join(FONT_DIR, "PorscheNext-SemiBold.ttf")

# Design system
DESIGN = {
    "temp_hero": 180,
    "temp_unit": 60,
    "time_large": 72,
    "time_huge": 160,
    "time_ampm": 32,
    "heading": 48,
    "body_large": 36,
    "body": 28,
    "caption": 24,
    "margin": 60,
    "gutter": 40,
    "black": 0,
    "dark": 40,
    "medium": 100,
    "light": 160,
    "white": 255,
}


@dataclass
class DisplayConfig:
    layout: str = "detailed"
    temp_unit: str = "fahrenheit"
    time_format: str = "12h"
    show_date: bool = True
    show_humidity: bool = True
    show_wind: bool = True
    show_high_low: bool = True
    show_feels_like: bool = True


@dataclass
class DisplayStatus:
    """Tracks service status for error display."""
    wifi_connected: bool = True
    weather_ok: bool = True
    gmail_ok: bool = True
    calendar_ok: bool = True
    last_weather_update: Optional[datetime] = None
    last_successful_refresh: Optional[datetime] = None
    errors: List[str] = field(default_factory=list)

    def has_errors(self) -> bool:
        return not (self.wifi_connected and self.weather_ok)

    def get_status_text(self) -> str:
        """Get a brief status summary for display."""
        if not self.wifi_connected:
            return "No WiFi Connection"
        if not self.weather_ok:
            if self.last_weather_update:
                mins_ago = int((datetime.now() - self.last_weather_update).total_seconds() / 60)
                return f"Weather unavailable (last update {mins_ago}m ago)"
            return "Weather unavailable"
        return ""

    def get_last_update_text(self) -> str:
        """Get formatted last update time."""
        if self.last_successful_refresh:
            return self.last_successful_refresh.strftime("Updated %I:%M %p").replace(" 0", " ")
        return ""


class FontLoader:
    def __init__(self):
        self.fonts = {}
        self._load_fonts()
    
    def _load_fonts(self):
        try:
            self.fonts["temp_hero"] = ImageFont.truetype(FONT_SEMIBOLD, DESIGN["temp_hero"])
            self.fonts["temp_unit"] = ImageFont.truetype(FONT_REGULAR, DESIGN["temp_unit"])
            self.fonts["time_large"] = ImageFont.truetype(FONT_SEMIBOLD, DESIGN["time_large"])
            self.fonts["time_huge"] = ImageFont.truetype(FONT_SEMIBOLD, DESIGN["time_huge"])
            self.fonts["time_ampm"] = ImageFont.truetype(FONT_REGULAR, DESIGN["time_ampm"])
            self.fonts["heading"] = ImageFont.truetype(FONT_SEMIBOLD, DESIGN["heading"])
            self.fonts["body_large"] = ImageFont.truetype(FONT_REGULAR, DESIGN["body_large"])
            self.fonts["body"] = ImageFont.truetype(FONT_REGULAR, DESIGN["body"])
            self.fonts["caption"] = ImageFont.truetype(FONT_REGULAR, DESIGN["caption"])
            print("Porsche fonts loaded successfully")
        except Exception as e:
            print(f"Font loading error: {e}, falling back to DejaVu")
            self._load_fallback_fonts()
    
    def _load_fallback_fonts(self):
        try:
            dejavu_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            dejavu = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
            
            self.fonts["temp_hero"] = ImageFont.truetype(dejavu_bold, DESIGN["temp_hero"])
            self.fonts["temp_unit"] = ImageFont.truetype(dejavu, DESIGN["temp_unit"])
            self.fonts["time_large"] = ImageFont.truetype(dejavu_bold, DESIGN["time_large"])
            self.fonts["time_huge"] = ImageFont.truetype(dejavu_bold, DESIGN["time_huge"])
            self.fonts["time_ampm"] = ImageFont.truetype(dejavu, DESIGN["time_ampm"])
            self.fonts["heading"] = ImageFont.truetype(dejavu_bold, DESIGN["heading"])
            self.fonts["body_large"] = ImageFont.truetype(dejavu, DESIGN["body_large"])
            self.fonts["body"] = ImageFont.truetype(dejavu, DESIGN["body"])
            self.fonts["caption"] = ImageFont.truetype(dejavu, DESIGN["caption"])
        except:
            default = ImageFont.load_default()
            for key in ["temp_hero", "temp_unit", "time_large", "time_huge", "time_ampm", 
                       "heading", "body_large", "body", "caption"]:
                self.fonts[key] = default
    
    def get(self, name: str) -> ImageFont.FreeTypeFont:
        return self.fonts.get(name, self.fonts.get("body"))


_fonts = None

def get_fonts():
    global _fonts
    if _fonts is None:
        _fonts = FontLoader()
    return _fonts


def draw_status_bar(draw, fonts, status: DisplayStatus = None, y_position: int = None):
    """Draw a status bar at the bottom of the display showing errors or last update."""
    if y_position is None:
        y_position = DISPLAY_HEIGHT - 45

    margin = DESIGN["margin"]

    if status and status.has_errors():
        # Draw error message in dark background bar
        bar_y = y_position - 10
        draw.rectangle([margin, bar_y, DISPLAY_WIDTH - margin, bar_y + 40],
                      fill=DESIGN["medium"])

        error_text = status.get_status_text()
        draw.text((DISPLAY_WIDTH // 2, bar_y + 20), error_text,
                  font=fonts.get("caption"), fill=DESIGN["white"], anchor="mm")
    elif status and status.last_successful_refresh:
        # Show last update time subtly
        update_text = status.get_last_update_text()
        draw.text((DISPLAY_WIDTH - margin, y_position), update_text,
                  font=fonts.get("caption"), fill=DESIGN["light"], anchor="rb")


def render_error_display(status: DisplayStatus, config: DisplayConfig = None) -> Image.Image:
    """Render a full-screen error display when critical services are down."""
    fonts = get_fonts()

    img = Image.new("L", (DISPLAY_WIDTH, DISPLAY_HEIGHT), DESIGN["white"])
    draw = ImageDraw.Draw(img)

    center_x = DISPLAY_WIDTH // 2
    center_y = DISPLAY_HEIGHT // 2 - 50

    # Error icon (simple exclamation mark circle)
    icon_size = 80
    icon_x = center_x
    icon_y = center_y - 100
    draw.ellipse([icon_x - icon_size//2, icon_y - icon_size//2,
                  icon_x + icon_size//2, icon_y + icon_size//2],
                 outline=DESIGN["dark"], width=4)
    draw.text((icon_x, icon_y - 5), "!", font=fonts.get("heading"),
              fill=DESIGN["dark"], anchor="mm")

    # Main error message
    if not status.wifi_connected:
        title = "No WiFi Connection"
        message = "Unable to connect to the internet.\nCheck your WiFi settings."
    elif not status.weather_ok:
        title = "Weather Unavailable"
        if status.last_weather_update:
            mins_ago = int((datetime.now() - status.last_weather_update).total_seconds() / 60)
            message = f"Unable to fetch weather data.\nLast successful update: {mins_ago} minutes ago"
        else:
            message = "Unable to fetch weather data.\nCheck your internet connection."
    else:
        title = "Service Error"
        message = "\n".join(status.errors) if status.errors else "An error occurred."

    draw.text((center_x, center_y), title,
              font=fonts.get("heading"), fill=DESIGN["black"], anchor="mm")

    # Multiline message
    lines = message.split("\n")
    line_y = center_y + 60
    for line in lines:
        draw.text((center_x, line_y), line,
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="mm")
        line_y += 40

    # Current time at bottom
    time_str = time.strftime("%I:%M %p").lstrip("0")
    date_str = time.strftime("%A, %B %d")
    draw.text((center_x, DISPLAY_HEIGHT - 120), time_str,
              font=fonts.get("time_large"), fill=DESIGN["dark"], anchor="mm")
    draw.text((center_x, DISPLAY_HEIGHT - 60), date_str,
              font=fonts.get("body"), fill=DESIGN["medium"], anchor="mm")

    # Border
    draw.rectangle([20, 20, DISPLAY_WIDTH - 20, DISPLAY_HEIGHT - 20],
                   outline=DESIGN["light"], width=1)

    return img


def render_display(weather_data, config: DisplayConfig = None, status: DisplayStatus = None) -> Image.Image:
    """Main entry point - routes to correct layout."""
    if config is None:
        config = DisplayConfig()

    # If critical error (no wifi), show error display
    if status and not status.wifi_connected:
        return render_error_display(status, config)

    layout = config.layout.lower()
    
    if layout == "minimal":
        return render_minimal_display(weather_data, config)
    elif layout == "week_forecast":
        return render_week_forecast_display(weather_data, config)
    elif layout == "detailed_calendar":
        # Fetch emails
        emails = None
        try:
            from email_service import get_email_service
            email_svc = get_email_service()
            if email_svc.is_authenticated():
                emails = email_svc.fetch_emails(max_results=6)
        except Exception as e:
            print(f"Email error: {e}")
        
        # Fetch calendar events
        events = None
        try:
            from calendar_service import get_calendar_service
            cal_service = get_calendar_service()
            if cal_service.is_authenticated():
                events = cal_service.fetch_todays_events()
        except Exception as e:
            print(f"Calendar error: {e}")
        
        return render_detailed_calendar_display(weather_data, config, emails, events)
    else:  # detailed (default)
        # Fetch emails for detailed view
        emails = None
        try:
            from email_service import get_email_service
            email_svc = get_email_service()
            if email_svc.is_authenticated():
                emails = email_svc.fetch_emails(max_results=2)
        except Exception as e:
            print(f"Email error: {e}")
        
        # Fetch calendar events for detailed view
        events = None
        try:
            from calendar_service import get_calendar_service
            cal_service = get_calendar_service()
            if cal_service.is_authenticated():
                events = cal_service.fetch_todays_events()
        except Exception as e:
            print(f"Calendar error: {e}")
        
        return render_detailed_display(weather_data, config, emails, events)


def render_detailed_display(weather_data, config: DisplayConfig, emails=None, events=None) -> Image.Image:
    """Full weather display with all details."""
    fonts = get_fonts()
    margin = DESIGN["margin"]
    
    img = Image.new("L", (DISPLAY_WIDTH, DISPLAY_HEIGHT), DESIGN["white"])
    draw = ImageDraw.Draw(img)
    
    unit = "°F" if config.temp_unit == "fahrenheit" else "°C"
    
    # TIME (Top Right)
    if config.time_format == "12h":
        time_str = time.strftime("%I:%M").lstrip("0")
        ampm = time.strftime("%p")
    else:
        time_str = time.strftime("%H:%M")
        ampm = ""
    
    time_x = DISPLAY_WIDTH - margin - 40  # Shift left to make room for AM/PM
    time_y = margin
    
    draw.text((time_x, time_y), time_str, font=fonts.get("time_large"), 
              fill=DESIGN["black"], anchor="rt")
    
    if ampm:
        # Get the bounding box of the time to position AM/PM to the right
        time_bbox = draw.textbbox((time_x, time_y), time_str, 
                                   font=fonts.get("time_large"), anchor="rt")
        # Position AM/PM: right edge has same margin as left side, bottom-aligned with time
        ampm_x = DISPLAY_WIDTH - margin  # Same right margin as time_x
        ampm_y = time_bbox[3]  # Bottom of time text
        draw.text((ampm_x, ampm_y), ampm,
                  font=fonts.get("caption"), fill=DESIGN["medium"], anchor="rb")
    
    # DATE - align with right margin (same as AM/PM)
    if config.show_date:
        date_str = time.strftime("%A, %B %d")
        draw.text((DISPLAY_WIDTH - margin, time_y + 100), date_str, 
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="rt")
    

    # HIGH/LOW in header (left side, aligned with date)
    if weather_data and config.show_high_low:
        hl_str = f"High {int(weather_data.high)}° / Low {int(weather_data.low)}°"
        draw.text((margin, time_y + 100), hl_str,
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="lt")
    # LOCATION
    if weather_data:
        draw.text((margin, margin), weather_data.location.upper(), 
                  font=fonts.get("body"), fill=DESIGN["medium"])
    
    # DIVIDER
    divider_y = 220
    draw.line([(margin, divider_y), (DISPLAY_WIDTH - margin, divider_y)], 
              fill=DESIGN["light"], width=2)
    
    content_top = divider_y + 60
    
    if weather_data:
        # TEMPERATURE
        temp_str = str(int(weather_data.temperature))
        temp_x = margin + 195
        temp_y = content_top + 120
        
        draw.text((temp_x, temp_y), temp_str, font=fonts.get("temp_hero"), 
                  fill=DESIGN["black"], anchor="lm")
        
        temp_bbox = draw.textbbox((temp_x, temp_y), temp_str, 
                                   font=fonts.get("temp_hero"), anchor="lm")
        draw.text((temp_bbox[2] + 5, temp_y - 60), unit, 
                  font=fonts.get("temp_unit"), fill=DESIGN["dark"])
        
        # CONDITIONS
        cond_x = 735
        cond_y = content_top + 60
        
        draw.text((cond_x, cond_y), weather_data.description, 
                  font=fonts.get("heading"), fill=DESIGN["black"])
        
        if config.show_feels_like:
            feels_str = f"Feels like {int(weather_data.feels_like)}{unit}"
            draw.text((cond_x, cond_y + 70), feels_str, 
                      font=fonts.get("body_large"), fill=DESIGN["medium"])
        
        # BOTTOM DIVIDER
        bottom_divider_y = 580
        draw.line([(margin, bottom_divider_y), (DISPLAY_WIDTH - margin, bottom_divider_y)], 
                  fill=DESIGN["light"], width=2)
        
        # DETAILS - Email + Upcoming section (mimics combined view layout)
        details_y = bottom_divider_y + 30
        right_edge = DISPLAY_WIDTH - margin
        
        # Column layout similar to combined view
        content_width = DISPLAY_WIDTH - (2 * margin)
        email_width = int(content_width * 0.62)
        vertical_div_x = margin + email_width + 15
        agenda_x = margin + email_width + 30
        
        
        # === INBOX SECTION (LEFT) ===
        draw.text((margin, details_y), "INBOX",
                  font=fonts.get("caption"), fill=DESIGN["medium"], anchor="lt")
        
        email_start_y = details_y + 40
        email_line_height = 75
        
        if emails:
            for i, email in enumerate(emails[:2]):
                y_pos = email_start_y + (i * email_line_height)
                
                # Unread indicator
                if email.is_unread:
                    draw.ellipse([margin + 5, y_pos + 10, margin + 15, y_pos + 20],
                                fill=DESIGN["black"])
                
                # Subject
                subject_x = margin + 35
                max_subject_len = 38
                subject = email.subject if len(email.subject) <= max_subject_len else email.subject[:max_subject_len-3] + "..."
                draw.text((subject_x, y_pos), subject,
                          font=fonts.get("body"), fill=DESIGN["black"], anchor="lt")
                
                # Sender/date
                sender_date = f"{email.sender}  ·  {email.date}"
                if len(sender_date) > 32:
                    sender_date = sender_date[:29] + "..."
                draw.text((subject_x, y_pos + 36), sender_date,
                          font=fonts.get("caption"), fill=DESIGN["medium"], anchor="lt")
        else:
            draw.text((margin + 25, email_start_y + 30), "No emails",
                      font=fonts.get("body"), fill=DESIGN["medium"], anchor="lt")
        
        # === UPCOMING SECTION (RIGHT) ===
        draw.text((right_edge, details_y), "UPCOMING",
                  font=fonts.get("caption"), fill=DESIGN["medium"], anchor="rt")
        
        event_start_y = details_y + 40
        event_line_height = 75
        
        if events:
            # Filter to only upcoming events from current time
            from datetime import datetime
            import pytz
            try:
                tz = pytz.timezone("America/New_York")
                now = datetime.now(tz)
            except:
                now = datetime.now()
            
            upcoming_events = []
            for event in events:
                if event.is_all_day:
                    upcoming_events.append(event)
                elif hasattr(event, "start_datetime") and event.start_datetime:
                    if event.start_datetime >= now:
                        upcoming_events.append(event)
                else:
                    upcoming_events.append(event)
            
            # Take only the next 3 upcoming events
            display_events = upcoming_events[:2]
            
            for i, event in enumerate(display_events):
                y_pos = event_start_y + (i * event_line_height)
                
                # Check if event is declined
                is_declined = getattr(event, "response_status", "accepted") == "declined"
                text_color = DESIGN["medium"] if is_declined else DESIGN["dark"]
                title_color = DESIGN["medium"] if is_declined else DESIGN["black"]
                
                # Title first
                max_title_len = 30
                title = event.title if len(event.title) <= max_title_len else event.title[:max_title_len-3] + "..."
                draw.text((right_edge, y_pos), title,
                          font=fonts.get("body"), fill=title_color, anchor="rt")
                
                # Strikethrough for declined
                if is_declined:
                    title_bbox = draw.textbbox((right_edge, y_pos), title, 
                                               font=fonts.get("body"), anchor="rt")
                    strike_y = (title_bbox[1] + title_bbox[3]) // 2
                    draw.line([(title_bbox[0], strike_y), (title_bbox[2], strike_y)],
                             fill=DESIGN["medium"], width=2)
                
                # Time as subtitle
                if event.is_all_day:
                    time_display = "All Day"
                else:
                    time_display = event.start_time
                draw.text((right_edge, y_pos + 36), time_display,
                          font=fonts.get("caption"), fill=text_color, anchor="rt")
        else:
            draw.text((right_edge, event_start_y + 30), "No events",
                      font=fonts.get("body"), fill=DESIGN["medium"], anchor="rt")
        
    else:
        draw.text((DISPLAY_WIDTH // 2, DISPLAY_HEIGHT // 2), 
                  "Weather Unavailable", font=fonts.get("heading"), 
                  fill=DESIGN["medium"], anchor="mm")
    
    draw.rectangle([20, 20, DISPLAY_WIDTH - 20, DISPLAY_HEIGHT - 20], 
                   outline=DESIGN["light"], width=1)
    
    return img


def render_minimal_display(weather_data, config: DisplayConfig) -> Image.Image:
    """Minimal centered display - time big, temp small."""
    fonts = get_fonts()
    
    img = Image.new("L", (DISPLAY_WIDTH, DISPLAY_HEIGHT), DESIGN["white"])
    draw = ImageDraw.Draw(img)
    
    center_x = DISPLAY_WIDTH // 2
    unit = "°F" if config.temp_unit == "fahrenheit" else "°C"
    
    # Temperature (small, at top) - no description
    if weather_data:
        temp_str = f"{int(weather_data.temperature)}{unit}"
        draw.text((center_x, 260), temp_str, font=fonts.get("time_large"), 
                  fill=DESIGN["black"], anchor="mm")
    
    # Time (big, centered) with AM/PM to lower right
    if config.time_format == "12h":
        time_str = time.strftime("%I:%M").lstrip("0")
        ampm = time.strftime("%p")
    else:
        time_str = time.strftime("%H:%M")
        ampm = ""
    
    time_x = center_x - 20  # Shift left slightly to make room for AM/PM
    draw.text((time_x, 420), time_str, font=fonts.get("temp_hero"), 
              fill=DESIGN["black"], anchor="mm")
    
    if ampm:
        # Get time bounding box to position AM/PM at bottom right
        time_bbox = draw.textbbox((time_x, 420), time_str, 
                                   font=fonts.get("temp_hero"), anchor="mm")
        ampm_x = time_bbox[2] + 5  # Right of time + small gap
        ampm_y = time_bbox[3]  # Bottom of time
        draw.text((ampm_x, ampm_y), ampm,
                  font=fonts.get("body_large"), fill=DESIGN["medium"], anchor="lb")
    
    # Date
    if config.show_date:
        date_str = time.strftime("%A, %B %d")
        draw.text((center_x, 580), date_str, font=fonts.get("body"), 
                  fill=DESIGN["medium"], anchor="mm")
    
    return img


def render_clock_only_display(weather_data, config: DisplayConfig) -> Image.Image:
    """Large clock display - no weather."""
    fonts = get_fonts()
    
    img = Image.new("L", (DISPLAY_WIDTH, DISPLAY_HEIGHT), DESIGN["white"])
    draw = ImageDraw.Draw(img)
    
    center_x = DISPLAY_WIDTH // 2
    center_y = DISPLAY_HEIGHT // 2
    
    # Large time
    if config.time_format == "12h":
        time_str = time.strftime("%I:%M").lstrip("0")
        ampm = time.strftime("%p")
    else:
        time_str = time.strftime("%H:%M")
        ampm = ""
    
    draw.text((center_x, center_y - 80), time_str, font=fonts.get("time_huge"), 
              fill=DESIGN["black"], anchor="mm")
    
    if ampm:
        draw.text((center_x, center_y + 40), ampm, font=fonts.get("heading"), 
                  fill=DESIGN["medium"], anchor="mm")
    
    # Date
    if config.show_date:
        day_str = time.strftime("%A")
        date_str = time.strftime("%B %d, %Y")
        
        draw.text((center_x, center_y + 140), day_str, font=fonts.get("body_large"), 
                  fill=DESIGN["dark"], anchor="mm")
        draw.text((center_x, center_y + 200), date_str, font=fonts.get("body"), 
                  fill=DESIGN["medium"], anchor="mm")
    
    return img


def render_week_forecast_display(weather_data, config: DisplayConfig) -> Image.Image:
    """Display with weekly forecast - header matches detailed_email style."""
    fonts = get_fonts()
    margin = DESIGN["margin"]
    
    img = Image.new("L", (DISPLAY_WIDTH, DISPLAY_HEIGHT), DESIGN["white"])
    draw = ImageDraw.Draw(img)
    
    unit = "°F" if config.temp_unit == "fahrenheit" else "°C"
    
    # === TOP RIGHT: TIME AND DATE (matching detailed_email style) ===
    if config.time_format == "12h":
        time_str = time.strftime("%I:%M").lstrip("0")
        ampm = time.strftime("%p")
    else:
        time_str = time.strftime("%H:%M")
        ampm = ""
    
    time_x = DISPLAY_WIDTH - margin - 40  # Shift left to make room for AM/PM
    time_y = margin
    
    draw.text((time_x, time_y), time_str, font=fonts.get("time_large"), 
              fill=DESIGN["black"], anchor="rt")
    
    if ampm:
        # Get the bounding box of the time to position AM/PM to the right
        time_bbox = draw.textbbox((time_x, time_y), time_str, 
                                   font=fonts.get("time_large"), anchor="rt")
        # Position AM/PM: right edge has same margin as left side, bottom-aligned with time
        ampm_x = DISPLAY_WIDTH - margin  # Same right margin as time_x
        ampm_y = time_bbox[3]  # Bottom of time text
        draw.text((ampm_x, ampm_y), ampm,
                  font=fonts.get("caption"), fill=DESIGN["medium"], anchor="rb")
    
    if config.show_date:
        date_str = time.strftime("%A, %B %d")
        draw.text((DISPLAY_WIDTH - margin, time_y + 100), date_str, 
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="rt")
    
    # === TOP LEFT: WEATHER (matching detailed_email style) ===
    weather_x = margin
    weather_y = margin
    
    if weather_data:
        # Temperature - large like time
        temp_str = f"{int(weather_data.temperature)}{unit}"
        draw.text((weather_x, weather_y), temp_str, font=fonts.get("time_large"), 
                  fill=DESIGN["black"], anchor="lt")
        
        # Weather description + Feels like - inline, positioned like the date row
        feels_temp = int(weather_data.feels_like) if config.show_feels_like else None
        if feels_temp is not None:
            weather_info = f"{weather_data.description} / Feels like {feels_temp}{unit}"
        else:
            weather_info = weather_data.description
        draw.text((weather_x, weather_y + 100), weather_info, 
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="lt")
    
    # === DIVIDER ===
    divider_y = 220
    draw.line([(margin, divider_y), (DISPLAY_WIDTH - margin, divider_y)], 
              fill=DESIGN["light"], width=2)
    
    # === FORECAST SECTION ===
    # Use real forecast data from weather API
    box_width = 180
    box_start_x = (DISPLAY_WIDTH - (box_width * 5 + 40 * 4)) // 2
    box_y = 370
    
    # Label left-aligned with the first day column
    first_day_center_x = box_start_x + box_width // 2 + 55
    draw.text((first_day_center_x, 300), "5-DAY FORECAST", font=fonts.get("caption"), 
              fill=DESIGN["medium"], anchor="mt")
    
    # Get forecast data from weather API or use fallback
    if weather_data and hasattr(weather_data, "forecast") and weather_data.forecast:
        forecast_days = weather_data.forecast[:5]
    else:
        # Fallback placeholder data
        forecast_days = None
    
    for i in range(5):
        x = box_start_x + i * (box_width + 40)
        
        if forecast_days and i < len(forecast_days):
            day = forecast_days[i].date
            temp = f"{int(forecast_days[i].high)}°"
        else:
            day = ["Mon", "Tue", "Wed", "Thu", "Fri"][i]
            temp = "--°"
        
        # Day name - centered in box
        draw.text((x + box_width // 2, box_y), day, font=fonts.get("body_large"), 
                  fill=DESIGN["dark"], anchor="mt")
        
        # Temperature (high) - centered in box
        draw.text((x + box_width // 2, box_y + 80), temp, font=fonts.get("heading"), 
                  fill=DESIGN["black"], anchor="mt")
    
    # High/Low at bottom
    if weather_data:
        bottom_y = 650
        center_x = DISPLAY_WIDTH // 2
        hl_str = f"Today: High {int(weather_data.high)}° / Low {int(weather_data.low)}°"
        draw.text((center_x, bottom_y), hl_str, 
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="mm")
    
    draw.rectangle([20, 20, DISPLAY_WIDTH - 20, DISPLAY_HEIGHT - 20], 
                   outline=DESIGN["light"], width=1)
    
    return img


# Keep old function name for compatibility
def render_weather_display(weather_data, config: DisplayConfig = None) -> Image.Image:
    return render_display(weather_data, config)


if __name__ == "__main__":
    from weather_service import fetch_weather
    
    weather = fetch_weather(40.7128, -74.0060, "New York, NY")
    
    for layout in ["detailed", "minimal", "week_forecast"]:
        cfg = DisplayConfig(layout=layout)
        img = render_display(weather, cfg)
        img.save(f"/tmp/layout_{layout}.png")
        print(f"Saved /tmp/layout_{layout}.png")


def render_detailed_calendar_display(weather_data, config: DisplayConfig, emails=None, events=None) -> Image.Image:
    """Weather + Email + Agenda layout - emails left 2/3, agenda right 1/3."""
    fonts = get_fonts()
    margin = DESIGN["margin"]

    img = Image.new("L", (DISPLAY_WIDTH, DISPLAY_HEIGHT), DESIGN["white"])
    draw = ImageDraw.Draw(img)

    unit = "°F" if config.temp_unit == "fahrenheit" else "°C"

    # === TOP RIGHT: TIME AND DATE ===
    if config.time_format == "12h":
        time_str = time.strftime("%I:%M").lstrip("0")
        ampm = time.strftime("%p")
    else:
        time_str = time.strftime("%H:%M")
        ampm = ""

    time_x = DISPLAY_WIDTH - margin - 40
    time_y = margin

    draw.text((time_x, time_y), time_str, font=fonts.get("time_large"),
              fill=DESIGN["black"], anchor="rt")

    if ampm:
        time_bbox = draw.textbbox((time_x, time_y), time_str,
                                   font=fonts.get("time_large"), anchor="rt")
        ampm_x = DISPLAY_WIDTH - margin
        ampm_y = time_bbox[3]
        draw.text((ampm_x, ampm_y), ampm,
                  font=fonts.get("caption"), fill=DESIGN["medium"], anchor="rb")

    if config.show_date:
        date_str = time.strftime("%A, %B %d")
        draw.text((DISPLAY_WIDTH - margin, time_y + 100), date_str,
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="rt")

    # === TOP LEFT: WEATHER ===
    weather_x = margin
    weather_y = margin

    if weather_data:
        temp_str = f"{int(weather_data.temperature)}{unit}"
        draw.text((weather_x, weather_y), temp_str, font=fonts.get("time_large"),
                  fill=DESIGN["black"], anchor="lt")

        feels_temp = int(weather_data.feels_like) if config.show_feels_like else None
        if feels_temp is not None:
            weather_info = f"{weather_data.description} / Feels like {feels_temp}{unit}"
        else:
            weather_info = weather_data.description
        draw.text((weather_x, weather_y + 100), weather_info,
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="lt")

    # === DIVIDER BELOW HEADER ===
    divider_y = 220
    draw.line([(margin, divider_y), (DISPLAY_WIDTH - margin, divider_y)],
              fill=DESIGN["light"], width=2)

    # === COLUMN LAYOUT ===
    content_width = DISPLAY_WIDTH - (2 * margin)
    email_width = int(content_width * 0.62)
    agenda_x = margin + email_width + 30


    # === EMAIL SECTION (LEFT COLUMN) ===
    section_start_y = divider_y + 40

    draw.text((margin, section_start_y), "INBOX",
              font=fonts.get("caption"), fill=DESIGN["medium"], anchor="lt")

    email_start_y = section_start_y + 50
    email_line_height = 85

    if emails:
        for i, email in enumerate(emails[:5]):
            y_pos = email_start_y + (i * email_line_height)

            if email.is_unread:
                draw.ellipse([margin + 5, y_pos + 10, margin + 15, y_pos + 20],
                            fill=DESIGN["black"])

            subject_x = margin + 30
            max_subject_len = 48
            subject = email.subject if len(email.subject) <= max_subject_len else email.subject[:max_subject_len-3] + "..."
            draw.text((subject_x, y_pos), subject,
                      font=fonts.get("body"), fill=DESIGN["black"], anchor="lt")

            sender_date = f"{email.sender}  ·  {email.date}"
            if len(sender_date) > 35:
                sender_date = sender_date[:32] + "..."
            draw.text((subject_x, y_pos + 36), sender_date,
                      font=fonts.get("caption"), fill=DESIGN["medium"], anchor="lt")
    else:
        draw.text((margin + 30, email_start_y), "No emails",
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="lt")

    # === AGENDA SECTION (RIGHT COLUMN - RIGHT ALIGNED) ===
    # Right edge aligns with time/date header above
    right_edge = DISPLAY_WIDTH - margin
    
    draw.text((right_edge, section_start_y), "TODAY",
              font=fonts.get("caption"), fill=DESIGN["medium"], anchor="rt")

    event_start_y = section_start_y + 50
    event_line_height = 85

    if events:
        # Rolling window: prioritize current/upcoming events over past ones
        from datetime import datetime
        import pytz
        
        try:
            tz = pytz.timezone("America/New_York")
            now = datetime.now(tz)
        except:
            now = datetime.now()
        
        # Separate past and upcoming events
        past_events = []
        upcoming_events = []
        
        for evt in events:
            if evt.is_all_day:
                upcoming_events.append(evt)
            elif hasattr(evt, "start_datetime"):
                event_time = evt.start_datetime
                try:
                    if event_time.tzinfo is None:
                        event_time = tz.localize(event_time)
                    if event_time < now:
                        past_events.append(evt)
                    else:
                        upcoming_events.append(evt)
                except:
                    upcoming_events.append(evt)
            else:
                upcoming_events.append(evt)
        
        # Fill with upcoming first, then past if room remains
        max_events = 6
        display_events = upcoming_events[:max_events]
        remaining = max_events - len(display_events)
        if remaining > 0 and past_events:
            display_events = past_events[-remaining:] + display_events
        
        for i, event in enumerate(display_events[:5]):
            y_pos = event_start_y + (i * event_line_height)

            if event.is_all_day:
                time_display = "All Day"
            else:
                time_display = event.start_time

            # Check if event is declined (strikethrough)
            is_declined = getattr(event, "response_status", "accepted") == "declined"
            text_color = DESIGN["medium"] if is_declined else DESIGN["dark"]
            title_color = DESIGN["medium"] if is_declined else DESIGN["black"]

            max_title_len = 30  # Increased from 22
            title = event.title if len(event.title) <= max_title_len else event.title[:max_title_len-3] + "..."
            
            # Draw title first (same as email subject)
            draw.text((right_edge, y_pos), title,
                      font=fonts.get("body"), fill=title_color, anchor="rt")
            
            # Draw time as subtitle (same as email sender/date)
            draw.text((right_edge, y_pos + 36), time_display,
                      font=fonts.get("caption"), fill=text_color, anchor="rt")
            
            # Add strikethrough line for declined events
            if is_declined:
                # Get text bounding box to draw strikethrough
                title_bbox = draw.textbbox((right_edge, y_pos), title, 
                                           font=fonts.get("body"), anchor="rt")
                strike_y = (title_bbox[1] + title_bbox[3]) // 2  # Middle of text
                draw.line([(title_bbox[0], strike_y), (title_bbox[2], strike_y)],
                         fill=DESIGN["medium"], width=2)
    else:
        draw.text((right_edge, event_start_y), "No events",
                  font=fonts.get("body"), fill=DESIGN["medium"], anchor="rt")

    # === BORDER ===
    draw.rectangle([20, 20, DISPLAY_WIDTH - 20, DISPLAY_HEIGHT - 20],
                   outline=DESIGN["light"], width=1)

    return img
