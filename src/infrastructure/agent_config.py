"""Agent configuration loader using TOML files."""

import sys
from pathlib import Path
from typing import Any

# Use tomllib (Python 3.11+) or tomli (Python <3.11)
if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


class AgentConfig:
    """Configuration for an agent loaded from TOML file."""

    def __init__(self, config_path: str):
        """Load agent configuration from TOML file."""
        with open(config_path, "rb") as f:
            self._config = tomllib.load(f)

    @property
    def agent_id(self) -> str:
        """Agent identifier."""
        return self._config["agent"]["id"]

    @property
    def agent_name(self) -> str:
        """Agent display name."""
        return self._config["agent"]["name"]

    @property
    def description(self) -> str:
        """Agent description."""
        return self._config["agent"].get("description", "")

    @property
    def temperature(self) -> float:
        """LLM temperature setting."""
        return self._config["llm"].get("temperature", 0.1)

    @property
    def max_tokens(self) -> int:
        """LLM max tokens setting."""
        return self._config["llm"].get("max_tokens", 1000)

    @property
    def model(self) -> str:
        """LLM model name."""
        return self._config["llm"].get("model", "gpt-4o")

    @property
    def threshold(self) -> int:
        """Evaluation threshold."""
        return self._config["evaluation"].get("threshold", 70)

    @property
    def system_prompt(self) -> str:
        """System prompt for the agent."""
        return self._config["prompt"]["system"]

    @property
    def user_template(self) -> str:
        """User prompt template."""
        return self._config["prompt"]["user_template"]

    def get(self, key: str, default: Any = None) -> Any:
        """Get arbitrary config value by dot-notation key."""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    @property
    def response_format_class(self) -> str | None:
        """Get the response format class name for structured outputs."""
        return self._config.get("llm", {}).get("response_format")


def load_agent_config(agent_module_path: str, config_filename: str) -> AgentConfig:
    """
    Load agent configuration from TOML file.

    Args:
        agent_module_path: Path to the agent module (e.g., __file__)
        config_filename: Name of the config file (e.g., "icp_agent.toml")

    Returns:
        AgentConfig instance
    """
    agent_dir = Path(agent_module_path).parent
    config_path = agent_dir / "config" / config_filename
    return AgentConfig(str(config_path))
