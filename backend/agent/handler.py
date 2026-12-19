"""AWS Lambda entry point for the FestiSync AI agent (API Gateway HTTP API + Mangum)."""

from mangum import Mangum

from app import app

handler = Mangum(app, lifespan="off")
