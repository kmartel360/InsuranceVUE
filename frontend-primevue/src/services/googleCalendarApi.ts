import { api } from "@/services/api";

export interface GoogleCalendarStatus {
  connected: boolean;
  email: string | null;
}

export interface GoogleCalendarEvent {
  id: string;
  title: string;
  start: string;
  end?: string;
  allDay: boolean;
  backgroundColor: string;
  borderColor: string;
  textColor: string;
  extendedProps: {
    source: "google";
    gcal_id: string;
    description: string;
    location: string;
    html_link: string;
  };
}

export interface CreateGoogleEventPayload {
  title: string;
  start: string;
  end?: string;
  allDay?: boolean;
  description?: string;
  location?: string;
}

export const googleCalendarApi = {
  /** Get a Google OAuth authorization URL for the current user */
  getAuthUrl(): Promise<{ data: { auth_url: string } }> {
    return api.get("/google-calendar/auth-url");
  },

  /** Check whether the current user has connected Google Calendar */
  getStatus(): Promise<{ data: { data: GoogleCalendarStatus } }> {
    return api.get("/google-calendar/status");
  },

  /** Fetch Google Calendar events for the given date range */
  getEvents(start: string, end: string): Promise<{ data: { data: GoogleCalendarEvent[] } }> {
    return api.get("/google-calendar/events", { params: { start, end } });
  },

  /** Create an event in the user's Google Calendar */
  createEvent(
    payload: CreateGoogleEventPayload,
  ): Promise<{ data: { data: { gcal_id: string; html_link: string } } }> {
    return api.post("/google-calendar/events", payload);
  },

  /** Disconnect Google Calendar (revoke + clear tokens) */
  disconnect(): Promise<void> {
    return api.delete("/google-calendar/disconnect");
  },
};
