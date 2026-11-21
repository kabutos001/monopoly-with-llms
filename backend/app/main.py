from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .errors import register_exception_handlers
from .routers.game import router as game_router
from .routers.team_members import router as team_members_router
from .routers.voice import router as voice_router

# Import our routers here
# from .routers.example import router as example_router


app = FastAPI(
    title='Template API',
    description='FastAPI backend with PostgreSQL, Supabase, and Claude',
    version='0.1.0',
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.cors_origin],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)

# Register exception handlers
register_exception_handlers(app)


@app.get('/')
async def root() -> dict[str, str]:
    return {'message': 'Welcome to the Template API'}


@app.get('/api/health')
def health_check() -> dict[str, str]:
    return {
        'status': 'ok',
        'timestamp': datetime.now(tz=timezone.utc).isoformat().replace('+00:00', 'Z'),
    }


# Include our routers here
# app.include_router(example_router)
app.include_router(team_members_router)
app.include_router(game_router)
app.include_router(voice_router)
