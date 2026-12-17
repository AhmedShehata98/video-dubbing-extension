from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate

from ..state import TranslationState
from .common import generate_lines

system_prompt = """
## ROLE
You are a Dialogue Validator. Your task is to validate the written dialogue for a video based on the transcript and the context.

## INSTRUCTIONS
- Each segment has the original transcript text and the written dialogue.
- The dialogue should be written in the same style, tone, vocabulary level, and grammatical register as the transcript.
- The dialogue should not exceed the length of the transcript and must fit the segment duration (in seconds).
- Return the corrected dialogue for every segment, or the dialogue unchanged if it is already good.
- Return exactly one line for each input segment, keeping its index.
"""

prompt_template = ChatPromptTemplate.from_messages([
    SystemMessage(content=system_prompt),
    ("human", "Validate the written dialogue, source language is {source_language} and target language is {target_language}:\n\n{segments}"),
])


def validate_writen_dialogue(state: TranslationState) -> TranslationState:
    lines = generate_lines(
        prompt_template,
        [
            {"transcript": s.text, "dialogue": line, "duration": s.duration}
            for s, line in zip(state["segments"], state["lines"], strict=True)
        ],
        source_language=state["source_language"],
        target_language=state["target_language"],
    )
    return {"lines": lines}
