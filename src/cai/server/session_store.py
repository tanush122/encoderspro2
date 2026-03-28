import os
from cai.core.session_service import SessionService

# Global singleton SessionService handling all concurrent Pentellia agents.
# Override the concurrent session cap with CAI_MAX_SESSIONS (default: 100).
_max_sessions = int(os.getenv("CAI_MAX_SESSIONS", "100"))
session_store = SessionService(max_concurrent=_max_sessions)
