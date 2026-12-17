import json

from langchain_core.prompts import ChatPromptTemplate

from app.cancellation import raise_if_cancelled, run_cancellable

from ..llm import llm
from ..models import LLMTranslationOutput

# Models tend to merge or drop lines on long inputs.
BATCH_SIZE = 50

structured_llm = llm.with_structured_output(
    schema=LLMTranslationOutput, method="json_schema"
)


def generate_lines(
    prompt: ChatPromptTemplate, items: list[dict], **variables: str
) -> list[str]:
    """Run the prompt over the items and return one line per item, in order."""
    chain = prompt | structured_llm
    lines: list[str] = []
    for start in range(0, len(items), BATCH_SIZE):
        batch = [
            {"index": i, **item}
            for i, item in enumerate(items[start : start + BATCH_SIZE], start)
        ]
        raise_if_cancelled()
        result: LLMTranslationOutput = run_cancellable(
            chain.ainvoke(
                {"segments": json.dumps(batch, ensure_ascii=False), **variables}
            )
        )
        by_index = {line.index: line.text for line in result.lines}
        expected = [item["index"] for item in batch]
        if len(result.lines) != len(batch) or set(by_index) != set(expected):
            raise ValueError(
                f"LLM returned {len(result.lines)} lines for {len(batch)} segments"
            )
        lines.extend(by_index[i] for i in expected)
    return lines
