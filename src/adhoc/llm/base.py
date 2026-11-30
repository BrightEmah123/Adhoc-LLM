from abc import ABC, abstractmethod

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage 

from adhoc.core.exceptions import LLMProviderError

class LLMProvider(ABC):
    def __init__(self, model: BaseChatModel):
        self.model = model 
        
    @property 
    @abstractmethod
    def provider_name(self) -> str: 
        """Return the provider identifier."""
        ...
        
    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """
        Generate a text response from the configured LLM.
        
        The interface is provider-independent
        """
        
        messages = []
        
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
            
        messages.append(HumanMessage(content=prompt))
        
        try:
            response = self._model.invoke(messages)
            return self._extract_text(response.content)
            
        except LLMProviderError:
            raise 
            
        except Exception as exc:
            raise LLMProviderError(
                f"{self.provider_name} generation failed: {exc}"
            ) from exc 
            
    @staticmethod
    def _extract_text(content) -> str:
        """Normalize the model response into a plain string."""
        
        if isinstance(content, str):
            return content.strip()
            
        if isinstance(content, list):
            text_parts = []
            
            for block in content:
                if isinstance(block, str):
                    text_parts.append(block)
                    
                elif isinstance(block, dict):
                    text_value = block.get("text")
                    
                    if isinstance(text_value, str):
                        text_parts.append(text_value)
                        
            result = "\n".join(text_parts).strip()
            
            if result:
                return result 
                
        raise LLMProviderError(
            "The LLM returned an empty or unsupported response."
        )
        
