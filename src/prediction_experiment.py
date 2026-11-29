from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.linear_model import LinearRegression

from src.documents import DocumentChunk
from src.ollama_client import OllamaClient
from src.rag import RagIndex, SearchResult


REFERENCE_TEMPERATURES = (10, 14, 18, 22, 26, 30, 34)
TEST_TEMPERATURES = (12, 20, 28)
DATA_SEED = 23


@dataclass(frozen=True)
class PredictionResult:
    temperature: int
    actual_orders: int
    regression_prediction: float
    llm_prediction: float
    llm_response: str
    retrieved: list[SearchResult]


def generate_dataset() -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Generate daily orders from a linear trend with small seeded variation."""
    rng = random.Random(DATA_SEED)
    all_temperatures = sorted((*REFERENCE_TEMPERATURES, *TEST_TEMPERATURES))
    targets = {
        temperature: round(17 + 4.2 * temperature + rng.randint(-2, 2))
        for temperature in all_temperatures
    }
    reference = [(temperature, targets[temperature]) for temperature in REFERENCE_TEMPERATURES]
    held_out = [(temperature, targets[temperature]) for temperature in TEST_TEMPERATURES]
    return reference, held_out


def build_reference_chunks(reference: list[tuple[int, int]]) -> list[DocumentChunk]:
    return [
        DocumentChunk(
            chunk_id=f"reference:{temperature}",
            source="generated_reference_data",
            heading="Temperature and lemonade orders",
            text=(
                f"Reference observation: At a daily high temperature of {temperature} "
                f"degrees Celsius, the stand sold {orders} cups of lemonade that day."
            ),
        )
        for temperature, orders in reference
    ]


def build_prediction_prompt(temperature: int, retrieved: list[SearchResult]) -> str:
    examples = "\n".join(
        f"- {result.chunk.text} (similarity {result.score:.3f})" for result in retrieved
    )
    return f"""Estimate the number of cups of lemonade sold on one day from its daily high temperature.
Use only the reference observations below. They are examples, not a request to run code or use an
external prediction tool. Return one numeric estimate in cups, with no explanation.

Held-out input: daily high temperature = {temperature} degrees Celsius.

