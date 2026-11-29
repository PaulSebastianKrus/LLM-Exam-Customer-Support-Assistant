from src.prediction_experiment import (
    build_prediction_prompt,
    build_reference_chunks,
    generate_dataset,
    parse_numeric_prediction,
)
from src.rag import SearchResult


def test_generated_dataset_is_reproducible_and_splits_test_rows() -> None:
    reference, held_out = generate_dataset()

    assert generate_dataset() == (reference, held_out)
    assert {temperature for temperature, _ in reference}.isdisjoint(
        temperature for temperature, _ in held_out
    )
    assert len(reference) == 7
    assert len(held_out) == 3


def test_prediction_prompt_contains_only_input_and_reference_examples() -> None:
    reference, held_out = generate_dataset()
    held_out_temperature, held_out_orders = held_out[0]
    chunks = build_reference_chunks(reference)
    retrieved = [SearchResult(chunk, 0.9) for chunk in chunks]

    prompt = build_prediction_prompt(held_out_temperature, retrieved)

    assert f"{held_out_temperature} degrees Celsius" in prompt
    assert all(chunk.text in prompt for chunk in chunks)
    assert str(held_out_orders) not in prompt


def test_parse_numeric_prediction_accepts_number_with_surrounding_text() -> None:
    assert parse_numeric_prediction("I estimate about 104 cups.") == 104.0