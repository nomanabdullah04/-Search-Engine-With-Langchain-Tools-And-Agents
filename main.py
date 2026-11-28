import os
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_community.callbacks.streamlit import StreamlitCallbackHandler
from langchain_community.tools import DuckDuckGoSearchRun, WikipediaQueryRun
from langchain_community.utilities import WikipediaAPIWrapper
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.tools import tool
from langchain_groq import ChatGroq
import streamlit as st
from style import apply_custom_theme, render_footer
st.set_page_config(page_title="Nexus Lab | Assistant",layout="centered")
apply_custom_theme()

load_dotenv()

st.set_page_config(page_title="Chat with Search", layout="wide")


class TurnTraceCallback(BaseCallbackHandler):
    """Records tool calls and execution events during a single chat turn."""

    def __init__(self) -> None:
        self.events: list[str] = []

    def on_tool_start(
        self, serialized: dict[str, Any], input_str: str, **kwargs: Any
    ) -> None:
        tool_name = serialized.get("name", "unknown_tool")
        self.events.append(f"Tool called: `{tool_name}` with input `{input_str}`")

    def on_tool_end(self, output: Any, **kwargs: Any) -> None:
        preview = str(output).replace("\n", " ")[:120]
        self.events.append(f"Tool returned: {preview}...")

    def on_tool_error(self, error: BaseException, **kwargs: Any) -> None:
        self.events.append(f"Tool error: {error}")


def build_tools() -> list[Any]:
    """Builds resilient web search, Wikipedia, and ArXiv tools."""
    raw_ddg = DuckDuckGoSearchRun()
    wiki_wrapper = WikipediaAPIWrapper(top_k_results=1, doc_content_chars_max=800)
    raw_wiki = WikipediaQueryRun(api_wrapper=wiki_wrapper)

    @tool("search")
    def safe_search(query: str) -> str:
        """Search the web for current or general information."""
        try:
            return raw_ddg.run(query)
        except Exception as exc:
            return (
                f"Web search unavailable ({type(exc).__name__}: {exc}). "
                "Try another tool or answer from general knowledge."
            )

    @tool("wikipedia")
    def safe_wiki_search(query: str) -> str:
        """Search Wikipedia for encyclopedic topics, people, places, and organizations."""
        try:
            return raw_wiki.run(query)
        except Exception as exc:
            return (
                f"Wikipedia lookup unavailable ({type(exc).__name__}: {exc}). "
                "Try web search or answer from general knowledge."
            )

    @tool("arxiv")
    def safe_arxiv_search(query: str) -> str:
        """Search ArXiv papers by paper ID (e.g., 1706.03762) or topic keywords."""
        q = query.strip()
        if q.replace(".", "").isdigit():
            url = f"https://export.arxiv.org/api/query?id_list={q}"
        else:
            encoded = urllib.parse.quote(q)
            url = f"https://export.arxiv.org/api/query?search_query=all:{encoded}&max_results=1"

        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Streamlit-QA-Bot/1.0 (mailto:student@example.com)"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            entry = root.find("atom:entry", ns)
            if entry is None:
                return "No matching ArXiv paper found."

            title_el = entry.find("atom:title", ns)
            summary_el = entry.find("atom:summary", ns)
            title = (
                " ".join(title_el.text.split())
                if title_el is not None and title_el.text
                else "Untitled"
            )
            summary = (
                " ".join(summary_el.text.split())[:800]
                if summary_el is not None and summary_el.text
                else "No summary available."
            )
            return f"Title: {title}\nSummary: {summary}"
        except Exception as exc:
            return (
                f"ArXiv lookup unavailable ({type(exc).__name__}: {exc}). "
                "Answer using general knowledge if known."
            )

    return [safe_search, safe_wiki_search, safe_arxiv_search]


tools = build_tools()

st.title("Chat with Search")
st.caption("Q&A chatbot powered by Groq, LangChain, DuckDuckGo, Wikipedia, and ArXiv")

st.sidebar.title("Settings")
sidebar_api_key = st.sidebar.text_input("Enter your Groq API key:", type="password")
groq_api_key = sidebar_api_key or os.getenv("GROQ_API_KEY")
model_name = st.sidebar.selectbox(
    "Groq Model",
    ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
    index=0,
)
show_trace = st.sidebar.toggle("Show Last Turn Trace", value=True)

if "messages" not in st.session_state:
    st.session_state["messages"] = [
        {
            "role": "assistant",
            "content": "Hi, I am a chatbot that can search the web, Wikipedia, and ArXiv. How can I help you?",
        }
    ]

if "last_trace" not in st.session_state:
    st.session_state["last_trace"] = {
        "duration_sec": None,
        "events": [],
    }

if show_trace:
    with st.expander("Last Turn Execution Trace", expanded=False):
        trace = st.session_state["last_trace"]
        if trace["duration_sec"] is not None:
            st.markdown(f"**Duration:** `{trace['duration_sec']:.2f}s`")
            if trace["events"]:
                for ev in trace["events"]:
                    st.markdown(f"- {ev}")
            else:
                st.markdown("- Answered directly by LLM without external tool calls.")
        else:
            st.markdown("No turn executed yet.")

for msg in st.session_state["messages"]:
    st.chat_message(msg["role"]).write(msg["content"])

if prompt := st.chat_input(placeholder="What is machine learning?"):
    st.session_state["messages"].append({"role": "user", "content": prompt})
    st.chat_message("user").write(prompt)

    if not groq_api_key:
        st.error("Please enter a GROQ_API_KEY in the sidebar or your .env file.")
        st.stop()

    llm = ChatGroq(
        groq_api_key=groq_api_key,
        model=model_name,
        temperature=0.7,
    )

    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=(
            "You are a helpful assistant with access to web search (`search`), "
            "Wikipedia (`wikipedia`), and ArXiv (`arxiv`). Use tools when needed, "
            "and if a tool reports a temporary error, fall back gracefully."
        ),
    )

    with st.chat_message("assistant"):
        trace_cb = TurnTraceCallback()
        start_time = time.perf_counter()

        try:
            with st.status("Executing chat turn...", expanded=True) as status_box:
                st_cb = StreamlitCallbackHandler(st.container(), expand_new_thoughts=False)
                result = agent.invoke(
                    {"messages": st.session_state["messages"]},
                    config={"callbacks": [st_cb, trace_cb]},
                )
                status_box.update(label="Chat turn complete", state="complete", expanded=False)
        except Exception as exc:
            st.error(f"Agent execution failed: {exc}")
            st.stop()

        elapsed = time.perf_counter() - start_time
        answer = result["messages"][-1].content

        st.session_state["last_trace"] = {
            "duration_sec": elapsed,
            "events": trace_cb.events,
        }
        st.session_state["messages"].append({"role": "assistant", "content": answer})
        st.write(answer)

render_footer()