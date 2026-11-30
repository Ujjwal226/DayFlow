import hashlib
import json
import logging
import secrets
import time
import urllib.parse
import uuid
from datetime import date, datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session
from sqlalchemy import select, and_, or_, update, func

from app.core.config import settings
from app.core.encryption import encrypt_secret, decrypt_secret
from app.models.calendar_event import CalendarEvent
from app.models.task import Task, TaskStatus, TaskPriority
from app.models.focus import FocusSession
from app.models.goal import Goal, GoalStatus
from app.models.finance import FinancialTransaction, FinancialTransactionType, Budget, FinancialAccount
from app.models.reminder import Reminder, Notification, EmailDelivery
from app.models.integration import (
    GoogleCalendarConnection,
    GoogleCalendarEventMapping,
    AutomationRule,
    AutomationExecution,
    ProductivityRecommendation,
)
from app.repositories.integration_repository import IntegrationRepository
from app.schemas.integration import (
    GoogleAuthUrlResponse,
    GoogleCalendarListItem,
    GoogleCalendarConnectionResponse,
    GoogleCalendarSyncResponse,
    AutomationRuleCreate,
    AutomationRuleUpdate,
    AutomationRuleResponse,
    AutomationExecutionResponse,
    ProductivityInsightsOverview,
    ProductivityTrendPoint,
    CategoryProductivityItem,
    FinancialInsightOverview,
    RecommendationResponse,
    InsightsDashboardResponse,
)

logger = logging.getLogger("dayflow.integration")

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_CALENDAR_API_BASE = "https://www.googleapis.com/calendar/v3"


