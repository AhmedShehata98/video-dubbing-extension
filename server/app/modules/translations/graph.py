from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from .models import SupportedLanguages
from .nodes.arabic_diacritization import add_arabic_diacritics
from .nodes.extract_context import extract_context
from .nodes.write_dialogue import write_dialogue
from .state import TranslationState

# ValueError covers a wrong line count and unparsable structured output.
retry = RetryPolicy(max_attempts=1, retry_on=ValueError)


def route_after_write(state: TranslationState) -> str:
    if state["target_language"] == SupportedLanguages.ar.value:
        return "diacritize"
    return END


# The graph handles one batch of segments: get the video context (first batch
# only), write the batch, then diacritize it (Arabic only). `service.translate` runs it batch by batch.
builder = StateGraph(TranslationState)
builder.add_node("extract_context", extract_context, retry_policy=retry)
builder.add_node("write", write_dialogue, retry_policy=retry)
builder.add_node("diacritize", add_arabic_diacritics, retry_policy=retry)

builder.add_edge(START, "extract_context")
builder.add_edge("extract_context", "write")
builder.add_conditional_edges("write", route_after_write, ["diacritize", END])
builder.add_edge("diacritize", END)

translation_graph = builder.compile()
miramid = translation_graph.get_graph().draw_mermaid_png()
with open("translation_graph.png", "wb") as f:
    f.write(miramid)
