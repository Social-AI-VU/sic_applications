# import basic preliminaries and SIC framework components
import os

# import demo-specific modules
from pathlib import Path

from sic_framework.core import sic_logging
from sic_framework.core.sic_application import SICApplication
from sic_framework.core.sic_redis import get_redis_settings

# import device(s), service(s), and message(s) we will be using
from sic_framework.services.datastore.redis_datastore import (
    DeleteNamespaceRequest,
    IngestVectorDocsRequest,
    QueryVectorDBRequest,
    RedisDatastore,
    RedisDatastoreConf,
    SICSuccessMessage,
    VectorDBResultsMessage,
)
from sic_framework.services.llm import LLM, LLMConf, LLMRequest

# Path inside the datastore container (see docker-compose.yml volume mount).
DOCKER_VECTOR_DOCS_PATH = "/ingest/vector_docs"

# The name of the Redis index with the documents. Their keys start with vec:rag_chat_demo_docs:
INDEX_NAME = "rag_chat_demo_docs"


class RAGChatDemo(SICApplication):
    """
    RAG Chat Demo: Conversational AI with Document Search

    This demo combines document retrieval with LLM chat to create a chatbot that can
    answer questions using information from ingested PDF documents.

    For more details on how to ingest/query the vector database, see the demo_RAG.py file.

    The demo shows:
    - Document ingestion with vector embeddings
    - Semantic search to find relevant context
    - Streaming LLM responses using the SIC LLM service
    - Multi-turn conversation with context

    Prerequisites:
    1. Install dependencies: pip install --upgrade "social-interaction-cloud[llm,datastore]"
    2. Set OPENAI_API_KEY in conf/.env
    3. Install Docker Desktop (services start automatically via docker-compose.yml)

    Manual alternative (without Docker auto-start):
    - Start Redis Datastore: run-redis --data-dir <PATH/TO/STORAGE>
    - Start the LLM service: run-llm
    """

    def __init__(self):
        super(RAGChatDemo, self).__init__(
            services_compose="docker-compose.yml",
        )
        self.datastore = None
        self.llm = None
        self.conversation = []

        self.set_log_level(sic_logging.DEBUG)

        # set log file path if needed (otherwise no logs will be written to file)
        # self.set_log_file_path("/path/to/log/directory")

        self.load_env("../../../conf/.env")

        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        if not self.openai_api_key:
            self.logger.error("OPENAI_API_KEY not found in environment")
            raise RuntimeError("OPENAI_API_KEY is required")

        self.setup()

    def setup(self):
        """Initialize connections to Redis datastore and the LLM service."""
        # Initialize Redis datastore for document storage
        # Use DB_IP, DB_PORT and DB_PASS, for example from conf/.env
        host, port, password = get_redis_settings()
        redis_conf = RedisDatastoreConf(
            host=host,
            port=port,
            password=password,
            namespace="rag_chat_demo",
            version="v1",
            developer_id=0,
        )
        self.datastore = RedisDatastore(conf=redis_conf)

        # Initialize SIC LLM service
        llm_conf = LLMConf(
            provider="openai",
            api_key=self.openai_api_key,
            system_message="You are a helpful AI assistant with access to a knowledge base about robotics, NLP, and computer vision. Use the provided context to answer questions accurately and cite sources when possible.",
            model="gpt-6-luna",
            reasoning_effort="none",
            max_tokens=500,
        )
        self.llm = LLM(conf=llm_conf)

        # Register callback for streaming responses
        self.llm.register_callback(self._on_stream_chunk)

        self.logger.info("Services initialized")

    def _on_stream_chunk(self, message):
        """
        Callback for streaming LLM response chunks.

        Prints tokens as they arrive in real-time for a better user experience.
        """
        if not hasattr(message, "response"):
            return

        is_chunk = getattr(message, "is_stream_chunk", False)

        if is_chunk:
            # Print streaming chunks without newlines
            chunk_text = message.response.replace("\n", " ")
            print(chunk_text, end="", flush=True)
        else:
            # Final response - print newline
            print()

    def ingest_documents(self):
        """Ingest PDF documents from the vector_docs directory."""
        docs_dir = Path(__file__).parent / "vector_docs"

        if not docs_dir.exists():
            self.logger.error(f"Documents directory not found: {docs_dir}")
            return False

        try:
            ingest_path = (
                DOCKER_VECTOR_DOCS_PATH
                if self._services_compose_started
                else str(docs_dir)
            )
            result = self.datastore.request(
                IngestVectorDocsRequest(
                    input_path=ingest_path,
                    openai_api_key=self.openai_api_key,
                    index_name=INDEX_NAME,
                    partition="demo",
                    glob="**/*.pdf",
                    chunk_chars=800,
                    chunk_overlap=100,
                    embedding_model="text-embedding-3-large",
                    override_existing=True,
                    force_recreate_index=True,
                ),
                timeout=60.0,
            )

            if isinstance(result, VectorDBResultsMessage) and result.payload.get("ok"):
                for res in result.payload.get("results", []):
                    self.logger.info(
                        f"  Ingested {res.get('files', 0)} files -> {res.get('chunks', 0)} chunks"
                    )
                return True

        except Exception as e:
            self.logger.error(f"  Error: {e}")
            return False

    def search_documents(self, query: str, k: int = 3) -> list[dict]:
        """Search for relevant document chunks using semantic similarity."""
        try:
            result = self.datastore.request(
                QueryVectorDBRequest(
                    index_name=INDEX_NAME,
                    query_text=query,
                    openai_api_key=self.openai_api_key,
                    k=k,
                    partition="demo",
                    embedding_model="text-embedding-3-large",
                )
            )

            if isinstance(result, VectorDBResultsMessage):
                return result.payload.get("results", [])

        except Exception as e:
            self.logger.error(f"Search error: {e}")

        return []

    def ask_question(self, user_question: str, stream: bool = True) -> str:
        """
        Answer a question using RAG: retrieve relevant docs, then generate response.

        Args:
            user_question: The user's question
            stream: Whether to stream the response in real-time

        Returns:
            AI assistant's complete response
        """
        self.logger.info(f"\n{'='*70}")
        self.logger.info(f"User: {user_question}")

        # Step 1: Retrieve relevant document chunks
        self.logger.info("Searching documents...")
        search_results = self.search_documents(user_question, k=3)

        if not search_results:
            self.logger.info("  No relevant documents found - using general knowledge")
            context = ""
        else:
            # Build context from search results
            context_parts = []
            for idx, result in enumerate(search_results, 1):
                doc_name = os.path.basename(result.get("doc_path", "unknown"))
                content = result.get("content", "").strip()
                score = result.get("score", 0)

                context_parts.append(f"[Source {idx}: {doc_name}]\n{content}")
                self.logger.info(
                    f"  {doc_name} (distance: {score:.3f}, lower is better)"
                )

            context = "\n\n".join(context_parts)

        # Step 2: Build prompt with retrieved context
        if context:
            augmented_prompt = f"""Context from knowledge base:

{context}

Based on the context above, please answer: {user_question}

Cite your sources when using information from the context."""
        else:
            augmented_prompt = user_question

        # Step 3: Generate response using SIC LLM service with streaming
        self.logger.info("Assistant:")

        try:
            request = LLMRequest(
                prompt=augmented_prompt,
                context_messages=self.conversation,
                stream=stream,  # Enable streaming for real-time token display
            )

            if stream:
                print("  ", end="", flush=True)  # Position cursor for streaming output

            reply = self.llm.request(request)
            if reply.error:
                raise RuntimeError(reply.error)
            response = reply.response

            if not stream:
                # Non-streaming: print complete response
                print(response)

            # Add this turn to the conversation history
            self.conversation.append({"role": "user", "content": augmented_prompt})
            self.conversation.append({"role": "assistant", "content": response})

            # Keep conversation history manageable (last 8 messages = 4 exchanges)
            if len(self.conversation) > 8:
                self.conversation = self.conversation[-8:]

            return response

        except Exception as e:
            self.logger.error(f"\nError generating response: {e}")
            return "I'm sorry, I encountered an error generating a response."

    def run_interactive_chat(self):
        """Run an interactive chat session where users ask questions."""
        self.logger.info("\n" + "=" * 70)
        self.logger.info("RAG Chat Assistant - Ask questions about the documents!")
        self.logger.info("=" * 70)
        self.logger.info("\nThe knowledge base contains documents about:")
        self.logger.info("  - Natural Language Processing (NLP)")
        self.logger.info("  - Face Detection")
        self.logger.info("  - Social Robotics")
        self.logger.info("\nType 'quit' or 'exit' to end the conversation.\n")

        try:
            while not self.shutdown_event.is_set():
                user_input = input("You: ").strip()

                if user_input.lower() in {"exit", "quit", "q"}:
                    self.logger.info("Ending chat session...")
                    break

                if not user_input:
                    continue

                self.ask_question(user_input, stream=True)
                print()  # Add spacing after response

        except KeyboardInterrupt:
            self.logger.info("\nChat session interrupted by user")
        except EOFError:
            self.logger.info("\nChat session ended")

    def run(self):
        """Main demo flow."""
        try:
            # Step 1: Ingest documents
            self.logger.info("Step 1: Ingesting PDF documents into vector database...")
            if not self.ingest_documents():
                self.logger.error("Failed to ingest documents. Exiting.")
                return

            # Step 2: Run interactive chat
            self.logger.info("\nStep 2: Starting interactive chat session...\n")
            self.run_interactive_chat()

            # Step 3: Cleanup
            self.logger.info("\n" + "=" * 70)
            self.logger.info("=== Cleanup ===")
            response = self.datastore.request(DeleteNamespaceRequest())
            # The documents are not in the namespace of the demo, so delete them too
            docs_response = self.datastore.request(
                DeleteNamespaceRequest(namespace=f"vec:{INDEX_NAME}")
            )
            if isinstance(response, SICSuccessMessage) and isinstance(
                docs_response, SICSuccessMessage
            ):
                self.logger.info("Demo data cleaned up")

        except Exception as e:
            self.logger.error(f"Demo error: {e}")
        finally:
            self.shutdown()


if __name__ == "__main__":
    print(RAGChatDemo.__doc__)
    demo = RAGChatDemo()
    demo.run()
