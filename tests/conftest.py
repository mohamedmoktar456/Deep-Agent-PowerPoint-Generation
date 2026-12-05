"""Keep automated tests local; live tracing is exercised only in the running app."""

import os

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
