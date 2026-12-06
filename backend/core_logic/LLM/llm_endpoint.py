from langchain_core.runnables.fallbacks import RunnableWithFallbacks
from langchain_google_genai import ChatGoogleGenerativeAI
import os

from dotenv import load_dotenv

load_dotenv()

MODEL = "gemini-3.1-flash-lite"


class KeyFailoverLLM(RunnableWithFallbacks):
    """Tries each API key in order and moves to the next one when a call fails."""

    def with_structured_output(self, schema, **kwargs):
        return RunnableWithFallbacks(
            runnable=self.runnable.with_structured_output(schema, **kwargs),
            fallbacks=[model.with_structured_output(schema, **kwargs) for model in self.fallbacks],
        )


def _api_keys():
    keys = [os.getenv("GOOGLE_API_KEY")]
    index = 2
    while os.getenv(f"GOOGLE_API_KEY_{index}"):
        keys.append(os.getenv(f"GOOGLE_API_KEY_{index}"))
        index += 1
    return keys


def _build_llm(temperature):
    # One retry only, so a key with an exhausted quota hands over to the next key quickly.
    models = [
        ChatGoogleGenerativeAI(model=MODEL, google_api_key=key, temperature=temperature, max_retries=1)
        for key in _api_keys()
    ]
    return KeyFailoverLLM(runnable=models[0], fallbacks=models[1:])


llm = _build_llm(temperature=1.0)

llm_creative = _build_llm(temperature=0.8)

llm_fast = _build_llm(temperature=0.1)