class GoogleCalendarService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = IntegrationRepository(db)

    def get_auth_url(self, user_id: uuid.UUID) -> GoogleAuthUrlResponse:
        """Generates Google OAuth 2.0 authorization URL with secure state parameter."""
        state_data = {
            "user_id": str(user_id),
            "nonce": secrets.token_urlsafe(16),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        state = encrypt_secret(json.dumps(state_data)) or ""

        params = {
            "client_id": settings.GOOGLE_CLIENT_ID or "mock-google-client-id",
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "https://www.googleapis.com/auth/calendar https://www.googleapis.com/auth/userinfo.email",
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        url = f"{GOOGLE_AUTH_ENDPOINT}?{urllib.parse.urlencode(params)}"
        return GoogleAuthUrlResponse(auth_url=url, state=state)

    def handle_oauth_callback(self, code: str, state: str, current_user_id: uuid.UUID) -> GoogleCalendarConnectionResponse:
        """Validates OAuth state, exchanges authorization code for tokens, and stores encrypted tokens."""
        # Validate state
        try:
            state_json = decrypt_secret(state)
            if not state_json:
                raise ValueError("Invalid OAuth state")
            state_data = json.loads(state_json)
            if state_data.get("user_id") != str(current_user_id):
                raise ValueError("OAuth state mismatch for authenticated user")
        except Exception as e:
            raise ValueError(f"State validation failed: {str(e)}")

        # Exchange authorization code for tokens
        token_data = self._exchange_code_for_tokens(code)
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        expires_in = token_data.get("expires_in", 3600)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        # Retrieve user email from Google userinfo
        google_email = self._fetch_google_user_email(access_token)

        # Encrypt tokens
        encrypted_access = encrypt_secret(access_token) or ""
        encrypted_refresh = encrypt_secret(refresh_token) if refresh_token else None

        conn = self.repo.create_or_update_google_connection(
            user_id=current_user_id,
            google_email=google_email,
            encrypted_access_token=encrypted_access,
            encrypted_refresh_token=encrypted_refresh,
            token_expires_at=expires_at,
        )

        return self._to_connection_response(conn)

    def _exchange_code_for_tokens(self, code: str) -> dict:
        """Exchanges auth code with Google OAuth endpoint."""
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            # When external credentials are not supplied, provide test fallback for sandbox/test tests
            return {
                "access_token": f"mock_access_token_{secrets.token_hex(8)}",
                "refresh_token": f"mock_refresh_token_{secrets.token_hex(8)}",
                "expires_in": 3600,
            }

        data = {
            "code": code,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "grant_type": "authorization_code",
        }
        with httpx.Client(timeout=10) as client:
            res = client.post(GOOGLE_TOKEN_ENDPOINT, data=data)
            if res.status_code != 200:
                raise ValueError(f"Failed to exchange token with Google: {res.text}")
            return res.json()

    def _fetch_google_user_email(self, access_token: str) -> str:
        """Fetches connected Google user's email address."""
        if not settings.GOOGLE_CLIENT_ID or access_token.startswith("mock_"):
            return "user@example.com"
        headers = {"Authorization": f"Bearer {access_token}"}
        with httpx.Client(timeout=10) as client:
            res = client.get("https://www.googleapis.com/oauth2/v2/userinfo", headers=headers)
            if res.status_code == 200:
                return res.json().get("email", "unknown@gmail.com")
        return "connected-user@gmail.com"

    def refresh_access_token_if_needed(self, conn: GoogleCalendarConnection) -> str:
        """Checks expiration and refreshes access token using encrypted refresh token."""
        now = datetime.now(timezone.utc)
        decrypted_access = decrypt_secret(conn.encrypted_access_token) or ""
        token_exp = conn.token_expires_at
        if token_exp:
            if token_exp.tzinfo is None:
                token_exp = token_exp.replace(tzinfo=timezone.utc)
            if token_exp > now + timedelta(minutes=5):
                return decrypted_access

        decrypted_refresh = decrypt_secret(conn.encrypted_refresh_token)
        if not decrypted_refresh:
            return decrypted_access

        if not settings.GOOGLE_CLIENT_ID or decrypted_refresh.startswith("mock_"):
            # Update mock expiry
            conn.token_expires_at = now + timedelta(hours=1)
            self.db.commit()
            return decrypted_access

        data = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "refresh_token": decrypted_refresh,
            "grant_type": "refresh_token",
        }
        with httpx.Client(timeout=10) as client:
            res = client.post(GOOGLE_TOKEN_ENDPOINT, data=data)
            if res.status_code == 200:
                body = res.json()
                new_access = body.get("access_token")
                expires_in = body.get("expires_in", 3600)
                conn.encrypted_access_token = encrypt_secret(new_access) or ""
                conn.token_expires_at = now + timedelta(seconds=expires_in)
                self.db.commit()
                return new_access
            else:
                conn.last_sync_status = "FAILED"
                conn.last_sync_error = f"Token refresh error: {res.text}"
                self.db.commit()
                raise ValueError("Failed to refresh Google access token")

    def list_calendars(self, user_id: uuid.UUID) -> List[GoogleCalendarListItem]:
        """Lists Google calendars accessible by the user."""
        conn = self.repo.get_google_connection(user_id)
        if not conn:
            raise ValueError("Google Calendar integration not connected")

        access_token = self.refresh_access_token_if_needed(conn)
        if access_token.startswith("mock_"):
            return [
                GoogleCalendarListItem(id="primary", summary="Primary Calendar", primary=True, timeZone="UTC"),
                GoogleCalendarListItem(id="work_cal_123", summary="Work Schedule", primary=False, timeZone="UTC"),
            ]

        headers = {"Authorization": f"Bearer {access_token}"}
        with httpx.Client(timeout=10) as client:
            res = client.get(f"{GOOGLE_CALENDAR_API_BASE}/users/me/calendarList", headers=headers)
            if res.status_code != 200:
                raise ValueError(f"Google Calendar API error: {res.text}")
            items = res.json().get("items", [])
            return [
                GoogleCalendarListItem(
                    id=item["id"],
                    summary=item.get("summary", "Untitled Calendar"),
                    description=item.get("description"),
                    primary=item.get("primary", False),
                    timeZone=item.get("timeZone"),
                )
                for item in items
            ]

    def select_calendar(self, user_id: uuid.UUID, calendar_id: str, calendar_name: Optional[str] = None) -> GoogleCalendarConnectionResponse:
        conn = self.repo.get_google_connection(user_id)
        if not conn:
            raise ValueError("Google Calendar connection not found")
        conn.selected_calendar_id = calendar_id
        conn.selected_calendar_name = calendar_name or calendar_id
        conn.sync_token = None  # Reset sync token for fresh incremental baseline
        self.db.commit()
        self.db.refresh(conn)
        return self._to_connection_response(conn)

    def disconnect(self, user_id: uuid.UUID) -> bool:
        conn = self.repo.get_google_connection(user_id)
        if not conn:
            return False

        # Attempt remote OAuth token revocation
        try:
            decrypted_token = decrypt_secret(conn.encrypted_access_token)
            if decrypted_token and not decrypted_token.startswith("mock_"):
                with httpx.Client(timeout=5) as client:
                    client.post("https://oauth2.googleapis.com/revoke", params={"token": decrypted_token})
        except Exception as e:
            logger.warning("Could not revoke Google OAuth token remotely: %s", str(e))

        self.repo.delete_google_connection(conn)
        return True

    def get_connection(self, user_id: uuid.UUID) -> Optional[GoogleCalendarConnectionResponse]:
        conn = self.repo.get_google_connection(user_id)
        if not conn:
            return None
        return self._to_connection_response(conn)

    def sync_calendar(self, user_id: uuid.UUID) -> GoogleCalendarSyncResponse:
        """Bidirectional synchronization between DayFlow Calendar and Google Calendar with concurrency locking and conflict detection."""
        conn = self.repo.get_google_connection(user_id)
        if not conn or not conn.selected_calendar_id or not conn.sync_enabled:
            return GoogleCalendarSyncResponse(
                status="SKIPPED",
                synced_events_count=0,
                pulled_from_google=0,
                pushed_to_google=0,
                conflicts_detected=0,
                errors=["Integration not connected or sync disabled"],
            )

        now = datetime.now(timezone.utc)
        stale_threshold = now - timedelta(minutes=5)

        # Atomic database row-level locking for multi-worker safety
        # Lock acquired if status != 'SYNCING' OR status == 'SYNCING' but updated_at < stale_threshold
        stmt = (
            update(GoogleCalendarConnection)
            .where(
                GoogleCalendarConnection.id == conn.id,
                or_(
                    GoogleCalendarConnection.last_sync_status != "SYNCING",
                    GoogleCalendarConnection.updated_at < stale_threshold,
                    GoogleCalendarConnection.updated_at.is_(None),
                ),
            )
            .values(last_sync_status="SYNCING", updated_at=now)
            .execution_options(synchronize_session="fetch")
        )
        lock_res = self.db.execute(stmt)
        self.db.commit()

        if lock_res.rowcount == 0:
            return GoogleCalendarSyncResponse(
                status="LOCKED",
                synced_events_count=0,
                pulled_from_google=0,
                pushed_to_google=0,
                conflicts_detected=0,
                errors=["Synchronization already in progress by another worker"],
            )

        self.db.refresh(conn)

        try:
            access_token = self.refresh_access_token_if_needed(conn)
            cal_id = conn.selected_calendar_id

            pulled = 0
            pushed = 0
            conflicts_count = 0
            errors = []

            # 1. DayFlow -> Google (Push unmapped or modified local events)
            local_events = self.db.execute(
                select(CalendarEvent).where(CalendarEvent.user_id == user_id)
            ).scalars().all()

            for ev in local_events:
                mapping = self.repo.get_mapping_by_event(user_id, ev.id)
                event_hash = self._calculate_event_hash(ev)

                if not mapping:
                    # Create in Google
                    g_id = self._create_google_event(access_token, cal_id, ev)
                    self.repo.create_event_mapping(
                        connection_id=conn.id,
                        user_id=user_id,
                        event_id=ev.id,
                        google_event_id=g_id,
                        google_calendar_id=cal_id,
                        last_synced_hash=event_hash,
                    )
                    pushed += 1
                elif mapping.last_synced_hash != event_hash:
                    # Potential conflict check: has remote also changed since last sync?
                    remote_item = self._get_single_google_event(access_token, cal_id, mapping.google_event_id)
                    if remote_item and mapping.etag and remote_item.get("etag") != mapping.etag:
                        # Conflict detected: both local and remote changed!
                        self.repo.create_conflict(
                            user_id=user_id,
                            connection_id=conn.id,
                            local_event_id=ev.id,
                            google_event_id=mapping.google_event_id,
                            google_calendar_id=cal_id,
                            conflict_type="MODIFIED_BOTH",
                            local_snapshot=json.dumps(self._serialize_local_event(ev)),
                            remote_snapshot=json.dumps(remote_item),
                            remote_etag=remote_item.get("etag"),
                            remote_updated_at=datetime.fromisoformat(remote_item["updated"].replace("Z", "+00:00")) if "updated" in remote_item else None,
                        )
                        conflicts_count += 1
                        continue

                    # Update in Google
                    self._update_google_event(access_token, cal_id, mapping.google_event_id, ev)
                    mapping.last_synced_hash = event_hash
                    self.db.commit()
                    pushed += 1

            # 2. Google -> DayFlow (Pull external updates/creations)
            google_events = self._fetch_google_events(access_token, cal_id, conn.sync_token)
            for g_item in google_events:
                g_id = g_item.get("id")
                if not g_id:
                    continue

                if g_item.get("status") == "cancelled":
                    # Event deleted in Google
                    existing_map = self.repo.get_mapping_by_google_id(conn.id, g_id)
                    if existing_map:
                        local_ev = self.db.get(CalendarEvent, existing_map.event_id)
                        if local_ev:
                            # Check if local event had un-pushed changes
                            current_local_hash = self._calculate_event_hash(local_ev)
                            if existing_map.last_synced_hash and current_local_hash != existing_map.last_synced_hash:
                                # Conflict: modified locally but deleted in Google
                                self.repo.create_conflict(
                                    user_id=user_id,
                                    connection_id=conn.id,
                                    local_event_id=local_ev.id,
                                    google_event_id=g_id,
                                    google_calendar_id=cal_id,
                                    conflict_type="MODIFIED_LOCAL_DELETED_REMOTE",
                                    local_snapshot=json.dumps(self._serialize_local_event(local_ev)),
                                    remote_snapshot=json.dumps(g_item),
                                )
                                conflicts_count += 1
                                continue
                            self.db.delete(local_ev)
                        self.repo.delete_event_mapping(existing_map)
                        pulled += 1
                    continue

                mapping = self.repo.get_mapping_by_google_id(conn.id, g_id)
                if not mapping:
                    # Import as new DayFlow CalendarEvent
                    new_ev = self._create_local_event_from_google(user_id, g_item)
                    self.db.add(new_ev)
                    self.db.commit()
                    self.db.refresh(new_ev)

                    self.repo.create_event_mapping(
                        connection_id=conn.id,
                        user_id=user_id,
                        event_id=new_ev.id,
                        google_event_id=g_id,
                        google_calendar_id=cal_id,
                        etag=g_item.get("etag"),
                        last_synced_hash=self._calculate_event_hash(new_ev),
                    )
                    pulled += 1
                else:
                    # Check if Google update needs syncing locally
                    local_ev = self.db.get(CalendarEvent, mapping.event_id)
                    if local_ev:
                        current_local_hash = self._calculate_event_hash(local_ev)
                        if mapping.last_synced_hash and current_local_hash != mapping.last_synced_hash and g_item.get("etag") != mapping.etag:
                            # Conflict: modified both locally and remotely
                            self.repo.create_conflict(
                                user_id=user_id,
                                connection_id=conn.id,
                                local_event_id=local_ev.id,
                                google_event_id=g_id,
                                google_calendar_id=cal_id,
                                conflict_type="MODIFIED_BOTH",
                                local_snapshot=json.dumps(self._serialize_local_event(local_ev)),
                                remote_snapshot=json.dumps(g_item),
                                remote_etag=g_item.get("etag"),
                            )
                            conflicts_count += 1
                            continue

                        self._apply_google_data_to_local(local_ev, g_item)
                        self.db.commit()
                        mapping.last_synced_hash = self._calculate_event_hash(local_ev)
                        mapping.etag = g_item.get("etag")
                        self.db.commit()
                        pulled += 1

            conn.last_synced_at = datetime.now(timezone.utc)
            conn.last_sync_status = "SUCCESS"
            conn.last_sync_error = None
            self.db.commit()

            return GoogleCalendarSyncResponse(
                status="SUCCESS",
                synced_events_count=pulled + pushed,
                pulled_from_google=pulled,
                pushed_to_google=pushed,
                conflicts_detected=conflicts_count,
                errors=errors,
            )
        except Exception as e:
            conn.last_sync_status = "FAILED"
            conn.last_sync_error = str(e)
            self.db.commit()
            return GoogleCalendarSyncResponse(
                status="FAILED",
                synced_events_count=0,
                pulled_from_google=0,
                pushed_to_google=0,
                conflicts_detected=0,
                errors=[str(e)],
            )

    def _get_single_google_event(self, token: str, cal_id: str, google_event_id: str) -> Optional[dict]:
        if token.startswith("mock_"):
            return None
        headers = {"Authorization": f"Bearer {token}"}
        try:
            with httpx.Client(timeout=5) as client:
                res = client.get(f"{GOOGLE_CALENDAR_API_BASE}/calendars/{urllib.parse.quote(cal_id)}/events/{google_event_id}", headers=headers)
                if res.status_code == 200:
                    return res.json()
        except Exception:
            pass
        return None

    def _serialize_local_event(self, ev: CalendarEvent) -> dict:
        return {
            "id": str(ev.id),
            "title": ev.title,
            "description": ev.description,
            "location": ev.location,
            "is_all_day": ev.is_all_day,
            "start_at": ev.start_at.isoformat() if ev.start_at else None,
            "end_at": ev.end_at.isoformat() if ev.end_at else None,
            "start_date": ev.start_date.isoformat() if ev.start_date else None,
            "end_date": ev.end_date.isoformat() if ev.end_date else None,
        }

    # ---------------- Conflict Management Methods ----------------

    def list_conflicts(self, user_id: uuid.UUID, status: Optional[str] = "PENDING") -> List[Any]:
        return self.repo.get_conflicts_by_user(user_id, status=status)

    def resolve_conflict(
        self,
        user_id: uuid.UUID,
        conflict_id: uuid.UUID,
        resolution: str,
        merged_data: Optional[dict] = None,
    ) -> bool:
        """Resolves conflict with KEEP_LOCAL, KEEP_GOOGLE, or MERGE resolution."""
        conflict = self.repo.get_conflict_by_id(conflict_id, user_id)
        if not conflict:
            raise ValueError("Conflict not found or access denied")
        if conflict.status == "RESOLVED":
            return True

        conn = self.repo.get_google_connection(user_id)
        if not conn:
            raise ValueError("Google connection not found")

        access_token = self.refresh_access_token_if_needed(conn)
        cal_id = conflict.google_calendar_id
        g_id = conflict.google_event_id
        local_ev = self.db.get(CalendarEvent, conflict.local_event_id) if conflict.local_event_id else None

        remote_json = json.loads(conflict.remote_snapshot) if conflict.remote_snapshot else {}

        if resolution == "KEEP_LOCAL":
            if local_ev:
                # Push local event over Google
                self._update_google_event(access_token, cal_id, g_id, local_ev)
                mapping = self.repo.get_mapping_by_google_id(conn.id, g_id)
                if mapping:
                    mapping.last_synced_hash = self._calculate_event_hash(local_ev)
                    self.db.commit()

        elif resolution == "KEEP_GOOGLE":
            if local_ev:
                self._apply_google_data_to_local(local_ev, remote_json)
                self.db.commit()
                mapping = self.repo.get_mapping_by_google_id(conn.id, g_id)
                if mapping:
                    mapping.last_synced_hash = self._calculate_event_hash(local_ev)
                    mapping.etag = conflict.remote_etag
                    self.db.commit()
            elif remote_json.get("status") != "cancelled":
                new_ev = self._create_local_event_from_google(user_id, remote_json)
                self.db.add(new_ev)
                self.db.commit()
                self.db.refresh(new_ev)
                self.repo.create_event_mapping(
                    connection_id=conn.id,
                    user_id=user_id,
                    event_id=new_ev.id,
                    google_event_id=g_id,
                    google_calendar_id=cal_id,
                    etag=conflict.remote_etag,
                    last_synced_hash=self._calculate_event_hash(new_ev),
                )

        elif resolution == "MERGE":
            if not merged_data:
                raise ValueError("merged_data required for MERGE resolution")
            if local_ev:
                if "title" in merged_data:
                    local_ev.title = merged_data["title"]
                if "description" in merged_data:
                    local_ev.description = merged_data["description"]
                if "location" in merged_data:
                    local_ev.location = merged_data["location"]
                self.db.commit()

                # Push merged state to Google
                self._update_google_event(access_token, cal_id, g_id, local_ev)
                mapping = self.repo.get_mapping_by_google_id(conn.id, g_id)
                if mapping:
                    mapping.last_synced_hash = self._calculate_event_hash(local_ev)
                    self.db.commit()

        self.repo.update_conflict_status(conflict, status="RESOLVED", resolution_choice=resolution)
        return True


    def _calculate_event_hash(self, ev: CalendarEvent) -> str:
        s = f"{ev.title}|{ev.description}|{ev.start_at}|{ev.end_at}|{ev.is_all_day}|{ev.location}"
        return hashlib.sha256(s.encode("utf-8")).hexdigest()

    def _create_google_event(self, token: str, cal_id: str, ev: CalendarEvent) -> str:
        if token.startswith("mock_"):
            return f"gcal_{ev.id}_{secrets.token_hex(4)}"

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = self._build_google_event_payload(ev)
        with httpx.Client(timeout=10) as client:
            res = client.post(f"{GOOGLE_CALENDAR_API_BASE}/calendars/{urllib.parse.quote(cal_id)}/events", headers=headers, json=payload)
            if res.status_code in (200, 201):
                return res.json().get("id", str(uuid.uuid4()))
            raise ValueError(f"Failed to create Google event: {res.text}")

    def _update_google_event(self, token: str, cal_id: str, google_event_id: str, ev: CalendarEvent) -> None:
        if token.startswith("mock_"):
            return
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = self._build_google_event_payload(ev)
        with httpx.Client(timeout=10) as client:
            client.patch(f"{GOOGLE_CALENDAR_API_BASE}/calendars/{urllib.parse.quote(cal_id)}/events/{google_event_id}", headers=headers, json=payload)

    def _fetch_google_events(self, token: str, cal_id: str, sync_token: Optional[str]) -> List[dict]:
        if token.startswith("mock_"):
            return []
        headers = {"Authorization": f"Bearer {token}"}
        params = {"maxResults": 250, "singleEvents": True}
        if sync_token:
            params["syncToken"] = sync_token

        with httpx.Client(timeout=10) as client:
            res = client.get(f"{GOOGLE_CALENDAR_API_BASE}/calendars/{urllib.parse.quote(cal_id)}/events", headers=headers, params=params)
            if res.status_code == 200:
                return res.json().get("items", [])
            elif res.status_code == 410:
                # Sync token expired: full sync recovery
                return self._fetch_google_events(token, cal_id, None)
            return []

    def _build_google_event_payload(self, ev: CalendarEvent) -> dict:
        payload: Dict[str, Any] = {
            "summary": ev.title,
            "description": ev.description or "",
            "location": ev.location or "",
        }
        if ev.is_all_day:
            payload["start"] = {"date": ev.start_date.isoformat() if ev.start_date else datetime.now(timezone.utc).date().isoformat()}
            payload["end"] = {"date": ev.end_date.isoformat() if ev.end_date else datetime.now(timezone.utc).date().isoformat()}
        else:
            payload["start"] = {"dateTime": ev.start_at.isoformat() if ev.start_at else datetime.now(timezone.utc).isoformat()}
            payload["end"] = {"dateTime": ev.end_at.isoformat() if ev.end_at else datetime.now(timezone.utc).isoformat()}
        return payload

    def _create_local_event_from_google(self, user_id: uuid.UUID, g_item: dict) -> CalendarEvent:
        title = g_item.get("summary", "Google Event")
        desc = g_item.get("description")
        loc = g_item.get("location")
        start = g_item.get("start", {})
        end = g_item.get("end", {})

        is_all_day = "date" in start
        if is_all_day:
            start_d = datetime.fromisoformat(start["date"]).date()
            end_d = datetime.fromisoformat(end["date"]).date()
            return CalendarEvent(
                user_id=user_id,
                title=title,
                description=desc,
                location=loc,
                is_all_day=True,
                start_date=start_d,
                end_date=end_d,
            )
        else:
            start_dt = datetime.fromisoformat(start.get("dateTime", datetime.now(timezone.utc).isoformat()))
            end_dt = datetime.fromisoformat(end.get("dateTime", datetime.now(timezone.utc).isoformat()))
            return CalendarEvent(
                user_id=user_id,
                title=title,
                description=desc,
                location=loc,
                is_all_day=False,
                start_at=start_dt,
                end_at=end_dt,
            )

    def _apply_google_data_to_local(self, ev: CalendarEvent, g_item: dict) -> None:
        ev.title = g_item.get("summary", ev.title)
        ev.description = g_item.get("description", ev.description)
        ev.location = g_item.get("location", ev.location)

    def _to_connection_response(self, conn: GoogleCalendarConnection) -> GoogleCalendarConnectionResponse:
        return GoogleCalendarConnectionResponse(
            id=conn.id,
            google_email=conn.google_email,
            selected_calendar_id=conn.selected_calendar_id,
            selected_calendar_name=conn.selected_calendar_name,
            sync_enabled=conn.sync_enabled,
            last_synced_at=conn.last_synced_at,
            last_sync_status=conn.last_sync_status,
            last_sync_error=conn.last_sync_error,
            created_at=conn.created_at,
            updated_at=conn.updated_at,
        )


class AutomationService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = IntegrationRepository(db)

    def get_user_rules(self, user_id: uuid.UUID) -> List[AutomationRuleResponse]:
        rules = self.repo.get_automation_rules_by_user(user_id)
        return [self._to_rule_response(r) for r in rules]

    def create_rule(self, user_id: uuid.UUID, data: AutomationRuleCreate) -> AutomationRuleResponse:
        rule = self.repo.create_automation_rule(
            user_id=user_id,
            name=data.name,
            trigger_type=data.trigger_type,
            trigger_config=data.trigger_config,
            conditions=[c.model_dump() for c in data.conditions],
            actions=[a.model_dump() for a in data.actions],
            description=data.description,
            is_active=data.is_active,
        )
        return self._to_rule_response(rule)

    def update_rule(self, user_id: uuid.UUID, rule_id: uuid.UUID, data: AutomationRuleUpdate) -> Optional[AutomationRuleResponse]:
        rule = self.repo.get_automation_rule_by_id(rule_id, user_id)
        if not rule:
            return None
        updated = self.repo.update_automation_rule(
            rule,
            name=data.name,
            description=data.description,
            is_active=data.is_active,
            trigger_type=data.trigger_type,
            trigger_config=data.trigger_config,
            conditions=[c.model_dump() for c in data.conditions] if data.conditions is not None else None,
            actions=[a.model_dump() for a in data.actions] if data.actions is not None else None,
        )
        return self._to_rule_response(updated)

    def delete_rule(self, user_id: uuid.UUID, rule_id: uuid.UUID) -> bool:
        rule = self.repo.get_automation_rule_by_id(rule_id, user_id)
        if not rule:
            return False
        self.repo.delete_automation_rule(rule)
        return True

    def get_user_executions(self, user_id: uuid.UUID, limit: int = 50) -> List[AutomationExecutionResponse]:
        execs = self.repo.get_executions_by_user(user_id, limit)
        return [
            AutomationExecutionResponse(
                id=e.id,
                rule_id=e.rule_id,
                trigger_event=e.trigger_event,
                dedup_key=e.dedup_key,
                status=e.status,
                action_results=json.loads(e.action_results) if isinstance(e.action_results, str) else e.action_results,
                error_message=e.error_message,
                execution_time_ms=e.execution_time_ms,
                created_at=e.created_at,
            )
            for e in execs
        ]

    def trigger_event(self, trigger_type: str, event_context: Dict[str, Any], user_id: uuid.UUID, dedup_key: Optional[str] = None) -> int:
        """Evaluates active automation rules for a given trigger event and safely executes valid actions with concurrency protection."""
        active_rules = self.repo.get_active_automation_rules_by_trigger(trigger_type)
        executed_count = 0

        for rule in active_rules:
            if rule.user_id != user_id:
                continue

            # Pre-check: if dedup_key already recorded, skip immediately
            if dedup_key and self.repo.has_execution_record(rule.id, dedup_key):
                continue

            t0 = time.time()
            try:
                # 1. Condition evaluation
                conditions = json.loads(rule.conditions) if isinstance(rule.conditions, str) else rule.conditions
                if not self._evaluate_conditions(conditions, event_context):
                    continue

                # 2. Concurrency claim for non-null dedup_key to prevent race conditions across parallel workers
                execution = None
                if dedup_key is not None:
                    execution = self.repo.claim_automation_execution(
                        rule_id=rule.id,
                        user_id=user_id,
                        trigger_event=trigger_type,
                        dedup_key=dedup_key,
                    )
                    if execution is None:
                        # Another concurrent worker already claimed or finished this (rule_id, dedup_key)
                        continue

                # 3. Action execution with loop prevention & transaction safety
                actions = json.loads(rule.actions) if isinstance(rule.actions, str) else rule.actions
                results = self._execute_actions(actions, event_context, user_id)

                elapsed_ms = int((time.time() - t0) * 1000)
                if execution is not None:
                    # Update claimed execution
                    execution.status = "SUCCESS"
                    execution.action_results = json.dumps(results)
                    execution.execution_time_ms = elapsed_ms
                else:
                    # For NULL dedup_key, record execution directly
                    self.repo.create_automation_execution(
                        rule_id=rule.id,
                        user_id=user_id,
                        trigger_event=trigger_type,
                        status="SUCCESS",
                        action_results=results,
                        dedup_key=dedup_key,
                        execution_time_ms=elapsed_ms,
                        commit=False,
                    )

                rule.last_triggered_at = datetime.now(timezone.utc)
                rule.execution_count += 1
                self.db.commit()
                executed_count += 1

            except Exception as e:
                elapsed_ms = int((time.time() - t0) * 1000)
                if execution is not None:
                    execution.status = "FAILED"
                    execution.error_message = str(e)
                    execution.execution_time_ms = elapsed_ms
                else:
                    self.repo.create_automation_execution(
                        rule_id=rule.id,
                        user_id=user_id,
                        trigger_event=trigger_type,
                        status="FAILED",
                        action_results=[],
                        dedup_key=dedup_key,
                        error_message=str(e),
                        execution_time_ms=elapsed_ms,
                        commit=False,
                    )
                self.db.commit()

        return executed_count

    def _evaluate_single_condition(self, c: dict, context: dict) -> bool:
        field = c.get("field")
        op = c.get("operator")
        target = c.get("value")
        actual = context.get(field)

        if op == "EQUALS":
            return str(actual) == str(target)
        elif op == "NOT_EQUALS":
            return str(actual) != str(target)
        elif op == "GREATER_THAN":
            try:
                return float(actual) > float(target)
            except Exception:
                return False
        elif op == "LESS_THAN":
            try:
                return float(actual) < float(target)
            except Exception:
                return False
        elif op == "CONTAINS":
            return target in str(actual) if target is not None and actual is not None else False
        return True

    def _evaluate_conditions(self, conditions: list, context: dict) -> bool:
        if not conditions:
            return True

        for item in conditions:
            # Check if this item is a condition group
            if isinstance(item, dict) and "logical_operator" in item:
                group_op = item.get("logical_operator", "AND").upper()
                sub_conds = item.get("conditions", [])
                if not sub_conds:
                    continue

                if group_op == "OR":
                    matched_any = any(self._evaluate_single_condition(sc, context) for sc in sub_conds)
                    if not matched_any:
                        return False
                else:  # AND
                    matched_all = all(self._evaluate_single_condition(sc, context) for sc in sub_conds)
                    if not matched_all:
                        return False
            elif isinstance(item, dict):
                # Flat single condition item
                if not self._evaluate_single_condition(item, context):
                    return False

        return True

    def _execute_actions(self, actions: list, context: dict, user_id: uuid.UUID) -> list:
        results = []
        # Max action count limit to prevent runaways
        for a in actions[:10]:
            action_type = a.get("action_type")
            params = a.get("params", {})

            if action_type == "CREATE_NOTIFICATION":
                title = params.get("title", "Automation Alert")
                message = params.get("message", "Triggered by DayFlow automation rule")
                notif = Notification(
                    user_id=user_id,
                    title=title,
                    message=message,
                    type="SYSTEM",
                )
                self.db.add(notif)
                self.db.commit()
                results.append({"action": action_type, "status": "SUCCESS", "id": str(notif.id)})

            elif action_type == "SEND_EMAIL":
                recipient = params.get("recipient_email")
                if not recipient:
                    from app.models.user import User
                    u = self.db.get(User, user_id)
                    recipient = u.email if u else None

                subject = params.get("subject", "DayFlow Automation Notification")
                body = params.get("body", "Triggered by DayFlow automation rule")

                if recipient:
                    delivery = EmailDelivery(
                        user_id=user_id,
                        recipient_email=recipient,
                        subject=subject,
                        body=body,
                        status="PENDING",
                        attempts=0,
                        next_retry_at=datetime.now(timezone.utc),
                    )
                    self.db.add(delivery)
                    self.db.commit()
                    results.append({"action": action_type, "status": "SUCCESS", "delivery_id": str(delivery.id)})
                else:
                    results.append({"action": action_type, "status": "SKIPPED", "error": "No recipient email"})

            elif action_type == "CREATE_TASK":
                title = params.get("title", "Automated Task")
                desc = params.get("description", "Created via DayFlow automation engine")
                priority = params.get("priority", "MEDIUM")
                task = Task(
                    user_id=user_id,
                    title=title,
                    description=desc,
                    priority=priority,
                    status="TODO",
                )
                self.db.add(task)
                self.db.commit()
                results.append({"action": action_type, "status": "SUCCESS", "id": str(task.id)})

            elif action_type == "UPDATE_TASK_PRIORITY":
                task_id = context.get("task_id")
                new_p = params.get("priority", "HIGH")
                if task_id:
                    t = self.db.get(Task, uuid.UUID(str(task_id)))
                    if t and t.user_id == user_id:
                        t.priority = new_p
                        self.db.commit()
                        results.append({"action": action_type, "status": "SUCCESS", "task_id": str(task_id)})

            elif action_type == "UPDATE_TASK_STATUS":
                task_id = context.get("task_id")
                new_s = params.get("status", "COMPLETED")
                if task_id:
                    t = self.db.get(Task, uuid.UUID(str(task_id)))
                    if t and t.user_id == user_id:
                        t.status = new_s
                        if new_s == "COMPLETED":
                            t.completed_at = datetime.now(timezone.utc)
                        self.db.commit()
                        results.append({"action": action_type, "status": "SUCCESS", "task_id": str(task_id)})

            elif action_type == "ADD_TASK_TO_PROJECT":
                task_id = context.get("task_id")
                project_id = params.get("project_id")
                if task_id and project_id:
                    t = self.db.get(Task, uuid.UUID(str(task_id)))
                    if t and t.user_id == user_id:
                        t.project_id = uuid.UUID(str(project_id))
                        self.db.commit()
                        results.append({"action": action_type, "status": "SUCCESS", "task_id": str(task_id), "project_id": str(project_id)})

            elif action_type == "CREATE_REMINDER":
                title = params.get("title", "Automated Reminder")
                desc = params.get("description")
                scheduled_mins = int(params.get("scheduled_in_minutes", 60))
                now = datetime.now(timezone.utc)
                reminder = Reminder(
                    user_id=user_id,
                    title=title,
                    description=desc,
                    scheduled_at=now + timedelta(minutes=scheduled_mins),
                    delivery_channels="IN_APP,EMAIL",
                    status="PENDING",
                )
                self.db.add(reminder)
                self.db.commit()
                results.append({"action": action_type, "status": "SUCCESS", "reminder_id": str(reminder.id)})

            elif action_type == "CREATE_CALENDAR_EVENT":
                title = params.get("title", "Automated Event")
                desc = params.get("description")
                now = datetime.now(timezone.utc)
                event = CalendarEvent(
                    user_id=user_id,
                    title=title,
                    description=desc,
                    start_at=now,
                    end_at=now + timedelta(hours=1),
                )
                self.db.add(event)
                self.db.commit()
                results.append({"action": action_type, "status": "SUCCESS", "id": str(event.id)})

            elif action_type == "ADD_NOTE":
                from app.models.note import Note
                title = params.get("title", "Automated Note")
                content = params.get("content", "Generated via DayFlow automation engine")
                note = Note(
                    user_id=user_id,
                    title=title,
                    content=content,
                )
                self.db.add(note)
                self.db.commit()
                results.append({"action": action_type, "status": "SUCCESS", "note_id": str(note.id)})

        return results

    def _to_rule_response(self, r: AutomationRule) -> AutomationRuleResponse:
        return AutomationRuleResponse(
            id=r.id,
            user_id=r.user_id,
            name=r.name,
            description=r.description,
            is_active=r.is_active,
            trigger_type=r.trigger_type,
            trigger_config=json.loads(r.trigger_config) if isinstance(r.trigger_config, str) else r.trigger_config,
            conditions=json.loads(r.conditions) if isinstance(r.conditions, str) else r.conditions,
            actions=json.loads(r.actions) if isinstance(r.actions, str) else r.actions,
            last_triggered_at=r.last_triggered_at,
            execution_count=r.execution_count,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )


class IntelligenceService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = IntegrationRepository(db)

    def get_dashboard_insights(self, user_id: uuid.UUID) -> InsightsDashboardResponse:
        """Calculates deterministic productivity metrics, multi-currency financial insights, and actionable recommendations."""
        prod = self.calculate_productivity_overview(user_id)
        fin = self.calculate_financial_insights(user_id)
        recs = self.generate_and_get_recommendations(user_id, prod, fin)

        return InsightsDashboardResponse(
            productivity=prod,
            finance=fin,
            recommendations=recs,
        )

    def calculate_productivity_overview(self, user_id: uuid.UUID) -> ProductivityInsightsOverview:
        now = datetime.now(timezone.utc)
        thirty_days_ago = now - timedelta(days=30)

        # Tasks
        tasks = self.db.execute(select(Task).where(Task.user_id == user_id)).scalars().all()
        total_created = len(tasks)
        completed_tasks = [t for t in tasks if t.status == TaskStatus.COMPLETED]
        total_completed = len(completed_tasks)
        completion_rate = round((total_completed / total_created) * 100, 1) if total_created > 0 else 0.0

        def _get_due_date(t: Task) -> Optional[date]:
            if not t.due_date:
                return None
            if isinstance(t.due_date, datetime):
                return t.due_date.date()
            return t.due_date

        today_d = now.date()
        overdue_tasks = [t for t in tasks if t.status != TaskStatus.COMPLETED and _get_due_date(t) and _get_due_date(t) < today_d]
        overdue_count = len(overdue_tasks)
        overdue_rate = round((overdue_count / total_created) * 100, 1) if total_created > 0 else 0.0

        # Focus sessions
        sessions = self.db.execute(
            select(FocusSession).where(
                and_(
                    FocusSession.user_id == user_id,
                    FocusSession.created_at >= thirty_days_ago,
                )
            )
        ).scalars().all()
        focus_count = len(sessions)
        completed_sessions = [s for s in sessions if s.status == "COMPLETED"]
        completed_focus_count = len(completed_sessions)
        abandoned_focus_count = sum(1 for s in sessions if s.status == "ABANDONED")
        focus_completion_rate = round((completed_focus_count / focus_count) * 100, 1) if focus_count > 0 else 0.0

        total_focus_secs = sum(s.actual_duration_seconds or s.planned_duration_seconds for s in sessions)
        total_focus_minutes = total_focus_secs // 60
        avg_focus_mins = round(total_focus_minutes / focus_count, 1) if focus_count > 0 else 0.0

        # Goals and Velocity
        goals = self.db.execute(select(Goal).where(Goal.user_id == user_id)).scalars().all()
        active_goals = [g for g in goals if g.status in (GoalStatus.ACTIVE, "IN_PROGRESS", GoalStatus.IN_PROGRESS)]
        active_goals_count = len(active_goals)
        avg_goal_progress = round(sum(float(g.current_progress or g.progress_percentage or 0) for g in active_goals) / active_goals_count, 1) if active_goals_count > 0 else 0.0

        goal_velocities = []
        for g in active_goals:
            # Calculate historical progress points per week from creation or start_date
            prog = float(g.current_progress or g.progress_percentage or 0)
            created_d = g.created_at.date() if g.created_at else now.date()
            days_active = max(1, (now.date() - created_d).days)
            weeks_active = days_active / 7.0
            velocity_per_week = round(prog / weeks_active, 1) if weeks_active > 0 else 0.0

            # Target date evaluation & estimated completion date
            est_date_str = None
            is_at_risk = False
            if prog < 100.0 and velocity_per_week > 0:
                remaining_points = 100.0 - prog
                weeks_needed = remaining_points / velocity_per_week
                est_d = now.date() + timedelta(days=int(weeks_needed * 7))
                est_date_str = est_d.isoformat()
                if g.target_date and est_d > g.target_date:
                    is_at_risk = True
            elif g.target_date and g.target_date < now.date() and prog < 100.0:
                is_at_risk = True

            goal_velocities.append(
                {
                    "goal_id": g.id,
                    "goal_title": g.title,
                    "current_progress": prog,
                    "target_date": g.target_date,
                    "velocity_per_week": velocity_per_week,
                    "estimated_completion_date": est_date_str,
                    "is_at_risk": is_at_risk,
                    "status": str(g.status.value if hasattr(g.status, "value") else g.status),
                }
            )

        # Calendar Workload (Daily over next 7 days and weekly total)
        calendar_workload_daily = []
        total_scheduled_minutes = 0

        cal_events = self.db.execute(
            select(CalendarEvent).where(
                and_(
                    CalendarEvent.user_id == user_id,
                    CalendarEvent.start_at >= now - timedelta(days=1),
                    CalendarEvent.start_at <= now + timedelta(days=7),
                )
            )
        ).scalars().all()

        for d in range(7):
            target_d = (now + timedelta(days=d)).date()
            day_events = [
                ev for ev in cal_events
                if (ev.start_at and ev.start_at.date() == target_d) or (ev.start_date and ev.start_date == target_d)
            ]
            day_mins = 0
            # Detect overlapping events
            timed_ranges = []
            for ev in day_events:
                if ev.start_at and ev.end_at:
                    dur = int((ev.end_at - ev.start_at).total_seconds() // 60)
                    day_mins += max(0, dur)
                    timed_ranges.append((ev.start_at, ev.end_at))
                elif ev.is_all_day:
                    day_mins += 480  # standard 8h allocation

            overlaps = 0
            for i in range(len(timed_ranges)):
                for j in range(i + 1, len(timed_ranges)):
                    s1, e1 = timed_ranges[i]
                    s2, e2 = timed_ranges[j]
                    if max(s1, s2) < min(e1, e2):
                        overlaps += 1

            total_scheduled_minutes += day_mins
            calendar_workload_daily.append(
                {
                    "date": target_d.isoformat(),
                    "total_events": len(day_events),
                    "scheduled_minutes": day_mins,
                    "overlapping_event_count": overlaps,
                }
            )

        calendar_workload_weekly_hours = round(total_scheduled_minutes / 60.0, 1)

        # 7-day Daily Trends
        daily_trends = []
        for d in range(6, -1, -1):
            day_target = (now - timedelta(days=d)).date()
            day_completed = sum(1 for t in completed_tasks if t.completed_at and t.completed_at.date() == day_target)
            day_overdue = sum(1 for t in overdue_tasks if _get_due_date(t) == day_target)
            day_focus_secs = sum((s.actual_duration_seconds or s.planned_duration_seconds) for s in sessions if s.created_at and s.created_at.date() == day_target)
            daily_trends.append(
                ProductivityTrendPoint(
                    date=day_target.isoformat(),
                    tasks_completed=day_completed,
                    tasks_overdue=day_overdue,
                    focus_minutes=day_focus_secs // 60,
                )
            )

        # Category distribution
        cat_counts: Dict[Optional[uuid.UUID], int] = {}
        for t in completed_tasks:
            cat_counts[t.category_id] = cat_counts.get(t.category_id, 0) + 1

        from app.models.category import Category
        cat_distribution = []
        for cat_id, count in cat_counts.items():
            name = "Uncategorized"
            color = "#64748b"
            if cat_id:
                cat_obj = self.db.get(Category, cat_id)
                if cat_obj:
                    name = cat_obj.name
                    color = cat_obj.color
            cat_distribution.append(
                CategoryProductivityItem(
                    category_id=str(cat_id) if cat_id else None,
                    category_name=name,
                    color=color,
                    completed_tasks=count,
                )
            )

        from app.schemas.integration import CalendarWorkloadItem, GoalVelocityItem
        return ProductivityInsightsOverview(
            completion_rate=completion_rate,
            total_completed=total_completed,
            total_created=total_created,
            overdue_count=overdue_count,
            overdue_rate=overdue_rate,
            total_focus_minutes=total_focus_minutes,
            avg_focus_session_duration=avg_focus_mins,
            focus_sessions_count=focus_count,
            focus_completion_rate=focus_completion_rate,
            completed_focus_sessions=completed_focus_count,
            abandoned_focus_sessions=abandoned_focus_count,
            calendar_workload_daily=[CalendarWorkloadItem(**cw) for cw in calendar_workload_daily],
            calendar_workload_weekly_hours=calendar_workload_weekly_hours,
            goal_velocities=[GoalVelocityItem(**gv) for gv in goal_velocities],
            active_goals_count=active_goals_count,
            avg_goal_progress=avg_goal_progress,
            daily_trends=daily_trends,
            category_distribution=cat_distribution,
        )

    def calculate_financial_insights(self, user_id: uuid.UUID) -> List[FinancialInsightOverview]:
        """Calculates financial health metrics strictly partitioned by currency code."""
        accounts = self.db.execute(select(FinancialAccount).where(FinancialAccount.user_id == user_id)).scalars().all()
        currencies = list(set(a.currency for a in accounts))
        if not currencies:
            return []

        now = datetime.now(timezone.utc)
        today = date.today()
        curr_year = today.year
        curr_month = today.month
        prev_month = 12 if curr_month == 1 else curr_month - 1
        prev_year = curr_year - 1 if curr_month == 1 else curr_year

        insights = []
        for cur in currencies:
            # Current month transactions (excluding transfers and voided)
            curr_txs = self.db.execute(
                select(FinancialTransaction).where(
                    and_(
                        FinancialTransaction.user_id == user_id,
                        FinancialTransaction.currency == cur,
                        FinancialTransaction.is_voided == False,
                        FinancialTransaction.transfer_id.is_(None),
                        func.extract("year", FinancialTransaction.transaction_date) == curr_year,
                        func.extract("month", FinancialTransaction.transaction_date) == curr_month,
                    )
                )
            ).unique().scalars().all()

            # Previous month transactions
            prev_txs = self.db.execute(
                select(FinancialTransaction).where(
                    and_(
                        FinancialTransaction.user_id == user_id,
                        FinancialTransaction.currency == cur,
                        FinancialTransaction.is_voided == False,
                        FinancialTransaction.transfer_id.is_(None),
                        func.extract("year", FinancialTransaction.transaction_date) == prev_year,
                        func.extract("month", FinancialTransaction.transaction_date) == prev_month,
                    )
                )
            ).unique().scalars().all()

            curr_spent = float(sum(t.amount for t in curr_txs if t.transaction_type == FinancialTransactionType.EXPENSE))
            curr_income = float(sum(t.amount for t in curr_txs if t.transaction_type == FinancialTransactionType.INCOME))
            prev_spent = float(sum(t.amount for t in prev_txs if t.transaction_type == FinancialTransactionType.EXPENSE))

            spending_change_pct = round(((curr_spent - prev_spent) / prev_spent) * 100, 1) if prev_spent > 0 else 0.0
            savings_rate = round(((curr_income - curr_spent) / curr_income) * 100, 1) if curr_income > 0 else 0.0

            # Top spending category
            cat_totals: Dict[str, float] = {}
            for t in curr_txs:
                if t.transaction_type == FinancialTransactionType.EXPENSE:
                    name = t.category.name if t.category else "Uncategorized"
                    cat_totals[name] = cat_totals.get(name, 0.0) + float(t.amount)

            top_cat = None
            top_cat_amount = 0.0
            if cat_totals:
                top_cat = max(cat_totals.items(), key=lambda x: x[1])[0]
                top_cat_amount = cat_totals[top_cat]

            insights.append(
                FinancialInsightOverview(
                    currency=cur,
                    monthly_spending=curr_spent,
                    previous_month_spending=prev_spent,
                    spending_change_pct=spending_change_pct,
                    monthly_income=curr_income,
                    savings_rate_pct=savings_rate,
                    top_spending_category=top_cat,
                    top_category_amount=top_cat_amount,
                )
            )

        return insights

    def generate_and_get_recommendations(
        self,
        user_id: uuid.UUID,
        prod: ProductivityInsightsOverview,
        fin: List[FinancialInsightOverview],
    ) -> List[RecommendationResponse]:
        """Generates explainable, evidence-backed productivity & finance recommendations."""
        # 1. Overdue tasks recommendation
        if prod.overdue_count > 0:
            self.repo.upsert_recommendation(
                user_id=user_id,
                category="PRODUCTIVITY",
                title="Review overdue tasks",
                explanation=f"You currently have {prod.overdue_count} overdue task(s). Rescheduling or addressing them improves planning clarity.",
                evidence=f"{prod.overdue_count} overdue tasks ({prod.overdue_rate}% of all tasks)",
                suggested_action="Review and adjust due dates on overdue tasks",
                priority="HIGH" if prod.overdue_count >= 3 else "MEDIUM",
                dedup_key="rec_overdue_tasks",
            )

        # 2. Focus habits recommendation
        if prod.total_focus_minutes < 60 and prod.total_completed > 5:
            self.repo.upsert_recommendation(
                user_id=user_id,
                category="FOCUS",
                title="Schedule dedicated focus blocks",
                explanation="Dedicated Pomodoro sessions help reduce context switching on high-priority tasks.",
                evidence=f"{prod.total_focus_minutes} focus minutes recorded over the last 30 days",
                suggested_action="Start a 25-minute Pomodoro session on your top task",
                priority="MEDIUM",
                dedup_key="rec_focus_habits",
            )

        # 3. Goal progress recommendation
        if prod.active_goals_count > 0 and prod.avg_goal_progress < 25.0:
            self.repo.upsert_recommendation(
                user_id=user_id,
                category="GOAL",
                title="Accelerate milestone execution",
                explanation="Active goals with early progress benefit from breaking objectives into smaller weekly actions.",
                evidence=f"Average progress across {prod.active_goals_count} active goal(s) is {prod.avg_goal_progress}%",
                suggested_action="Link actionable subtasks to your upcoming goal milestone",
                priority="MEDIUM",
                dedup_key="rec_goal_velocity",
            )

        # 4. Financial budget recommendation
        for f in fin:
            if f.spending_change_pct > 20.0 and f.monthly_spending > 100.0:
                self.repo.upsert_recommendation(
                    user_id=user_id,
                    category="FINANCE",
                    title=f"Review spending pace ({f.currency})",
                    explanation=f"Your {f.currency} monthly spending has increased by {f.spending_change_pct}% compared with the prior month.",
                    evidence=f"{f.currency} {f.monthly_spending:.2f} spent this month vs {f.currency} {f.previous_month_spending:.2f} prior month",
                    suggested_action=f"Check {f.top_spending_category or 'top category'} expenses and budget allocation",
                    priority="HIGH" if f.spending_change_pct > 50.0 else "MEDIUM",
                    dedup_key=f"rec_spending_increase_{f.currency}",
                )

        recs = self.repo.get_recommendations_by_user(user_id)
        return [
            RecommendationResponse(
                id=r.id,
                category=r.category,
                title=r.title,
                explanation=r.explanation,
                evidence=r.evidence,
                suggested_action=r.suggested_action,
                priority=r.priority,
                is_dismissed=r.is_dismissed,
                is_completed=r.is_completed,
                created_at=r.created_at,
            )
            for r in recs
        ]

    def dismiss_recommendation(self, user_id: uuid.UUID, rec_id: uuid.UUID) -> bool:
        rec = self.repo.get_recommendation_by_id(rec_id, user_id)
        if not rec:
            return False
        rec.is_dismissed = True
        rec.dismissed_at = datetime.now(timezone.utc)
        self.db.commit()
        return True
