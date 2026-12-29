# Import basic SIC framework modules
from os import environ
from threading import Event
from time import perf_counter

from sic_framework.core import sic_logging
from sic_framework.core.sic_application import SICApplication

# Import the service(s), and message(s) we will be using
from sic_framework.services.llm import LLM, AvailableModelsRequest, LLMConf, LLMRequest

# For each provider: the name of its key in conf/.env, and a model to start with.
# None as the model means that you choose one from the list of the server.
PROVIDERS = {
    "openai": ("OPENAI_API_KEY", "gpt-6-luna"),
    "anthropic": ("ANTHROPIC_API_KEY", "claude-haiku-5-5"),
    "google": ("GEMINI_API_KEY", "gemini-3.5-flash-lite"),
    "huggingface": ("HF_TOKEN", "deepseek-ai/DeepSeek-V4.1-Flash:fastest"),
    "mistral": ("MISTRAL_API_KEY", "mistral-small-2603"),
    # The server of Mistral that processes requests in the EU and EFTA countries
    "mistral-eu": ("MISTRAL_API_KEY", "mistral-small-2603"),
    "nebula": ("NEBULA_API_KEY", None),
    "local": (None, None),
}
# The models above that can answer without reasoning first. That is faster, which matters in a conversation.
MODELS_WITHOUT_REASONING = ("gpt-6-luna", "claude-haiku-5-5", "mistral-small-2603")
MODELS_TO_SHOW = 20
SECONDS_TO_WAIT = 20


class LLMDemo(SICApplication):
    """
    Chat with a large language model in the terminal, with the provider and model of your choice.

    The demo shows how to:
    - choose a provider and a model
    - ask the server which models it has
    - show the answer while the model is writing it
    - let the model remember the conversation
    - turn reasoning off for a faster answer
    - limit how long you wait, and notice that something went wrong
    - see how fast the answer was and how many tokens it used

    IMPORTANT
    1. Install the service:
       pip install --upgrade "social-interaction-cloud[llm]"
       For the Claude models of Anthropic, use [llm-anthropic] instead of [llm].
    2. Put the key of your provider in conf/.env, for example:
       OPENAI_API_KEY="your key"
       The names of the other keys are in PROVIDERS at the top of this file. The provider 'local' uses a model
       server in your lab. The machine that runs the service needs its address in LOCAL_LLM_URL.
       The terms of Google do not allow its Gemini models in an application for people under 18. In Europe you
       also need a key of the paid service.
    3. Start the service: run-llm

    All providers and settings: https://social-ai-vu.github.io/social-interaction-cloud/api/llm.html
    """

    def __init__(self):
        super(LLMDemo, self).__init__()

        self.llm = None
        self.model = None
        self.conversation = []

        # For the answer that is being streamed
        self.first_text_time = None
        self.answer_finished = Event()

        self.set_log_level(sic_logging.INFO)

        # Load environment variables
        self.load_env("../../conf/.env")

        self.setup()

    def setup(self):
        """Choose a provider and a model, and connect to the LLM service."""
        provider = None
        while provider not in PROVIDERS:
            provider = input("Provider ({}): ".format(", ".join(PROVIDERS))).strip()
        key_name, default_model = PROVIDERS[provider]

        conf = LLMConf(
            provider=provider,
            # Without a key here, the service looks for one on the machine it runs on
            api_key=environ.get(key_name) if key_name else None,
            system_message="You are a friendly robot. Answer in at most three sentences.",
            # Only Anthropic uses this. It makes a long conversation cheaper.
            cache_prompt=True,
        )
        self.llm = LLM(conf=conf)
        self.model = self.choose_model(default_model)

        # From now on, receive every piece of an answer
        self.llm.register_callback(self.on_answer)

    def choose_model(self, default_model):
        """Show the models of the server and let the user choose one."""
        available = self.llm.request(AvailableModelsRequest())
        if available.error:
            print("The server gives no list of models:", available.error)
        for model in available.models[:MODELS_TO_SHOW]:
            print(" -", model)
        if len(available.models) > MODELS_TO_SHOW:
            print("   and {} more".format(len(available.models) - MODELS_TO_SHOW))

        question = "Model: "
        if default_model:
            question = "Model (press Enter for {}): ".format(default_model)
        model = None
        while not model:
            model = input(question).strip() or default_model
        return model

    def on_answer(self, message):
        """Print each piece of the answer as soon as it arrives. The last message has the complete answer."""
        if message.is_stream_chunk:
            if self.first_text_time is None:
                self.first_text_time = perf_counter()
            print(message.response, end="", flush=True)
        else:
            self.answer_finished.set()

    def ask(self, user_input):
        """Send what the user typed, together with the conversation so far."""
        can_skip_reasoning = self.model in MODELS_WITHOUT_REASONING
        request = LLMRequest(
            prompt=user_input,
            context_messages=self.conversation,
            model=self.model,
            reasoning_effort="none" if can_skip_reasoning else None,
            # A model that reasons needs tokens for that too
            max_tokens=200 if can_skip_reasoning else 2000,
            stream=True,
        )

        self.first_text_time = None
        self.answer_finished.clear()
        start_time = perf_counter()
        print("AI: ", end="", flush=True)
        try:
            reply = self.llm.request(request, timeout=SECONDS_TO_WAIT)
        except TimeoutError:
            print("\n[No answer within {} seconds]".format(SECONDS_TO_WAIT))
            return
        total_time = perf_counter() - start_time
        self.answer_finished.wait(timeout=1)
        print()

        # A wrong key, an unknown model or a lost connection does not raise an exception
        if reply.error:
            print("[No complete answer: {}]".format(reply.error))
            return

        first_text = "-"
        if self.first_text_time is not None:
            first_text = "{:.2f} s".format(self.first_text_time - start_time)
        print(
            "[first text: {}, complete: {:.2f} s, tokens: {}, from the cache: {}, stopped because: {}]".format(
                first_text,
                total_time,
                reply.num_tokens,
                reply.cached_tokens,
                reply.finish_reason,
            )
        )

        # Remember this turn for the next request
        if reply.response:
            self.conversation.append({"role": "user", "content": user_input})
            self.conversation.append({"role": "assistant", "content": reply.response})

    def run(self):
        """Main application loop."""
        print("Type a message, or 'quit' to stop.")
        try:
            while not self.shutdown_event.is_set():
                user_input = input("You: ").strip()
                if user_input.lower() in {"quit", "exit", "q"}:
                    break
                if user_input:
                    self.ask(user_input)
        finally:
            self.shutdown()


if __name__ == "__main__":
    print(LLMDemo.__doc__)

    demo = LLMDemo()
    demo.run()
