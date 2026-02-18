"""
LangChain OpenAI LLM Integration Module

This module provides a cached function to create a ChatOpenAI instance
using configuration settings from the application config.

The LLM (Language Learning Model) is configured with a specific model name
and temperature setting from the application's configuration, and is
cached to improve performance for repeated calls.
"""

import os
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from pydantic_settings import BaseSettings

# Load environment variables
load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # OpenAI Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL_NAME: str = os.getenv("OPENAI_MODEL_NAME", "gpt-4o-mini")
    OPENAI_MODEL_TEMPERATURE: float = float(os.getenv("OPENAI_MODEL_TEMPERATURE", "0.0"))
    OPENAI_REASONING_EFFORT: str = os.getenv("OPENAI_REASONING_EFFORT", "medium")

    # Qdrant Configuration
    QDRANT_API_KEY: str = os.getenv("QDRANT_API_KEY", "")
    QDRANT_API_URL: str = os.getenv("QDRANT_API_URL", "")

    # Database Configuration
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")

    class Config:
        env_file = ".env"
        case_sensitive = True


# Create singleton settings instance
@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


cfg = get_settings()


@lru_cache
def llm(
    temp: float = None,
    model_name: str = None,
    reasoning_effort: str = None,
) -> ChatOpenAI:
    """Create a cached ChatOpenAI instance.

    This function retrieves the OpenAI model name and API key from the
    application settings and returns a ChatOpenAI instance configured with
    those settings. The instance is cached to avoid creating multiple
    instances unnecessarily, improving performance for repeated calls.

    For GPT-5 models (model name starts with 'gpt-5'), the reasoning_effort
    parameter is used instead of temperature.

    Args:
        temp (float, optional): The temperature setting for the LLM.
            Defaults to cfg.OPENAI_MODEL_TEMPERATURE.
        model_name (str, optional): The name of the OpenAI model to use.
            Defaults to cfg.OPENAI_MODEL_NAME.
        reasoning_effort (str, optional): The reasoning effort for GPT-5 models.
            Options: "minimal", "low", "medium", "high".
            Defaults to cfg.OPENAI_REASONING_EFFORT.

    Returns:
        ChatOpenAI: A configured instance of ChatOpenAI.

    Examples:
        # Default model
        >>> llm_instance = llm()

        # GPT-5-mini with high reasoning
        >>> llm_instance = llm(model_name="gpt-5-mini-2025-08-07", reasoning_effort="high")

        # GPT-4o with custom temperature
        >>> llm_instance = llm(model_name="gpt-4o", temp=0.7)
    """
    # Use defaults if not provided
    if temp is None:
        temp = cfg.OPENAI_MODEL_TEMPERATURE
    if model_name is None:
        model_name = cfg.OPENAI_MODEL_NAME
    if reasoning_effort is None:
        reasoning_effort = cfg.OPENAI_REASONING_EFFORT

    # Check if this is a GPT-5 model
    if model_name.startswith("gpt-5"):
        return ChatOpenAI(
            model=model_name,
            api_key=cfg.OPENAI_API_KEY,
            reasoning_effort=reasoning_effort
        )
    else:
        return ChatOpenAI(
            model_name=model_name,
            temperature=temp,
            openai_api_key=cfg.OPENAI_API_KEY,
        )
