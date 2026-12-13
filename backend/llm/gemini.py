from google import genai
from google.genai import types

from .client import Reply, ToolCall


class Gemini:
    billable = True

    def __init__(self, key, model):
        if not key:
            raise ValueError("Set GOOGLE_API_KEY in the workspace .env or environment.")
        self.model = model
        self.client = genai.Client(api_key=key, vertexai=False, http_options=types.HttpOptions(
            timeout=45_000, retry_options=types.HttpRetryOptions(attempts=1),
        ))

    def generate(self, request):
        contents = [types.Content(role="model" if msg["role"] == "agent" else "user",
                                  parts=[types.Part(text=msg["text"])]) for msg in request.messages]
        for exchange in request.exchanges:
            contents.append(exchange.reply.native)
            if exchange.results:
                contents.append(types.Content(role="user", parts=[
                    types.Part(function_response=types.FunctionResponse(
                        name=result["name"], id=result["id"], response=result["result"],
                    )) for result in exchange.results
                ]))
        declarations = [types.FunctionDeclaration(
            name=tool["name"], description=tool["description"], parameters_json_schema=tool["parameters"],
        ) for tool in request.tools]
        config = types.GenerateContentConfig(
            system_instruction=request.system, max_output_tokens=request.max_output_tokens,
            temperature=0, candidate_count=1,
            tools=[types.Tool(function_declarations=declarations)] if declarations else None,
            tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(
                mode="ANY" if request.force_tool else "AUTO",
            )) if declarations else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level="LOW", include_thoughts=True),
        )
        response = self.client.models.generate_content(model=self.model, contents=contents, config=config)
        native = response.candidates[0].content if response.candidates else None
        parts = (native.parts or []) if native else []
        usage = response.usage_metadata
        return Reply(
            model=response.model_version or self.model,
            text="\n".join(part.text for part in parts if part.text and not part.thought),
            calls=[ToolCall(part.function_call.name or "", dict(part.function_call.args or {}), part.function_call.id)
                   for part in parts if part.function_call],
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            output_tokens=((usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)) if usage else 0,
            native=native,
            thought_summary="\n".join(part.text for part in parts if part.text and part.thought),
        )
