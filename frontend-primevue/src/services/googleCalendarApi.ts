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
  color: string;
  contrastColor: string;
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
  timeZone?: string;
}

export type UpdateGoogleEventPayload = Partial<CreateGoogleEventPayload>;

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

  /** Update an existing event in the user's Google Calendar */
  updateEvent(
    eventId: string,
    payload: UpdateGoogleEventPayload,
  ): Promise<{ data: { data: { gcal_id: string; html_link: string } } }> {
    return api.patch(`/google-calendar/events/${encodeURIComponent(eventId)}`, payload);
  },

  /** Delete an event from the user's Google Calendar */
  deleteEvent(eventId: string): Promise<{ data: { success: boolean } }> {
    return api.delete(`/google-calendar/events/${encodeURIComponent(eventId)}`);
  },

  /** Disconnect Google Calendar (revoke + clear tokens) */
  disconnect(): Promise<void> {
    return api.delete("/google-calendar/disconnect");
  },
};
