"""Specialist agents (text, document, URL, voice, telecom). Each returns an `AgentFinding`."""

from app.agents.base import Agent
from app.agents.document_agent import DocumentAgent
from app.agents.telecom_agent import TelecomAgent
from app.agents.text_agent import TextAgent
from app.agents.url_agent import UrlAgent

URL_AGENT = UrlAgent()
REGISTRY: tuple[Agent, ...] = (TextAgent(), DocumentAgent(), URL_AGENT, TelecomAgent())
