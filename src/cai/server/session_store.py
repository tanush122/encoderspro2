from cai.core.session_service import SessionService

# Global singleton SessionService handling all concurrent Pentellia agents
session_store = SessionService(max_concurrent=100)
