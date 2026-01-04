import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Azure OpenAI Configuration
    AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
    AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
    AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
    AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview")

    # LLM Parameters
    LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))
    LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "2000"))

    STAGE_1_THRESHOLD = 70
    STAGE_2_AVG_THRESHOLD = 75
    STAGE_2_MIN_THRESHOLD = 60
    STAGE_3_RESOURCE_THRESHOLD = 70
    STAGE_3_STRATEGY_THRESHOLD = 70


config = Config()
