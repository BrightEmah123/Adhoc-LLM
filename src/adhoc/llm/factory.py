from adhoc.core.exceptions import ConfigurationError 
from adhoc.llm.config import LLMConfig
from adhoc.llm.providers.ollama import OllamaProvider
from adhoc.llm.providers.gemini import GeminiProvider

def create_llm_provider(config: LLMConfig | None = None):
    """Create an LLM provider from the supplied configuration."""
    
    config = config or LLMConfig.from_env()
    
    provider = config.provider.lower().strip()
    
    if provider == "ollama":
        return OllamaProvider(config)
        
    if provider in ("gemini", "google"):
        return GeminiProvider(config)
        
    raise ConfigurationError(
        f"Unsupported LLM provider: '{config.provider}'. "
        "Supported providers: ollama, gemini."
    )
