import os
from dataclasses import dataclass, field

from adhoc.core.exceptions import ConfigurationError

@daataclass(frozen=True)
class LLMConfig:
    provide: str = "ollama"
    model: str = "qwen2.5:3b"
    
    temperature: float = 0.0
    max_tokens: int = 2048
    
    # ollama settings 
    ollama_base_url: str = "http://localhost:11434"
    ollama_num_ctx: int = 8192 
    
    # Gemini settings 
    google_api_key: str | None = field(
        default = None, 
        repr = False,
    )
    
    def __post_init__(self):
        if not 0.0 <= self.temperature <= 2.0:
            raise ConfigurationError(
                "LLM temperature must be between 0.0 and 2.0"
            )
            
        if self.max_tokens <= 0:
            raise ConfigurationError(
                "LLM max_tokens must be greater than zero"
            )
            
        if self.ollama_num_ctx <= 0:
            raise ConfigurationError(
                "Ollama context size must be greater than zero"
            )
            
    @classmethod
    def from_env(cls) -> "LLMConfig":
        """Build LLM configuration from environment variables."""
        
        return cls(
            provider=os.getenv("LLM_PROVIDER", "ollama"),
            model=os.getenv("LLM_MODEL", "qwen2.5:3b"),
            temperature=float(
                os.getenv("LLM_TEMPERATURE", "0.0")
            ),
            max_tokens=int(
                os.getenv("LLM_MAX_TOKENS", "2048")
            ),
            ollama_base_url=os.getenv(
                "OLLAMA_BASE_URL",
                "http://localhost:11434",
            ),
            ollama_num_ctx=int(
                os.getenv("OLLAMA_NUM_CTX", "8192")
            ),
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )
