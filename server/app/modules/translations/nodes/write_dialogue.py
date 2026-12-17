from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate

from ..state import TranslationState
from .common import generate_lines

system_prompt = """
## ROLE
You are a Dialogue Writer. Your task is to write dialogue for a video based on the script and the context.

## INSTRUCTIONS
- Return exactly one line for each input segment, keeping its index.
- Never merge, split, or skip segments.
- Keep each line short enough to be spoken within the segment duration (in seconds).
"""

# SystemMessage is used as-is (no template parsing), so braces in the prompt are safe.
prompt_template = ChatPromptTemplate.from_messages([
    SystemMessage(content=system_prompt),
    ("human", "Write dialogue for the following video segments based on the script and the context, dialogue source language is {source_language} and target language is {target_language}:\n\n{segments}"),
])


def write_dialogue(state: TranslationState) -> TranslationState:
    lines = generate_lines(
        prompt_template,
        [{"text": s.text, "duration": s.duration} for s in state["segments"]],
        source_language=state["source_language"],
        target_language=state["target_language"],
    )
    return {"lines": lines}
