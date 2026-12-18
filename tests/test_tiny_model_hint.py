from freefall.config import tiny_model_hint


def test_small_models_get_a_hint():
    assert tiny_model_hint("ollama:qwen3:4b")
    assert tiny_model_hint("ollama:llama3.2-3b")
    assert tiny_model_hint("ollama:gemma-2b-it")


def test_large_or_unsized_models_do_not():
    assert tiny_model_hint("ollama:qwen3:32b") is None
    assert tiny_model_hint("openrouter:anthropic/claude-haiku-5.5") is None
    assert tiny_model_hint("openai:gpt-6-luna") is None
    assert tiny_model_hint("ollama:qwen2.5vl:7b") is None
