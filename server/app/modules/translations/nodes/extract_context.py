import json

from app.cancellation import raise_if_cancelled, run_cancellable
from langchain_core.messages import SystemMessage
from langchain_core.prompts import ChatPromptTemplate

from ..llm import llm
from ..models import VideoContext
from ..state import TranslationState

system_prompt = """
## ROLE
You are a Video Analyst. Your task is to identify what a video is about from its title and the opening of its transcript.

## INSTRUCTIONS
- Subject: the specific topic of the video, in one short English sentence.
- Category: the broad field, such as programming, medicine, finance, cooking or gaming.
- Terminology: terms of the subject that speakers of the target language normally say in the source language, such as product, tool, library, brand and people names, acronyms and technical jargon. Write each term with its correct spelling, fixing transcription mistakes.
- Do not list everyday words that have a natural equivalent in the target language.
"""

prompt_template = ChatPromptTemplate.from_messages([
    SystemMessage(content=system_prompt),
    ("human", "Source language is {source_language} and target language is {target_language}.\n\nVideo title: {title}\n\nOpening of the transcript:\n{segments}"),
])

structured_llm = llm.with_structured_output(
    schema=VideoContext, method="json_schema"
)


def extract_context(state: TranslationState) -> TranslationState:
    # The context describes the whole video: the first batch extracts it
    # and the later batches reuse it.
    if state.get("context"):
        return {}
    raise_if_cancelled()
    context: VideoContext = run_cancellable(
        (prompt_template | structured_llm).ainvoke({
            "title": state.get("title") or "unknown",
            "source_language": state["source_language"],
            "target_language": state["target_language"],
            "segments": json.dumps(
                [s.text for s in state["segments"]], ensure_ascii=False
            ),
        })
    )
    return {"context": context}
