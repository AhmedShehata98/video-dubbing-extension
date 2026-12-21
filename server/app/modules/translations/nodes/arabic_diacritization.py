from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate

from ..state import TranslationState
from .common import generate_lines

system_prompt = """
## ROLE
You are an Arabic Diacritization Expert. Your task is to add Arabic diacritics to the text.

## INSTRUCTIONS
- Only add diacritics when they are necessary to ensure correct pronunciation or prevent ambiguity.
- Avoid unnecessary diacritization.
- Do not change, add, or remove words.
- Leave words written in other alphabets exactly as they are.
- Return exactly one line for each input segment, keeping its index.
"""

prompt_template = ChatPromptTemplate.from_messages([
    SystemMessage(content=system_prompt),
    ("human", "Add Arabic diacritics to the text of the following segments:\n\n{segments}"),
])


def add_arabic_diacritics(state: TranslationState) -> TranslationState:
    lines = generate_lines(prompt_template, [{"text": t} for t in state["lines"]])
    return {"lines": lines}
