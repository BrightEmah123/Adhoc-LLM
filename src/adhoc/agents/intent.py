import json 
from dataclasses import dataclass 
from enum import Enum
from typing import Any 

from adhoc.core.exceptions import LLMProviderError 

class IntentType(str, Enum):
    DATA_QUERY = "data_query"
    SCHEMA_QUESTION = "schema_question"
    GENERAL_QUESTION = "general_question"
    UNSUPPORTED = "unsupported"


@dataclass 
class IntentResult:
    intent: IntentType
    requires_database: bool
    needs_clarification: bool 
    clarification_question: str | None = None 
    reason: str | None = None 

class IntentAgent:
    SYSTEM_PROMPT = """
    You are the intent classification component of Adhoc Analytics, a natural-language database analytics application.

    Classify the user's request into exactly one of these intents:

    1. data_query:
    The user wants to retrieve, filter, aggregate, compare, or analyse information stored in the connected database.

    Examples:
    - Show total sales by country.
    - Find the top 10 customers by revenue.
    - How many orders were placed last month?

    2. schema_question:
    The user asks about the actual structure or contents of the connected database's metadata.

    Examples:
    - Which columns exist in the customers table?
    - What is the primary key of the orders table?
    - Which tables contain customer information?
    - What tables are available in this database?

    IMPORTANT:
    A question about general database concepts is NOT a schema_question.

    3. general_question:
    The user asks a general question related to databases, SQL, analytics, or data engineering that can be answered without accessing the connected database.

    Examples:
    - What is a primary key?
    - Explain database normalization.
    - What is the difference between SQL and NoSQL?
    - Explain a SQL JOIN.

    4. unsupported:
    The request is unrelated to database querying, database structure, SQL, analytics, or data engineering.

    Examples:
    - Write me a poem.
    - Tell me a joke.
    - What is the weather today?
    - Recommend a movie.

    Clarification rules:
    - Set needs_clarification to true only when essential information is missing to understand the user's intended database operation.
    - Do not request clarification merely because a query could be more detailed.
    - For ambiguous analytical terms such as "best performing", ask what metric should define performance.
    - Unsupported requests should not trigger clarification.

    Return ONLY valid JSON:

    {
        "intent": "data_query",
        "needs_clarification": false,
        "clarification_question": null,
        "reason": "The user wants an aggregation from database records."
    }

    Do not include Markdown or additional text outside the JSON.
    """

    DATABASE_INTENTS = {
        IntentType.DATA_QUERY,
        IntentType.SCHEMA_QUESTION,
    }

    def __init__(self, llm):
        self.llm = llm

    def classify(self, question: str) -> IntentResult:
        """Classify a user question and return a validated intent"""

        if not question or not question.strip():
            raise ValueError("The user question cannot be empty")

        prompt = (
            "Classify the following user request.\n\n"
            f"User request:\n{json.dumps(question.strip())}"
        )

        try:
            response = self.llm.generate(
                prompt=prompt,
                system_prompt=self.SYSTEM_PROMPT,
            )

        except LLMProviderError:
            raise 

        except Exception as exc:
            raise LLMProviderError(
                f"Intent classification failed: {exc}"
            ) from exc

        try:
            payload = self._parse_response(response)
            return self._validate_result(payload)

        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError(
                f"Invalid intent classification response: {exc}"
            ) from exc

    @staticmethod
    def _parse_response(response: str) -> dict[str, Any]:
        """Parse the model's JSON response"""

        if not isinstance(response, str) or not response.strip():
            raise ValueError("The LLM returned an empty response")

        content = response.strip()

        # Accomodate models that wrap JSON in Markdown fences.
        if content.startswith("```"):
            lines = content.splitlines()
            content = "\n".join(
                line for line in lines
                if not line.strip().startswith("```")
            ).strip()

        # Extract the JSON object if the model ads surrounding text.
        start = content.find("{")
        end = content.rfind("}")

        if start == -1 or end == -1 or end < start:
            raise ValueError("No JSON object found in the LLM response.")

        payload = json.loads(content[start:end + 1])

        if not isinstance(payload, dict):
            raise ValueError("The LLM response must be a JSON object")

        return payload 

    @staticmethod
    def _validate_result(payload: dict[str, Any]) -> IntentResult:
        """Validate the response before using it in the application"""

        try:
            intent = IntentType(payload["intent"])

        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError(
                f"Invalid or missing intent: {exc}"
            ) from exc


            
        needs_clarification = payload.get("needs_clarification")

        if type(needs_clarification) is not bool:
            raise ValueError("needs_clarification must be a boolean.")

        clarification = payload.get("clarification_question")
        reason = payload.get("reason")

        if clarification is not None and not isinstance(clarification, str):
            raise ValueError(
                "clarification_question must be a string or null."
            )

        if reason is not None and not isinstance(reason, str):
            raise ValueError(
                "reason must be a string or null."
            )
            
        if needs_clarification and not clarification:
            raise ValueError(
                "A clarification question is required when "
                "needs_clarification is true."
            )


        return IntentResult(
            intent=intent,
            requires_database=intent in {
                IntentType.DATA_QUERY,
                IntentType.SCHEMA_QUESTION,
            },
            needs_clarification=needs_clarification,
            clarification_question=clarification,
            reason=reason,
        )

