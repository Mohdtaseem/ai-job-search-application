"""Run alembic migrations with proper event loop for Windows."""
import asyncio
import sys
import os

# Set selector event loop for Windows before importing anything else
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from alembic.config import Config
from alembic import command

# Run migrations
alembic_cfg = Config("alembic.ini")
command.upgrade(alembic_cfg, "head")
print("Migrations completed successfully!")