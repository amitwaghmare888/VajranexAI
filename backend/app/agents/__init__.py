"""Specialist agents (text, document, URL, voice, telecom). Each returns an `AgentFinding`."""

from app.agents.base import Agent
from app.agents.document_agent import DocumentAgent
from app.agents.text_agent import TextAgent

REGISTRY: tuple[Agent, ...] = (TextAgent(), DocumentAgent())
