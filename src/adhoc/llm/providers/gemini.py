import os

from langchain_google_genai import ChatGoogleGenerativeAI

from adhoc.core.exceptions import ConfigurationError
from adhoc.llm.base import LLMProvider
from adhoc.llm.config import LLMConfig 

class GeminiProvider(LLMProvider):
    def __init__(self, config:LLMConfig):
        api_key = config.google_api_key or os.getenv("GOOGLE_API_KEY")
        
        if not api_key:
            raise ConfigurationError(
                "Google API key is missing. "
                "Set the GOOGLE_API_KEY environment variable."
            )
            
        model = ChatGoogleGenerativeAI(
            model=config.model,
            google_api_key=api_key,
            temperature=config.temperature,
            max_tokens=config.max_tokens
        )
        
        super().__init__(model)
        
    @property
    def provider_name(self) -> str:
        return "gemini"