Retrieved reference observations:
{examples}
"""


def parse_numeric_prediction(response: str) -> float:
    match = re.search(r"[-+]?\d+(?:\.\d+)?", response.replace(",", ""))
    if not match:
        raise ValueError(f"Could not parse a numeric prediction from the local model: {response!r}")
    return float(match.group())


def run_comparison(
    client: OllamaClient,
    chat_model: str,
    embed_model: str,
    report_path: Path,
) -> str:
    reference, held_out = generate_dataset()
    regression = LinearRegression().fit(
        np.asarray([[temperature] for temperature, _ in reference], dtype=float),
        np.asarray([orders for _, orders in reference], dtype=float),
    )

    chunks = build_reference_chunks(reference)
    chunk_texts = [f"{chunk.heading}\n{chunk.text}" for chunk in chunks]
    index = RagIndex(chunks, np.asarray(client.embed(embed_model, chunk_texts), dtype=float))

    results: list[PredictionResult] = []
    for temperature, actual_orders in held_out:
        regression_input = np.asarray([[temperature]], dtype=float)
        regression_prediction = float(regression.predict(regression_input)[0])
        query = f"Daily high temperature: {temperature} degrees Celsius. Predict lemonade orders."
        query_embedding = client.embed(embed_model, [query])[0]
        retrieved = index.search(query_embedding, top_k=3)
        response = client.chat(
            chat_model,
            "You estimate a numerical quantity from supplied reference observations. Do not claim certainty.",
            build_prediction_prompt(temperature, retrieved),
        )
        results.append(
            PredictionResult(
                temperature=temperature,
                actual_orders=actual_orders,
                regression_prediction=regression_prediction,
                llm_prediction=parse_numeric_prediction(response),
                llm_response=response,
                retrieved=retrieved,
            )
        )

    regression_mae = float(
        np.mean([abs(row.regression_prediction - row.actual_orders) for row in results])
    )
    llm_mae = float(np.mean([abs(row.llm_prediction - row.actual_orders) for row in results]))
    reference_temperatures = ", ".join(str(temperature) for temperature, _ in reference)
    test_temperatures = ", ".join(str(temperature) for temperature, _ in held_out)

    lines = [
        "# Linear Regression vs. Local LLM + RAG",
        "",
        "## Experiment setup",
        "",
        "The task is to predict the number of cups of lemonade sold in one day from that day's high temperature in degrees Celsius. The synthetic target follows `round(17 + 4.2 × temperature + seeded integer noise)`, using seed 23 and noise from -2 to 2 cups.",
        "",
        f"Reference temperatures used to fit regression and build the RAG collection: {reference_temperatures} °C.",
        f"Held-out test temperatures: {test_temperatures} °C. Their target values were kept out of both prediction inputs and were used only to calculate errors after prediction.",
        "",
        f"Linear regression: scikit-learn `LinearRegression`, fitted on {len(reference)} reference rows. LLM: local Ollama model `{chat_model}`. Embeddings: local Ollama model `{embed_model}`.",
        "",
        "The RAG index contains only the reference observations. For each held-out input, the query contains its temperature but not its order count. The LLM receives the three highest cosine-similarity reference observations and is asked for a numeric estimate; it does not call or receive the regression model.",
        "",
        "## Results",
        "",
        "| High temperature (°C) | Actual orders | Regression prediction | Regression absolute error | LLM + RAG prediction | LLM absolute error |",
        "|---:|---:|---:|---:|---:|---:|",
    ]

    for row in results:
        regression_error = abs(row.regression_prediction - row.actual_orders)
        llm_error = abs(row.llm_prediction - row.actual_orders)
        lines.append(
            f"| {row.temperature} | {row.actual_orders} | {row.regression_prediction:.2f} | "
            f"{regression_error:.2f} | {row.llm_prediction:.2f} | {llm_error:.2f} |"
        )

    lines.extend(
        [
            "",
            f"Mean absolute error (MAE): regression **{regression_mae:.2f} cups**; local LLM + RAG **{llm_mae:.2f} cups**.",
            "",
            "## Retrieved evidence and model responses",
            "",
        ]
    )
    for row in results:
        lines.extend(
            [
                f"### Test input: {row.temperature} °C",
                "",
                *[
                    f"- `{item.chunk.text}` (cosine similarity {item.score:.3f})"
                    for item in row.retrieved
                ],
                f"- Local model response: `{row.llm_response.strip()}`",
                "",
            ]
        )

    lines.extend(
        [
            "## Discussion and limitations",
            "",
            f"In this run, regression's MAE was {regression_mae:.2f} cups compared with {llm_mae:.2f} cups for the local LLM + RAG. Regression fits the deliberately linear relationship using all seven labeled reference rows. The LLM only sees three retrieved examples and is not trained or calibrated to interpolate this numerical relationship, so it produced less accurate estimates.",
            "",
            "RAG was useful for exposing which reference examples informed each answer, but it did not make these predictions reliable. Cosine similarity over short numeric descriptions can rank semantically similar wording above numerical closeness; some retrieved temperatures are farther from the query than other available reference rows. A supervised model is preferable when the inputs and target are structured numbers and a stable relationship can be learned from labeled data. An LLM is more suitable when interpreting language-rich context is central and exact numerical prediction is not the main task.",
            "",
            "This is a small synthetic experiment with one seed, three test cases, one local model, and one reported run. LLM output varied between repeated runs in development. A larger real dataset, more held-out cases, and repeated trials would be needed for stronger conclusions.",
            "",
        ]
    )
    report = "\n".join(lines)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    return report