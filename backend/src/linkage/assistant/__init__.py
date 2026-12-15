"""Optional AI assistance on top of the matching service: reviewer copilot, chat agent, retrieval over the docs.

Design rules, enforced in code and by tests:
  * advisory only: nothing here changes an entity; a human decision through the review endpoint does;
  * read-only tools: the agent can look things up and propose a verdict, never apply one;
  * record contents are untrusted data and are passed to the model as such, never as instructions;
  * the system works without an API key: every endpoint here answers 503 with a clear message instead.
"""
