from langchain_ollama import ChatOllama 

from adhoc.llm.base import LLMProvider
from adhoc.llm.config import LLMConfig 

class OllamaProvider(LLMProvider):
    def __init__(self, config: LLMConfig):
        model = ChatOllama(
            model=config.model,
            temperature=config.temperature,
            num_predict=config.max_tokens,
            num_ctx=config.ollama_num_ctx,
            base_url=config.ollama_base_url,
        )
        
        super().__init__(model)
        
    @property
    def provider_name(self) -> str:
        return "ollama"
