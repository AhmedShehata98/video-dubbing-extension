import json

from app.cancellation import raise_if_cancelled, run_cancellable
from langchain_core.prompts import ChatPromptTemplate

from ..llm import llm
from ..models import LLMTranslationOutput

# Models tend to merge or drop lines on long inputs.
BATCH_SIZE = 8
# Rounds of re-asking for segments the model skipped; each round halves them.
MAX_RETRIES = 3

structured_llm = llm.with_structured_output(
    schema=LLMTranslationOutput, method="json_schema"
)


def generate_lines(
    prompt: ChatPromptTemplate, items: list[dict], **variables: str
) -> list[str]:
    """Run the prompt over one batch of items and return one line per item, in order."""
    chain = prompt | structured_llm
    batch = [{"index": i, **item} for i, item in enumerate(items)]
    by_index = _generate_batch(chain, batch, variables, MAX_RETRIES)
    return [by_index[item["index"]] for item in batch]


def _generate_batch(
    chain, batch: list[dict], variables: dict[str, str], retries: int
) -> dict[int, str]:
    """Return a line for every index in the batch.

    Lines the model drops or merges are requested again in smaller halves;
    extra and duplicate lines are ignored.
    """
    raise_if_cancelled()
    result: LLMTranslationOutput = run_cancellable(
        chain.ainvoke({"segments": json.dumps(batch, ensure_ascii=False), **variables})
    )
    expected = {item["index"] for item in batch}
    by_index: dict[int, str] = {}
    for line in result.lines:
        if line.index in expected and line.index not in by_index:
            by_index[line.index] = line.text

    missing = [item for item in batch if item["index"] not in by_index]
    if not missing:
        return by_index
    if retries == 0:
        raise ValueError(
            f"LLM returned no line for segments {[m['index'] for m in missing]} "
            f"after {MAX_RETRIES} retries"
        )
    half = (len(missing) + 1) // 2
    for s in range(0, len(missing), half):
        by_index.update(
            _generate_batch(chain, missing[s : s + half], variables, retries - 1)
        )
    return by_index
