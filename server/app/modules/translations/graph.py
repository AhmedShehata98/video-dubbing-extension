from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from .models import SupportedLanguages
from .nodes.arabic_diacritization import add_arabic_diacritics
from .nodes.validate_writen_dialogue import validate_writen_dialogue
from .nodes.write_dialogue import write_dialogue
from .state import TranslationState

# ValueError covers a wrong line count and unparsable structured output.
retry = RetryPolicy(max_attempts=3, retry_on=ValueError)


def route_after_validation(state: TranslationState) -> str:
    if state["target_language"] == SupportedLanguages.ar.value:
        return "diacritize"
    return END


builder = StateGraph(TranslationState)
builder.add_node("write", write_dialogue, retry_policy=retry)
builder.add_node("validate", validate_writen_dialogue, retry_policy=retry)
builder.add_node("diacritize", add_arabic_diacritics, retry_policy=retry)

builder.add_edge(START, "write")
builder.add_edge("write", "validate")
builder.add_conditional_edges("validate", route_after_validation, ["diacritize", END])
builder.add_edge("diacritize", END)

translation_graph = builder.compile()
miramid = translation_graph.get_graph().draw_mermaid_png()
with open("translation_graph.png", "wb") as f:
    f.write(miramid)