"""Model calls, independent of the provider.

Every caller runs the same loop: one system prompt and one user message, then tool
calls the app checks; rejected calls go back with feedback, for a few rounds. The
caller supplies the prompt, the tools and a `judge`; this module talks to the provider.

Models are named "<provider>:<model>", e.g. "anthropic:claude-haiku-5-5" or
"openai:gpt-6.2-astra". A name without a known provider prefix is a Claude model.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal, TypeVar, cast

import anthropic
import openai
from anthropic.types import Message, MessageParam, ToolParam, ToolResultBlockParam
from openai.types.responses import FunctionToolParam, Response, ResponseInputParam

from .game.base import CamelModel

logger = logging.getLogger(__name__)

T = TypeVar('T')
Effort = Literal['low', 'medium', 'high', 'xhigh', 'max']


@dataclass(frozen=True)
class Tool:
    """A tool the model can call. `schema` is the JSON schema of its input."""

    name: str
    description: str
    schema: dict[str, Any]


@dataclass(frozen=True)
class Call:
    """One tool call from the model."""

    name: str
    input: dict[str, Any]


# One (text, is_error) per call, sent back for another round.
Feedback = list[tuple[str, bool]]
# Gets the round's tool calls and any text. Returns the result and, to retry, feedback.
# The result of the last round is returned even when it asked for a retry.
Judge = Callable[[list[Call], str], tuple[T, Feedback | None]]


class ModelError(Exception):
    """The provider call failed (network, auth, bad request, overload)."""


class Refused(Exception):
    """The model declined the input."""

    def __init__(self, usage: 'Usage') -> None:
        super().__init__('The model declined this input')
        self.usage = usage


class Usage(CamelModel):
    """Calls and tokens spent on one request, for the metrics log."""

    attempts: int = 0
    input_tokens: int = 0  # uncached input, including cache writes
    cache_read_tokens: int = 0
    output_tokens: int = 0


async def run(
    model: str,
    *,
    system: str,
    user: str,
    tools: list[Tool],
    judge: Judge[T],
    effort: str,
    max_tokens: int = 16000,
    parallel: bool = False,
    rounds: int = 3,
) -> tuple[T, Usage]:
    """Run the tool loop on `model`. Raises ModelError or Refused."""
    provider, _, name = model.partition(':')
    loop = _LOOPS.get(provider)
    if loop is None:
        loop, name = _anthropic, model
    usage = Usage()
    args = (name, system, user, tools, judge, effort, max_tokens, parallel, rounds)
    try:
        return await loop(*args, usage), usage
    except (anthropic.AnthropicError, openai.OpenAIError) as error:
        raise ModelError(f'{type(error).__name__}: {error}') from error


@cache
def anthropic_client() -> anthropic.AsyncAnthropic:
    """Shared Claude client (reads ANTHROPIC_API_KEY)."""
    return anthropic.AsyncAnthropic()


@cache
def openai_client() -> openai.AsyncOpenAI:
    """Shared OpenAI client (reads OPENAI_API_KEY)."""
    return openai.AsyncOpenAI()


async def _anthropic(
    model: str,
    system: str,
    user: str,
    tools: list[Tool],
    judge: Judge[T],
    effort: str,
    max_tokens: int,
    parallel: bool,
    rounds: int,
    usage: Usage,
) -> T:
    specs: list[ToolParam] = [
        {'name': t.name, 'description': t.description, 'input_schema': t.schema}
        for t in tools
    ]
    messages: list[MessageParam] = [{'role': 'user', 'content': user}]
    for round_ in range(1, rounds + 1):
        response = await anthropic_client().messages.create(
            model=model,
            max_tokens=max_tokens,
            output_config={'effort': cast(Effort, effort)},
            system=[
                {'type': 'text', 'text': system, 'cache_control': {'type': 'ephemeral'}}
            ],
            tools=specs,
            tool_choice={'type': 'auto', 'disable_parallel_tool_use': not parallel},
            messages=messages,
        )
        _count_anthropic(usage, response)
        if response.stop_reason == 'refusal':
            raise Refused(usage)
        blocks = [b for b in response.content if b.type == 'tool_use']
        text = ' '.join(b.text for b in response.content if b.type == 'text')
        result, feedback = judge(
            [Call(b.name, dict(b.input)) for b in blocks], text.strip()
        )
        if feedback is None or round_ == rounds:
            return result
        results: list[ToolResultBlockParam] = [
            {
                'type': 'tool_result',
                'tool_use_id': block.id,
                'content': content,
                'is_error': is_error,
            }
            for block, (content, is_error) in zip(blocks, feedback, strict=True)
        ]
        messages += [
            {'role': 'assistant', 'content': response.content},
            {'role': 'user', 'content': results},
        ]
    raise AssertionError('rounds must be at least 1')


def _count_anthropic(usage: Usage, response: Message) -> None:
    tokens = response.usage
    usage.attempts += 1
    usage.input_tokens += tokens.input_tokens + (
        tokens.cache_creation_input_tokens or 0
    )
    usage.cache_read_tokens += tokens.cache_read_input_tokens or 0
    usage.output_tokens += tokens.output_tokens
    logger.info(
        'Claude %s %s: in=%s cache_read=%s cache_write=%s out=%s',
        response.model,
        response.stop_reason,
        tokens.input_tokens,
        tokens.cache_read_input_tokens,
        tokens.cache_creation_input_tokens,
        tokens.output_tokens,
    )


async def _openai(
    model: str,
    system: str,
    user: str,
    tools: list[Tool],
    judge: Judge[T],
    effort: str,
    max_tokens: int,
    parallel: bool,
    rounds: int,
    usage: Usage,
) -> T:
    """Responses API: function tools with reasoning aren't allowed on Chat Completions.

    Retries continue the stored response (previous_response_id), so OpenAI keeps the
    model's reasoning between rounds.
    """
    # Not strict: strict mode rejects the schemas' $defs/unions as they are.
    specs: list[FunctionToolParam] = [
        {
            'type': 'function',
            'name': t.name,
            'description': t.description,
            'parameters': t.schema,
            'strict': False,
        }
        for t in tools
    ]
    turn: ResponseInputParam = [{'role': 'user', 'content': user}]
    previous: str | None = None
    for round_ in range(1, rounds + 1):
        response = await openai_client().responses.create(
            model=model,
            instructions=system,  # not carried over by previous_response_id
            input=turn,
            previous_response_id=previous or openai.omit,
            max_output_tokens=max_tokens,
            reasoning={'effort': cast(Effort, effort)},
            tools=specs,
            tool_choice='auto',
            parallel_tool_calls=parallel,
        )
        _count_openai(usage, response)
        messages = [item for item in response.output if item.type == 'message']
        if any(part.type == 'refusal' for m in messages for part in m.content):
            raise Refused(usage)
        calls = [item for item in response.output if item.type == 'function_call']
        parsed = []
        for call in calls:
            try:
                arguments = json.loads(call.arguments)
            except ValueError:
                arguments = {}  # the judge rejects the missing fields
            parsed.append(
                Call(call.name, arguments if isinstance(arguments, dict) else {})
            )
        result, feedback = judge(parsed, response.output_text.strip())
        if feedback is None or round_ == rounds:
            return result
        previous = response.id
        turn = [
            {'type': 'function_call_output', 'call_id': call.call_id, 'output': content}
            for call, (content, _) in zip(calls, feedback, strict=True)
        ]
    raise AssertionError('rounds must be at least 1')


def _count_openai(usage: Usage, response: Response) -> None:
    """Its input_tokens include the cached ones."""
    usage.attempts += 1
    if response.usage is None:
        return
    cached = response.usage.input_tokens_details.cached_tokens
    usage.input_tokens += response.usage.input_tokens - cached
    usage.cache_read_tokens += cached
    usage.output_tokens += response.usage.output_tokens
    logger.info(
        'OpenAI %s %s: in=%s cached=%s out=%s',
        response.model,
        response.status,
        response.usage.input_tokens,
        cached,
        response.usage.output_tokens,
    )


_LOOPS = {'anthropic': _anthropic, 'openai': _openai}
